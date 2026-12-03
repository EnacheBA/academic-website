#!/usr/bin/env python3
"""Reconcile public ORCID works without deleting or overwriting curated records."""
import argparse
import copy
from datetime import datetime, timezone
from difflib import SequenceMatcher
import hashlib
import html
import json
import os
from pathlib import Path
import re
import time
import unicodedata
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote, urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
ORCID = '0000-0001-9979-3837'
API = f'https://pub.orcid.org/v3.0/{ORCID}'
PROFILE = f'https://orcid.org/{ORCID}'
FIELDS = ('title', 'authors', 'year', 'date', 'type', 'venue', 'doi', 'publisher',
          'volume', 'issue', 'pages', 'url', 'isbn', 'topics')
TYPES = {'journal-article': 'Journal article', 'conference-paper': 'Conference paper',
         'conference-abstract': 'Conference abstract', 'book': 'Book',
         'book-chapter': 'Book chapter', 'preprint': 'Preprint', 'report': 'Report',
         'dissertation': 'Thesis', 'manual': 'Teaching material'}


def clean(value):
    value = str(value or '')
    for _ in range(2):
        value = html.unescape(value)
    return ' '.join(re.sub(r'<[^>]*>', '', value).split())


def normal_title(value):
    value = unicodedata.normalize('NFKD', clean(value)).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]', '', value.lower())


def normal_doi(value):
    value = unquote(clean(value)).lower().strip()
    value = re.sub(r'^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)', '', value)
    return value if re.fullmatch(r'10\.\d{4,9}/[^\s<>]+', value) else ''


def safe_url(value):
    value = clean(value)
    parts = urlsplit(value)
    return value if parts.scheme in {'http', 'https'} and parts.netloc and not parts.username else ''


def value(obj):
    return clean((obj or {}).get('value', ''))


def self_dois(work):
    ids = (work.get('external-ids') or {}).get('external-id') or []
    return {d for item in ids if item.get('external-id-type') == 'doi'
            and item.get('external-id-relationship', 'self') == 'self'
            if (d := normal_doi(item.get('external-id-value')))}


def get_json(url):
    """Bounded, retryable public reads; no credentials or browser session required."""
    for attempt in range(3):
        try:
            request = Request(url, headers={'Accept': 'application/json',
                'User-Agent': 'EnacheBA-AcademicWebsite/1.0 (+https://github.com/EnacheBA/academic-website)'})
            with urlopen(request, timeout=40) as response:
                raw = response.read(8_000_001)
            if len(raw) > 8_000_000:
                raise ValueError('Public API response exceeds the expected size')
            result = json.loads(raw)
            if not isinstance(result, dict):
                raise ValueError('Expected a JSON object from the public API')
            return result
        except HTTPError as exc:
            if exc.code not in {429, 500, 502, 503, 504} or attempt == 2:
                raise
        except (URLError, TimeoutError):
            if attempt == 2:
                raise
        time.sleep(2 ** (attempt + 1))
    raise RuntimeError('Public API request failed')


def fetch_works(fetch=get_json):
    summary = fetch(API + '/works')
    groups = summary.get('group')
    if not isinstance(groups, list) or not groups:
        raise ValueError('ORCID returned an empty or invalid works list; catalogue left unchanged')
    selected = []
    for group in groups:
        summaries = group.get('work-summary')
        if not isinstance(summaries, list) or not summaries:
            raise ValueError('ORCID returned an incomplete work group')
        preferred = max(summaries, key=lambda w: (int(w.get('display-index', 0)), int(w['put-code'])))
        codes = sorted({int(w['put-code']) for w in summaries})
        selected.append((int(preferred['put-code']), codes, summaries))
    details = {}
    codes = sorted({row[0] for row in selected})
    for start in range(0, len(codes), 50):
        batch = codes[start:start + 50]
        response = fetch(API + '/works/' + ','.join(map(str, batch)))
        for item in response.get('bulk', []):
            work = item.get('work')
            if not work or str(work.get('visibility', '')).lower() != 'public':
                raise ValueError('Incomplete ORCID bulk response; catalogue left unchanged')
            details[int(work['put-code'])] = work
        if not set(batch) <= details.keys():
            raise ValueError('ORCID omitted requested records; catalogue left unchanged')
    return summary, [(details[code], codes, summaries) for code, codes, summaries in selected]


