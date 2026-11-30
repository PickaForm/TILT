"""Validate every generated catalogue and remote reader manifest."""
import json
from html import unescape
from pathlib import Path
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[1]
SLUGS = ('tilt', 'amiga-news', 'amstar', 'amstrad-100', 'amstrad-magazine', 'am-mag',
         'atari-1st', 'atari-magazine', 'cpc', 'gen-4', 'joystick', 'micronews')
EXPECTED = (139, 117, 50, 49, 31, 22, 18, 53, 60, 201, 299, 50)
EDITORIAL = json.loads((ROOT / 'source/editorial.json').read_text(encoding='utf-8'))


def js(path):
    return json.loads(path.read_text(encoding='utf-8').split('=', 1)[1].strip(' ;\n'))


total = scans = missing = 0
for slug, expected in zip(SLUGS, EXPECTED):
    magazine = ROOT / slug
    catalogue = js(magazine / 'src/catalogue.js')
    assert len(catalogue) == expected, (slug, len(catalogue), expected)
    assert len({item['slug'] for item in catalogue}) == expected, slug
    gallery = magazine / 'src/index.html'
    assert gallery.is_file(), slug
    gallery_html = unescape(gallery.read_text(encoding='utf-8'))
    assert EDITORIAL[slug]['title'] in gallery_html, slug
    assert EDITORIAL[slug]['intro'] in gallery_html, slug
    assert EDITORIAL[slug]['source'] in gallery_html, slug
    assert 'Le magazine, page après page.' not in gallery_html, slug
    for card in catalogue:
        path = magazine / card['slug']
        assert (path / 'index.html').is_file(), path
        issue = js(path / 'data.js')
        assert issue['slug'] == card['slug'], path
        assert issue['lastPage'] == card['lastPage'] and issue['lastPage'] % 2 == 0, path
        assert issue['scanCount'] == len(issue['pages']), path
        gaps = [n for n in range(1, issue['lastPage'] + 1) if str(n) not in issue['pages']]
        assert issue['missing'] == gaps, path
        assert card['missingCount'] == len(gaps), path
        assert urlsplit(card['cover']).hostname == 'www.abandonware-magazines.org', path
        assert urlsplit(issue['source']).hostname == 'www.abandonware-magazines.org', path
        for page, scan in issue['pages'].items():
            assert 1 <= int(page) <= issue['lastPage'], (path, page)
            assert urlsplit(scan['src']).hostname == 'download.abandonware.org', (path, page, scan['src'])
            assert scan['src'].lower().split('?', 1)[0].endswith(('.jpg', '.jpeg', '.png', '.webp', '.gif')), (path, page)
        for extra in issue.get('extras', []):
            assert urlsplit(extra['src']).hostname in ('download.abandonware.org', 'www.abandonware-magazines.org'), (path, extra)
        total += 1
        scans += len(issue['pages'])
        missing += len(gaps)
    print(f'{slug}: {len(catalogue)} numéros', flush=True)

home = js(ROOT / 'collections.js')
assert len(home) == len(SLUGS)
assert [card['issues'] for card in home] == list(EXPECTED)
print(f'Validated {total} issues, {scans} page positions and {missing} missing positions.')
