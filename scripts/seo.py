"""Search and sharing metadata for the public academic website."""
from html import escape
import json

SITE_URL = 'https://enacheba.github.io/academic-website/'
NAME = 'Bogdan-Adrian Enache'
SITE_NAME = NAME + ' — Academic & Research Website'
GITHUB = 'https://github.com/EnacheBA'
# Public ownership proof from the owner's Google Search Console property.
GOOGLE_VERIFICATION = 'W_y7yIWYIapLwoDk-LUEtugai62uotRWXBEYMQq5Z8o'
PROFILE_URLS = [
    'https://scholar.google.com/citations?user=MZdHJ7MAAAAJ&hl=en',
    'https://www.researchgate.net/profile/Bogdan-Adrian-Enache',
    'https://orcid.org/0000-0001-9979-3837',
    GITHUB,
]
DESCRIPTIONS = {
    'index.html': 'Academic website of Bogdan-Adrian Enache (Bogdan Enache), Associate Professor at POLITEHNICA Bucharest: electrical engineering, research, publications and teaching.',
    'research.html': 'Research projects led by or involving Bogdan-Adrian Enache: battery storage, intelligent measurements, renewable energy, grid resilience and applied data science.',
    'publications.html': 'Explore Bogdan-Adrian Enache’s journal articles, conference papers, book chapters and preprint, with bibliographic details, DOI links and a downloadable BibTeX catalogue.',
    'teaching.html': 'Bogdan-Adrian Enache’s teaching at POLITEHNICA Bucharest: signal processing, virtual instrumentation, vehicle sensors and automotive electrical and electronic equipment.',
    'about.html': 'About Bogdan-Adrian Enache: Associate Professor at POLITEHNICA Bucharest, IEEE Senior Member, electrical engineer and researcher in measurement, energy and data science.',
    'contact.html': 'Contact Bogdan-Adrian Enache at POLITEHNICA Bucharest for academic collaboration, research and teaching enquiries. Find his email and academic profiles.',
    'cv.html': 'Academic CV of Bogdan-Adrian Enache: university appointments, engineering experience, education, research projects, professional memberships and qualifications.',
}


def canonical_url(page):
    return SITE_URL + ('' if page == 'index.html' else page)


def metadata(title, page, description='', public=True):
    full_title = NAME + ' | Academic & Research Website' if page == 'index.html' else title + ' | ' + NAME
    description = description or DESCRIPTIONS.get(page, DESCRIPTIONS['index.html'])
    tags = ['<title>' + escape(full_title) + '</title>']

    def meta(key, value, attribute='name'):
        tags.append(f'<meta {attribute}="{escape(key, quote=True)}" content="{escape(value, quote=True)}">')

    meta('description', description)
    meta('author', NAME)
    meta('robots', 'index,follow,max-image-preview:large' if public else 'noindex,nofollow')
    if not public:
        return ''.join(tags)
    if page == 'index.html':
        meta('google-site-verification', GOOGLE_VERIFICATION)

    url = canonical_url(page)
    image = SITE_URL + 'assets/portrait.jpg'
    tags.append('<link rel="canonical" href="' + escape(url, quote=True) + '">')
    profile_page = page in {'index.html', 'about.html', 'cv.html'}
    for key, value in {
        'og:title': full_title, 'og:description': description, 'og:url': url,
        'og:site_name': SITE_NAME, 'og:type': 'profile' if profile_page else 'website',
        'og:locale': 'en_GB', 'og:image': image,
        'og:image:alt': 'Portrait of ' + NAME,
    }.items():
        meta(key, value, 'property')
    for key, value in {
        'twitter:card': 'summary', 'twitter:title': full_title,
        'twitter:description': description, 'twitter:image': image,
        'twitter:image:alt': 'Portrait of ' + NAME,
    }.items():
        meta(key, value)

    person_id = SITE_URL + '#person'
    website_id = SITE_URL + '#website'
    person = {
        '@type': 'Person', '@id': person_id, 'name': NAME,
        'givenName': 'Bogdan-Adrian', 'familyName': 'Enache',
        'alternateName': ['Bogdan Adrian Enache', 'Bogdan Enache'],
        'url': SITE_URL, 'image': image, 'jobTitle': 'Associate Professor',
        'worksFor': {'@type': 'CollegeOrUniversity', 'name': 'National University of Science and Technology POLITEHNICA Bucharest'},
        'sameAs': PROFILE_URLS,
        'knowsAbout': ['Electrical engineering', 'Electrical measurement', 'Signal processing', 'Battery modelling', 'Energy storage', 'Mathematical modelling', 'Statistics', 'Artificial intelligence', 'Applied data science'],
    }
    website = {
        '@type': 'WebSite', '@id': website_id, 'url': SITE_URL,
        'name': SITE_NAME, 'inLanguage': 'en-GB', 'publisher': {'@id': person_id},
    }
    webpage = {
        '@type': 'ProfilePage' if profile_page else 'CollectionPage' if page in {'research.html', 'publications.html'} else 'ContactPage' if page == 'contact.html' else 'WebPage',
        '@id': url + '#webpage', 'url': url, 'name': full_title,
        'description': description, 'inLanguage': 'en-GB',
        'isPartOf': {'@id': website_id}, 'about': {'@id': person_id},
    }
    if profile_page:
        webpage['mainEntity'] = {'@id': person_id}
    graph = [person, website, webpage]
    if page != 'index.html':
        crumbs = [('Overview', SITE_URL)]
        if page.startswith('project-'):
            crumbs.append(('Research projects', SITE_URL + 'research.html'))
        crumbs.append((title, url))
        breadcrumb_id = url + '#breadcrumb'
        graph.append({
            '@type': 'BreadcrumbList', '@id': breadcrumb_id,
            'itemListElement': [{'@type': 'ListItem', 'position': i, 'name': name, 'item': item} for i, (name, item) in enumerate(crumbs, 1)],
        })
        webpage['breadcrumb'] = {'@id': breadcrumb_id}
    # Escape '<' so even future text containing a script end tag remains data.
    data = json.dumps({'@context': 'https://schema.org', '@graph': graph}, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    tags.append('<script type="application/ld+json">' + data + '</script>')
    return ''.join(tags)