def topics(title):
    patterns = [('Batteries & energy storage', r'batter|lifepo|state.of.health|state.of.charge'),
                ('Power systems & resilience', r'grid|power|energy|photovoltaic|electric'),
                ('Sensors, IoT & signal processing', r'sensor|signal|eeg|ecg|measurement|iot|instrument'),
                ('Education & computing', r'teach|labview|laborator|learning|artificial intelligence')]
    return [label for label, pattern in patterns if re.search(pattern, title, re.I)] or ['Applied engineering']


def bibtex_authors(work):
    """Use simple, unambiguous citation author fields; leave LaTeX names for review."""
    citation = work.get('citation') or {}
    if citation.get('citation-type') != 'bibtex':
        return ''
    match = re.search(r'\bauthor\s*=\s*\{([^{}\\]+)\}', citation.get('citation-value', ''), re.I)
    if not match:
        return ''
    names = []
    for name in re.split(r'\s+and\s+', match[1]):
        parts = [clean(part) for part in name.split(',')]
        names.append(' '.join(reversed(parts)) if len(parts) == 2 else clean(name))
    return '; '.join(names)


def convert(work, override):
    title = value((work.get('title') or {}).get('title'))
    date_parts = work.get('publication-date') or {}
    date = []
    for key in ('year', 'month', 'day'):
        part = value(date_parts.get(key))
        if not part:
            break
        date.append(part.zfill(4 if key == 'year' else 2))
    authors = [value(c.get('credit-name')) for c in ((work.get('contributors') or {}).get('contributor') or [])
               if (c.get('contributor-attributes') or {}).get('contributor-role') in {None, 'author'}]
    dois = self_dois(work)
    record = {'title': title, 'authors': '; '.join(filter(None, authors)) or bibtex_authors(work),
              'year': int(date[0]) if date and date[0].isdigit() else None,
              'date': '-'.join(date), 'type': TYPES.get(work.get('type'), 'Research output'),
              'venue': value(work.get('journal-title')), 'doi': next(iter(dois)) if len(dois) == 1 else '',
              'publisher': '', 'volume': '', 'issue': '', 'pages': '',
              'url': safe_url(value(work.get('url')))}
    record.update({k: v for k, v in override.get('fields', {}).items() if k in FIELDS})
    record['doi'] = normal_doi(record['doi'])
    record['url'] = safe_url(record.get('url'))
    record['topics'] = topics(record['title'])
    return record


def crossref_enrich(record, fetch=get_json):
    if not record['doi']:
        return record
    result = fetch('https://api.crossref.org/works/' + quote(record['doi'], safe=''))
    message = result.get('message') or {}
    if normal_doi(message.get('DOI')) != record['doi']:
        raise ValueError('Crossref returned a different DOI')
    # Keep the ORCID title/authors; fill bibliographic fields from the exact DOI.
    extra = {'authors': '; '.join(clean(a.get('given', '') + ' ' + a.get('family', ''))
                                for a in message.get('author', [])),
             'venue': '; '.join(message.get('container-title', [])),
             'publisher': message.get('publisher'), 'volume': message.get('volume'),
             'issue': message.get('issue'), 'pages': message.get('page') or message.get('article-number')}
    for key, val in extra.items():
        if not record.get(key) and val:
            record[key] = clean(val)
    parts = (message.get('published') or {}).get('date-parts', [[]])[0]
    if parts and (not record['year'] or int(parts[0]) == record['year']):
        precise = '-'.join(str(p).zfill(4 if i == 0 else 2) for i, p in enumerate(parts))
        if not record['date'] or precise.startswith(record['date']):
            record['year'] = int(parts[0]); record['date'] = precise
    return record


