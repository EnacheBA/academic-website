# Bogdan-Adrian Enache — academic and research website

The [academic website of Bogdan-Adrian Enache](https://enacheba.github.io/academic-website/) (Bogdan Enache), Associate Professor at POLITEHNICA Bucharest. Research interests include electrical measurement, signal processing, battery modelling, energy storage, advanced statistics and artificial intelligence.

Website: https://enacheba.github.io/academic-website/ A dependency-free, responsive static website with 23 pages, 16 detailed research projects, an automatically maintained publication catalogue, career and teaching profiles, a portrait, and a printable professional CV.

## Build and preview

Requires Python 3. No package installation or external font/CDN is required.

```sh
python3 scripts/build.py --public --output docs
python3 scripts/check.py --public --output docs
python3 -m http.server 4173 --bind 127.0.0.1 --directory docs
```

Open http://127.0.0.1:4173. The JSON files in `data/` are the editable content; `scripts/build.py` renders HTML and BibTeX. `styles.css` and `app.js` supply layout, mobile navigation and bibliography filtering. All records remain readable with JavaScript disabled.

## Content

The publication catalogue includes authors, titles, dates, venues, DOIs, and volume and pagination details where available. Project pages distinguish personal appointments from consortium dates and budgets. The build exports bibliographic data without editorial notes or research provenance.

`scripts/prepare_publications.py` is the original catalogue bootstrap and applies `scripts/curated_metadata.py`; do not rerun it on the maintained catalogue, because it overwrites later imports and manual edits. Monthly updates use `scripts/sync_orcid.py` instead. The `research/` directory supports editorial maintenance and is not deployed to the website.

## Public deployment

This repository and its GitHub Pages website are public, as requested by the owner. GitHub Pages uses **GitHub Actions** as its publishing source. `.github/workflows/academic-site.yml` builds the public `docs/` directory from `main`, validates it, commits generated changes, uploads the Pages artifact and deploys it directly. Source edits pushed to `main` also run this pipeline. It uses GitHub's built-in, short-lived `GITHUB_TOKEN` and Pages identity token; no personal access token, ORCID credentials, Codex installation or local computer is required.

## Monthly ORCID updates

The **Academic website — monthly ORCID update and publish** workflow runs on the **15th of every month at 09:15 Europe/Bucharest**, including daylight-saving changes. GitHub may delay scheduled starts during busy periods. For an immediate update, open [Actions](https://github.com/EnacheBA/academic-website/actions/workflows/academic-site.yml), choose **Run workflow**, and select `main`.

Each scheduled or manual run:

1. Tests the importer, then reads the public works for ORCID `0000-0001-9979-3837` using the anonymous read-only API. Exact-DOI Crossref metadata can fill missing bibliographic fields.
2. Matches existing records by stored ORCID identifiers, normalised DOI, and normalised title/alternate title. Similar titles, conflicting identifiers and incomplete entries go into the review report rather than creating duplicate or unverified publications.
3. Adds complete new works and updates fields previously imported by the workflow when they have not been edited manually. It preserves the original curated catalogue and never deletes publications because ORCID omits them or changes their visibility.
4. Rebuilds the site deterministically. Publication changes update the catalogue page, year/type filters, counts on the homepage and CV, and JSON/BibTeX downloads. Unaffected generated files remain identical. All pages, internal links, metadata and exports are checked before changes are committed or published.
5. Publishes the validated artifact to GitHub Pages and checks that the live homepage, publications page, CV and downloads match the build. A fetch, test or build failure stops publication and leaves the previous live site available.

The workflow publishes directly because a commit made with `GITHUB_TOKEN` does not trigger a second Pages build. Routine pushes rebuild/publish but do not perform an extra ORCID scan; scheduled and manually dispatched runs do.

Run history, failures and summaries are available in the Actions link above. `data/orcid-sync.json` records the last completed reconciliation and identifier mappings; it is committed after validation on each scan, including scans with no new papers. This provides a durable check history and repository activity during quiet publication periods. `data/orcid-review.json` contains unresolved records; both files are also retained as a workflow artifact for 90 days. They are **not deployed** to the public site. A completed reconciliation timestamp is not itself proof of a successful deployment: check the workflow's deploy and live-verification jobs.

`data/orcid-sync-config.json` contains explicitly reviewed matches and metadata corrections with publisher/institution links. Resolve a review item by adding a verified match or override there, then run the workflow again. Existing professional biography, projects and Google Scholar citation statistics are not inferred from ORCID works; Scholar statistics retain their stated observation date. No ORCID record is modified by this workflow.

If the repository or Actions is disabled, or permissions change, GitHub cannot run the job. Public repositories with no activity for 60 days can have schedules disabled; the normal monthly check commits avoid relying on publication activity alone. Failure notifications follow the repository owner's GitHub Actions notification settings.

The public edition has page-specific search descriptions, canonical links, Person/ProfilePage structured data, social sharing metadata and a sitemap. It omits the private-review banner and conversation link.

Only professional content, university email and the portrait are deployed. No tracking, analytics, external fonts, embedded third-party media or contact-form data collection is used.

The earlier Sites URL remains a separate owner-only review snapshot. `.openai/hosting.json` identifies it; changing GitHub visibility does not change its audience. To build that review edition locally, run `python3 scripts/build.py` and `python3 scripts/check.py` without `--public`. Do not publish review output to GitHub Pages. Credentials must never be committed.

## Validation

`python3 scripts/check.py --public --output docs` validates all internal links and anchors, one H1 per page, image alt text, public indexing, unique titles and descriptions, canonical URLs, structured data and sitemap coverage, distinct identifiers and DOIs, complete Scholar source coverage, BibTeX record counts, and exclusion of the raw CV and private review page. Browser checks cover desktop/mobile layouts, search, year filtering, empty results/reset and disclosure records.

## Google discovery and indexing

The canonical public address is https://enacheba.github.io/academic-website/. Add this exact **URL-prefix property** in [Google Search Console](https://search.google.com/search-console/); GitHub owns the `github.io` domain, so domain/DNS verification is not appropriate here. After verifying ownership, submit [sitemap.xml](https://enacheba.github.io/academic-website/sitemap.xml) in Sitemaps and inspect the homepage URL to request indexing. Search Console provides the authoritative indexing status; a search query alone does not.

Google reads robots rules only from the host root (`https://enacheba.github.io/robots.txt`). The generated file inside `/academic-website/` does not control host-level crawling or automatically advertise the sitemap to Google. The root currently returns 404, which does not block crawling. Direct sitemap submission is therefore the preferred discovery route.

Ownership of this URL-prefix property was verified in Google Search Console on **4 November 2026** using the HTML tag retained in `scripts/seo.py`. Preserve that public verification tag in future builds. The homepage was initially reported as unknown to Google; an indexing request was accepted and added to Google's priority crawl queue on the same date. This confirms the request, not completed indexing.

The 23-page sitemap was submitted on **4 November 2026**. Google's live URL test fetched it successfully with crawling allowed. The separate Sitemaps report initially reported **Couldn't fetch**, so the sitemap was resubmitted after that successful live test. Check the Sitemaps report for successful processing; Google retries failed fetches, and a successful live test does not itself confirm sitemap processing. Keep this dated status separate from the current report.

All public pages serve static HTML, including the full publication catalogue, without requiring JavaScript. Titles and descriptions identify the person and page topic; structured data connects the profile to ORCID, Google Scholar, ResearchGate and GitHub. Keep canonical URLs and sitemap entries aligned. Publish accurate changes without keyword stuffing, invented name variants or arbitrary sitemap modification dates. Indexing and ranking remain Google's decisions and may take days or weeks after submission.
