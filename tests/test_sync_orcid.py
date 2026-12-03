import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from urllib.error import URLError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from sync_orcid import (API, clean, fetch_works, normal_doi, normal_title,
                        reconcile, run, self_dois)


def work(code=1, title='A careful experimental battery health study', doi='10.1234/one', year=2026):
    return {'put-code': code, 'visibility': 'public', 'display-index': '0',
            'title': {'title': {'value': title}}, 'type': 'journal-article',
            'publication-date': {'year': {'value': str(year)}} if year else {},
            'journal-title': {'value': 'Test Journal'},
            'contributors': {'contributor': [{'credit-name': {'value': 'Bogdan-Adrian Enache'},
                'contributor-attributes': {'contributor-role': 'author'}}]},
            'external-ids': {'external-id': [{'external-id-type': 'doi',
                'external-id-value': doi, 'external-id-relationship': 'self'}] if doi else []}}


def group(w):
    return w, [w['put-code']], [w]


def catalogue():
    return [{'id': 'existing', 'title': 'A careful experimental battery health study',
             'authors': 'Reviewed author names', 'year': 2026, 'date': '2026',
             'doi': '10.1234/one', 'venue': 'Reviewed Journal', 'type': 'Journal article',
             'sources': [{'name': 'Scholar', 'url': 'https://scholar.google.com/'}],
             'notes': [], 'topics': ['Batteries & energy storage'],
             'publisher': '', 'pages': '', 'volume': '', 'issue': ''}]


def sync(pubs, works, state=None, config=None):
    return reconcile(pubs, [group(w) for w in works], state or {}, config or {}, enrich=lambda p: p)


class ReconciliationTests(unittest.TestCase):
    def test_normalises_html_unicode_and_doi_urls(self):
        self.assertEqual(normal_title('LiFePO&lt;sub&gt;4&lt;/sub&gt; – Știință'), normal_title('LiFePO₄: Stiinta'))
        self.assertEqual(normal_doi('https://doi.org/10.1234%2FABC'), '10.1234/abc')
        self.assertEqual(normal_doi('javascript:alert(1)'), '')
        self.assertEqual(clean('<i>Research</i>'), 'Research')

    def test_doi_duplicate_preserves_all_curated_fields(self):
        original = catalogue()
        w = work(title='Publisher title variation', doi='https://doi.org/10.1234/ONE')
        result, _, report = sync(original, [w])
        self.assertEqual(result, original)
        self.assertEqual(report['added'], [])
        self.assertEqual(report['matched_groups'], 1)

    def test_exact_alternate_title_deduplicates(self):
        original = catalogue(); original[0]['alternate_title'] = 'Translated title'; original[0]['doi'] = ''
        result, _, _ = sync(original, [work(title='TRANSLATED TITLE', doi='')])
        self.assertEqual(len(result), 1)

    def test_multiple_orcid_groups_do_not_add_twice(self):
        result, state, report = sync([], [work(1), work(2)])
        self.assertEqual(len(result), 1)
        self.assertEqual(len(report['added']), 1)
        self.assertEqual(state['matches']['1'], state['matches']['2'])

    def test_second_run_is_idempotent(self):
        result, state, _ = sync([], [work()])
        again, next_state, report = sync(result, [work()], state)
        self.assertEqual(result, again)
        self.assertEqual(state, next_state)
        self.assertEqual(report['added'], [])
        self.assertEqual(report['updated'], [])

    def test_self_identifiers_only(self):
        w = work(doi='')
        w['external-ids']['external-id'] = [{'external-id-type': 'doi',
            'external-id-value': '10.1234/one', 'external-id-relationship': 'part-of'}]
        self.assertEqual(self_dois(w), set())
        result, _, _ = sync(catalogue(), [work(2, title='A completely different research project', doi='10.1234/two')])
        self.assertEqual(len(result), 2)

    def test_conflicting_title_doi_requires_review(self):
        result, _, report = sync(catalogue(), [work(doi='10.1234/other')])
        self.assertEqual(len(result), 1)
        self.assertIn('DOI differs', report['review'][0]['reason'])

    def test_fuzzy_title_is_reviewed_not_silently_merged(self):
        w = work(title='A careful experimental battery health study, conference proceedings', doi='')
        result, _, report = sync(catalogue(), [w])
        self.assertEqual(len(result), 1)
        self.assertIn('Possible title variant', report['review'][0]['reason'])

    def test_same_title_in_different_year_can_be_distinct(self):
        result, _, report = sync(catalogue(), [work(2, doi='10.1234/two', year=2025)])
        self.assertEqual(len(result), 2)
        self.assertEqual(len(report['added']), 1)

    def test_new_records_need_authors_and_date(self):
        w = work(year=None); w['contributors'] = {'contributor': []}
        result, _, report = sync([], [w])
        self.assertEqual(result, [])
        self.assertIn('authors', report['review'][0]['reason'])

    def test_reviewed_overrides_complete_missing_metadata(self):
        w = work(); w['contributors'] = {'contributor': []}
        result, _, report = sync([], [w], config={'overrides': {'1': {
            'fields': {'authors': 'Verified Author', 'pages': '10–20'}}}})
        self.assertEqual(result[0]['authors'], 'Verified Author')
        self.assertEqual(result[0]['pages'], '10–20')
        self.assertFalse(report['review'])

    def test_manual_changes_survive_later_orcid_changes(self):
        result, state, _ = sync([], [work()])
        result[0]['authors'] = 'Manually verified author list'
        changed = work(title='A corrected experimental battery health study')
        changed['contributors']['contributor'][0]['credit-name']['value'] = 'Different ORCID authors'
        updated, _, report = sync(result, [changed], state)
        self.assertEqual(updated[0]['authors'], 'Manually verified author list')
        self.assertEqual(updated[0]['title'], changed['title']['title']['value'])
        self.assertTrue(any('manual edit' in x['reason'] for x in report['review']))

    def test_disappearing_record_does_not_delete_catalogue(self):
        result, state, _ = sync([], [work()])
        again, _, _ = sync(result, [], state)
        self.assertEqual(again, result)

    def test_unsafe_publication_url_is_not_imported(self):
        w = work(); w['url'] = {'value': 'javascript:alert(1)'}
        result, _, _ = sync([], [w])
        self.assertEqual(result[0]['url'], '')

    def test_orcid_bulk_error_is_not_treated_as_empty_catalogue(self):
        w = work()
        def fetch(url):
            return {'group': [{'work-summary': [w]}]} if url == API + '/works' else {'bulk': [{'error': {}}]}
        with self.assertRaises(ValueError):
            fetch_works(fetch)

    def test_bulk_public_visibility_matches_orcid_schema(self):
        w = work()
        def fetch(url):
            return {'group': [{'work-summary': [w]}]} if url == API + '/works' else {'bulk': [{'work': w}]}
        _, groups = fetch_works(fetch)
        self.assertEqual(groups, [group(w)])

    def test_network_failure_leaves_files_untouched(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); (root / 'data').mkdir()
            originals = {'publications.json': catalogue(), 'orcid-sync-config.json': {},
                         'orcid-sync.json': {'checked_at': 'previous'}, 'orcid-review.json': {'records': []}}
            for name, content in originals.items():
                (root / 'data' / name).write_text(json.dumps(content))
            before = {p.name: p.read_bytes() for p in (root / 'data').iterdir()}
            def unavailable(url):
                raise URLError('unavailable')
            with self.assertRaises(URLError):
                run(root, unavailable)
            self.assertEqual(before, {p.name: p.read_bytes() for p in (root / 'data').iterdir()})


if __name__ == '__main__':
    unittest.main()