def match_record(record, codes, dois, catalogue, state, config):
    mapped = {config.get('matches', {}).get(str(code)) or state.get('matches', {}).get(str(code))
              for code in codes} - {None}
    if mapped:
        hits = [p for p in catalogue if p['id'] in mapped]
        if len(hits) != 1 or len(mapped) != 1:
            return None, 'Conflicting or missing stored catalogue match'
        return hits[0], ''
    hits = [p for p in catalogue if normal_doi(p.get('doi')) in dois]
    if len(hits) > 1:
        return None, 'ORCID group refers to multiple existing publications'
    if hits:
        return hits[0], ''
    title = normal_title(record['title'])
    hits = [p for p in catalogue if title and title in {normal_title(p['title']), normal_title(p.get('alternate_title'))}
            and (not record['year'] or not p.get('year') or record['year'] == p['year'])]
    if len(hits) > 1:
        return None, 'Title matches multiple existing publications'
    if hits:
        old_doi = normal_doi(hits[0].get('doi'))
        if old_doi and dois and old_doi not in dois:
            return None, 'Title matches ' + hits[0]['id'] + ' but DOI differs'
        return hits[0], ''
    for p in catalogue:
        if record['year'] and p.get('year') and record['year'] != p['year']:
            continue
        for variant in (p['title'], p.get('alternate_title', '')):
            other = normal_title(variant)
            if min(len(title), len(other)) >= 35 and (title in other or other in title or
                    SequenceMatcher(None, title, other).ratio() >= .92):
                return None, 'Possible title variant of ' + p['id'] + '; review before adding'
    return None, ''


def validate_catalogue(catalogue):
    ids = [p['id'] for p in catalogue]
    dois = [normal_doi(p['doi']) for p in catalogue if p.get('doi')]
    if len(set(ids)) != len(ids) or len(set(dois)) != len(dois) or '' in dois:
        raise ValueError('Duplicate IDs, duplicate DOIs or invalid DOI in catalogue')


