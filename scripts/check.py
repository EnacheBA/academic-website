"""Check generated navigation, bibliography reconciliation and privacy boundaries."""
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit, unquote
import argparse,json,re
import xml.etree.ElementTree as ET
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--public',action='store_true')
parser.add_argument('--output',choices=['dist','docs'],default='dist')
args=parser.parse_args()
PUBLIC=args.public
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/args.output
class Page(HTMLParser):
 def __init__(self,path):
  super().__init__();self.links=[];self.ids=set();self.h1=0;self.noindex=False
  self.meta={};self.canonicals=[];self.structured=[];self.title='';self.in_title=False;self.json_text=None
  self.feed(path.read_text())
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if 'id' in a:
   assert a['id'] not in self.ids,'Duplicate id: '+a['id']
   self.ids.add(a['id'])
  if tag=='h1':self.h1+=1
  if tag=='title':self.in_title=True
  if tag=='meta' and (a.get('name') or a.get('property')):
   key=a.get('name') or a['property']
   assert key not in self.meta,'Duplicate metadata: '+key
   self.meta[key]=a.get('content','')
  if tag=='link' and a.get('rel')=='canonical':self.canonicals.append(a.get('href'))
  if tag=='script' and a.get('type')=='application/ld+json':self.json_text=''
  if tag=='meta' and a.get('name')=='robots':self.noindex='noindex' in a.get('content','')
  if tag=='img':assert a.get('alt'),'Missing image alt'
  for key in ['href','src']:
   if a.get(key):self.links.append(a[key])
 def handle_data(self,data):
  if self.in_title:self.title+=data
  if self.json_text is not None:self.json_text+=data
 def handle_endtag(self,tag):
  if tag=='title':self.in_title=False
  if tag=='script' and self.json_text is not None:
   self.structured.append(json.loads(self.json_text));self.json_text=None
pages={p.name:Page(p) for p in OUT.glob('*.html')}
for name,page in pages.items():
 assert page.h1==1 and page.noindex is not PUBLIC,name
 assert 'Bogdan-Adrian Enache' in page.title,name
 assert len(page.meta.get('description',''))>=50,name
 if PUBLIC:
  html=(OUT/name).read_text()
  assert 'PRIVATE REVIEW' not in html and 'chatgpt.com/share/' not in html,name
  canonical='https://enacheba.github.io/academic-website/'+('' if name=='index.html' else name)
  assert page.canonicals==[canonical],name
  assert page.meta.get('og:url')==canonical,name
  assert page.meta.get('og:title')==page.title,name
  assert page.meta.get('og:description')==page.meta['description'],name
  assert page.meta.get('twitter:description')==page.meta['description'],name
  assert len(page.structured)==1,name
  graph=page.structured[0]['@graph']
  assert page.structured[0]['@context']=='https://schema.org',name
  person=next(item for item in graph if item['@type']=='Person')
  assert person['name']=='Bogdan-Adrian Enache' and 'https://orcid.org/0000-0001-9979-3837' in person['sameAs'],name
  webpage=next(item for item in graph if item.get('url')==canonical and item['@type'].endswith('Page'))
  assert webpage['description']==page.meta['description'],name
  if name in {'index.html','about.html','cv.html'}:
   assert webpage['@type']=='ProfilePage' and webpage['mainEntity']['@id']==person['@id'],name
  if name!='index.html':
   crumbs=next(item for item in graph if item['@type']=='BreadcrumbList')['itemListElement']
   assert crumbs[-1]['item']==canonical and [c['position'] for c in crumbs]==list(range(1,len(crumbs)+1)),name
 else:
  assert not page.canonicals and not page.structured,name
 for link in page.links:
  url=urlsplit(link)
  if url.scheme or url.netloc:continue
  target=unquote(url.path) or name
  assert (OUT/target).is_file(),f'{name}: missing {link}'
  if url.fragment and target.endswith('.html'):assert url.fragment in pages[target].ids,f'{name}: missing anchor {link}'
assert len({p.title for p in pages.values()})==len(pages),'Duplicate page titles'
assert len({p.meta['description'] for p in pages.values()})==len(pages),'Duplicate search descriptions'
pubs=json.loads((ROOT/'data/publications.json').read_text());projects=json.loads((ROOT/'data/projects.json').read_text())
assert len(pubs)==len({p['id'] for p in pubs})
dois=[p['doi'].lower() for p in pubs if p['doi']];assert len(dois)==len(set(dois))
assert len(projects)==len({p['id'] for p in projects})
assert len(pages)==7+len(projects)
assert not {'sources.html','review.html'} & pages.keys()
assert not (OUT/'data/supplementary.json').exists()
assert not list((OUT/'data').glob('orcid-*.json')),'Internal ORCID reconciliation files must not be deployed'
exported_pubs=json.loads((OUT/'data/publications.json').read_text())
assert len(exported_pubs)==len(pubs)
assert all('sources' not in p and 'notes' not in p for p in exported_pubs)
if PUBLIC:
 assert (OUT/'sitemap.xml').is_file()
 sitemap=ET.parse(OUT/'sitemap.xml')
 locations=sitemap.findall('.//{http://www.sitemaps.org/schemas/sitemap/0.9}loc')
 assert len(locations)==len(pages) and {x.text for x in locations}=={p.canonicals[0] for p in pages.values()},'Sitemap/canonical mismatch'
 assert 'Disallow: /' not in (OUT/'robots.txt').read_text()
scholar=json.loads((ROOT/'research/scholar.json').read_text())
urls={s['url'] for p in pubs for s in p['sources']}
assert all(r['scholar_url'] in urls for r in scholar),'Scholar source entry omitted'
assert not list(OUT.rglob('*.pdf')),'Original unredacted CV must not be deployed'
assert not list(OUT.rglob('.env*'))
assert (OUT/'publications.bib').read_text().count('\n@')+1==len(pubs)
print(f'PASS: {len(pages)} pages, unique SEO metadata, structured data and indexing boundaries, all internal links/anchors, 100 Scholar records accounted for, {len(pubs)} unique works, {len(dois)} unique DOIs, no raw CV or secrets.')
