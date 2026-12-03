#!/usr/bin/env python3
"""Check that GitHub Pages serves the published catalogue and affected pages."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import time
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
BASE = 'https://enacheba.github.io/academic-website/'
FILES = ('index.html', 'publications.html', 'cv.html', 'publications.bib', 'data/publications.json')


def main():
    pending = list(FILES)
    def check(name):
        url = BASE + name + '?verify=' + os.environ.get('GITHUB_RUN_ID', 'manual')
        try:
            with urlopen(Request(url, headers={'Cache-Control': 'no-cache'}), timeout=30) as response:
                actual = response.read()
            return name, actual == (ROOT / 'docs' / name).read_bytes()
        except OSError:
            return name, False
    for attempt in range(6):
        with ThreadPoolExecutor(max_workers=5) as pool:
            pending = [name for name, matches in pool.map(check, pending) if not matches]
        if not pending:
            print('PASS: live homepage, publications, CV, BibTeX and catalogue match the published build.')
            if os.environ.get('GITHUB_STEP_SUMMARY'):
                with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as summary:
                    summary.write('## Live website verified\n\nThe homepage, publications page, CV, BibTeX and JSON catalogue match the published build.\n')
            return
        print('Waiting for deployment propagation: ' + ', '.join(pending), flush=True)
        if attempt < 5:
            time.sleep(20)
    raise SystemExit('Live verification failed: ' + ', '.join(pending))


if __name__ == '__main__':
    main()