def reconcile(catalogue, groups, state, config, enrich=crossref_enrich):
    catalogue = copy.deepcopy(catalogue)
    state = copy.deepcopy(state)
    state.setdefault('matches', {})
    state.setdefault('managed', {})
    report = {'added': [], 'updated': [], 'matched_groups': 0, 'review': [], 'warnings': []}
    validate_catalogue(catalogue)
    for work, codes, summaries in groups:
        override = next((config.get('overrides', {}).get(str(code)) for code in codes
                         if str(code) in config.get('overrides', {})), {})
        record = convert(work, override)
        dois = set().union(*(self_dois(s) for s in summaries), self_dois(work))
        old, reason = match_record(record, codes, dois, catalogue, state, config)
        fingerprint = hashlib.sha256(json.dumps([work, override], sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        managed = state['managed'].get(old['id']) if old else None
        if old and not managed:
            for code in codes:
                state['matches'][str(code)] = old['id']
            report['matched_groups'] += 1
            continue  # Reviewed, pre-existing catalogue fields take precedence.
        if old and managed.get('fingerprint') == fingerprint:
            for code in codes:
                state['matches'][str(code)] = old['id']
            report['matched_groups'] += 1
            continue
        if not reason and len(dois) > 1 and not old:
            reason = 'Multiple self DOIs; select the correct publication version'
        if reason:
            report['review'].append({'put_codes': codes, 'title': record['title'], 'reason': reason})
            continue
        try:
            record = enrich(record)
        except (HTTPError, URLError, TimeoutError, ValueError, KeyError) as exc:
            report['warnings'].append({'title': record['title'], 'reason': 'DOI enrichment unavailable: ' + type(exc).__name__})
        missing = [k for k in ('title', 'authors', 'year') if not record.get(k)]
        if missing or '\\' in record['authors']:
            report['review'].append({'put_codes': codes, 'title': record['title'],
                'reason': 'Incomplete bibliographic metadata: ' + ', '.join(missing or ['author names'])})
            continue
        if not old:
            old = {'id': 'pub-orcid-' + str(work['put-code']), **record,
                   'sources': [{'name': 'ORCID', 'url': PROFILE}], 'notes': [], 'citations': ''}
            if override.get('source_url'):
                old['sources'].append({'name': 'Publisher / institution', 'url': override['source_url']})
            catalogue.append(old)
            report['added'].append({'id': old['id'], 'title': old['title']})
            managed = {'fields': {k: record[k] for k in FIELDS if k in record}}
        else:
            changed = []
            for key in FIELDS:
                if not record.get(key) or record[key] == old.get(key):
                    continue
                if old.get(key) == managed['fields'].get(key) or not old.get(key):
                    old[key] = record[key]; managed['fields'][key] = record[key]; changed.append(key)
                else:
                    report['review'].append({'put_codes': codes, 'title': old['title'],
                        'reason': 'Preserved manual edit to ' + key})
            if changed:
                report['updated'].append({'id': old['id'], 'title': old['title'], 'fields': changed})
            else:
                report['matched_groups'] += 1
        managed['fingerprint'] = fingerprint
        state['managed'][old['id']] = managed
        for code in codes:
            state['matches'][str(code)] = old['id']
    validate_catalogue(catalogue)
    catalogue.sort(key=lambda p: (-(p['year'] or 0), p['title'].lower()))
    return catalogue, state, report


def write_json(path, obj):
    text = json.dumps(obj, ensure_ascii=False, indent=2) + '\n'
    if path.exists() and path.read_text() == text:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(text)
    temporary.replace(path)


def run(root=ROOT, fetch=get_json):
    catalogue_path = root / 'data/publications.json'
    state_path = root / 'data/orcid-sync.json'
    config = json.loads((root / 'data/orcid-sync-config.json').read_text())
    catalogue = json.loads(catalogue_path.read_text())
    state = json.loads(state_path.read_text()) if state_path.exists() else {}
    summary, groups = fetch_works(fetch)
    result, state, report = reconcile(catalogue, groups, state, config,
                                      enrich=lambda record: crossref_enrich(record, fetch))
    checked = datetime.now(timezone.utc).isoformat(timespec='seconds')
    report.update({'checked_at': checked, 'orcid': ORCID, 'orcid_groups': len(groups),
                   'catalogue_records': len(result)})
    state.update({'orcid': ORCID, 'checked_at': checked,
                  'orcid_last_modified': summary.get('last-modified-date'),
                  'catalogue_records': len(result), 'last_result': report})
    # A failed fetch/validation reaches none of these writes. GitHub only commits
    # these files after the build and website checks have also succeeded.
    if result != catalogue:
        write_json(catalogue_path, result)
    write_json(state_path, state)
    write_json(root / 'data/orcid-review.json', {'orcid': ORCID, 'records': report['review']})
    print(f"ORCID: {len(groups)} groups; {len(report['added'])} added, {len(report['updated'])} updated, "
          f"{len(report['review'])} review items; {len(result)} catalogue records.")
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as output:
            output.write('## ORCID publication update\n\n')
            output.write(f"Checked {checked}. Added {len(report['added'])}; updated {len(report['updated'])}; "
                         f"review items {len(report['review'])}; catalogue total {len(result)}.\n\n")
            for section in ('added', 'updated', 'review', 'warnings'):
                if report[section]:
                    output.write('### ' + section.title() + '\n\n')
                    for item in report[section]:
                        output.write('- <code>' + html.escape(item['title']) + '</code>' +
                                     (': ' + html.escape(item['reason']) if item.get('reason') else '') + '\n')
                    output.write('\n')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    run()
