"""Build tiny static catalogues and readers from Abandonware Magazines image URLs."""

import json
import gzip
import re
import shutil
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path
from unicodedata import normalize

from page_parser import page_numbers, simplify


ROOT = Path(__file__).resolve().parents[1]
COLLECTIONS = json.loads((ROOT / 'source/collections.json').read_text(encoding='utf-8'))
EDITORIAL = json.loads((ROOT / 'source/editorial.json').read_text(encoding='utf-8'))
TILT = ROOT / 'tilt'
CATALOGUE = 'window.TILT_CATALOGUE = '
ISSUE = 'window.TILT_ISSUE = '


def read_js(path):
    return json.loads(path.read_text(encoding='utf-8').split('=', 1)[1].strip(' ;\n'))


def read_source_json(path):
    if path.exists():
        return json.loads(path.read_text(encoding='utf-8'))
    with gzip.open(str(path) + '.gz', 'rt', encoding='utf-8') as stream:
        return json.load(stream)


def write_js(path, prefix, data):
    path.write_text(prefix + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';\n', encoding='utf-8')


def compact_issue(data):
    for scan in data['pages'].values():
        scan.pop('original', None)
        scan.pop('width', None)
        scan.pop('height', None)
        if scan.get('side') is None:
            scan.pop('side', None)
    data.pop('archive', None)
    data.pop('title', None)
    return data


def filtered_issues(slug, issues):
    filtered = [issue for issue in issues if not (slug == 'gen-4' and issue['listing_page'] == 11 or slug == 'joystick' and issue['listing_page'] == 12 or slug == 'amiga-news' and issue['listing_page'] == 8)]
    if slug == 'amiga-news':
        filtered.sort(key=lambda issue: (issue['listing_page'] == 7, int(re.search(r'Numéro\s+(\d+)', issue['title']).group(1))))
    return filtered


def source_key(value):
    return ''.join(c for c in normalize('NFKD', value).casefold() if c.isalnum())


def extra_image(filename, numbers):
    stem = simplify(Path(filename).stem)
    if re.fullmatch(r'scan\d{4,}', stem):
        return True
    if any(word in stem for word in ('disquette', 'diskette', 'cd-rom', 'cdrom', 'supplement', 'poster', 'carte ', 'k7_', 'logo', 'encart', 'bonus', 'clavier ', 'abonnement')):
        return True
    if re.search(r'\bdk\s*\d+', stem) or re.search(r'\bface[_ -]?[ab]\b', stem):
        return True
    if numbers and max(numbers) > 500:
        return True
    return False


def issue_identity(title, source_id):
    match = re.match(r'Numéro\s+(.+?)\s*-\s*(.*)', title, re.IGNORECASE)
    if not match:
        raise ValueError(f'Unexpected issue title: {title}')
    number, date = match.groups()
    slug = re.sub(r'[^a-z0-9]+', '-', simplify(number)).strip('-')
    slug = re.sub(r'(?<!\d)0+(?=\d)', '', slug)
    if slug.isdigit():
        slug = slug.zfill(3)
    if not slug:
        slug = f'issue-{source_id}'
    label = f'N° {number}' if number[0].isdigit() else number
    kind = 'regular' if number[0].isdigit() and re.fullmatch(r'\d+', number) else 'special'
    years = re.findall(r'\b(?:19|20)\d{2}\b', date)
    year = int(years[-1]) if years else None
    return slug, label, date.strip() or 'Date inconnue', year, kind


def map_album(images):
    pages = {}
    extras = []
    for image in images:
        filename = image['filename']
        stem = simplify(Path(filename).stem)
        leading = re.match(r'^(\d{1,3})(?:[ _.-]+)(?!\d)', stem)
        numbers = [int(leading.group(1))] if leading and not re.search(r'\bpage\b', stem) else page_numbers(filename)
        if extra_image(filename, numbers) or not numbers or 0 in numbers:
            extras.append({'name': filename, 'src': image['url']})
            continue
        for index, number in enumerate(numbers):
            scan = {'src': image['url'], 'side': ('left' if index == 0 else 'right') if len(numbers) == 2 else None, 'original': filename}
            # The source sometimes includes several versions of a page. Its first
            # listing is the main scan; the rest remain available as annexes.
            if str(number) in pages:
                extras.append({'name': filename, 'src': image['url']})
            else:
                pages[str(number)] = scan
    numbered = [int(number) for number in pages]
    if len(numbered) >= 25 and max(numbered) >= len(numbered) * 1.7 and sum(number % 2 == 0 for number in numbered) <= len(numbered) * .1:
        # Several albums name each landscape scan after its right-hand page:
        # 001 (front), 003 (pages 2–3), 005 (pages 4–5), ...
        for number in sorted(numbered):
            if number > 1 and number % 2 and str(number - 1) not in pages and pages[str(number)]['side'] is None:
                pages[str(number - 1)] = {**pages[str(number)], 'side': 'left'}
                pages[str(number)]['side'] = 'right'
    return pages, extras


def complete_issue(slug, label, date, year, kind, collection, source, cover, images):
    pages, extras = map_album(images)
    if not pages:
        raise ValueError(f'No numbered pages: {collection} {label}')
    last_page = max(map(int, pages))
    if last_page % 2:
        last_page += 1
    missing = [number for number in range(1, last_page + 1) if str(number) not in pages]
    return {
        'slug': slug, 'magazine': collection, 'label': label, 'date': date,
        'source': source, 'lastPage': last_page, 'scanCount': len(pages),
        'missing': missing, 'pages': pages, 'pageLabels': {},
        'extras': extras, 'notes': [],
    }, {
        'slug': slug, 'label': label, 'date': date, 'year': year,
        'kind': kind, 'cover': cover, 'lastPage': last_page,
        'missingCount': len(missing),
    }


def make_gallery_html(slug, name, mag_id, catalog):
    years = [issue['year'] for issue in catalog if issue['year']]
    period = f'{min(years)}–{max(years)}' if years else 'Les archives'
    from html import escape
    name = escape(name)
    story = EDITORIAL[slug]
    story_title = escape(story['title'])
    story_intro = escape(story['intro'])
    story_source = escape(story['source'], quote=True)
    return f'''<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="Les couvertures de {name}, à feuilleter page après page."><title>{name} — Les archives</title>
<link rel="icon" href="favicon.svg" type="image/svg+xml"><link rel="stylesheet" href="style.css"></head>
<body class="gallery-page"><header class="gallery-header">
<div class="masthead collection-masthead" aria-label="{name}">{name}<span>·</span></div>
<div class="header-text"><a class="home-link" href="../../index.html">← Tous les magazines</a>
<p class="eyebrow">Les archives · {period}</p><h1>{story_title}</h1>
<p class="lede">{story_intro}</p>
<a class="story-source" href="{story_source}" target="_blank" rel="noopener noreferrer">L’histoire de la revue ↗</a></div></header>
<nav class="filters" aria-label="Filtres de la galerie"><div class="filter-tabs" role="group" aria-label="Type de numéro">
<button class="filter-button active" type="button" data-kind="all" aria-pressed="true">Tous</button>
<button class="filter-button" type="button" data-kind="regular" aria-pressed="false">Numéros</button>
<button class="filter-button" type="button" data-kind="special" aria-pressed="false">Hors-série</button></div>
<div class="filter-right"><label for="year-filter">Année</label><select id="year-filter"><option value="all">Toutes</option></select>
<span id="result-count" aria-live="polite"></span></div></nav>
<main id="gallery" class="cover-grid" aria-label="Couvertures des magazines"></main>
<footer class="gallery-footer"><span>Une lecture des archives de <em>{name}</em>.</span>
<a href="https://www.abandonware-magazines.org/affiche_mag.php?mag={mag_id}" target="_blank" rel="noopener noreferrer">Scans : Abandonware Magazines ↗</a></footer>
<script src="catalogue.js"></script><script src="gallery.js"></script></body></html>
'''


def build_new_collections():
    template = (TILT / 'src/issue-template.html').read_text(encoding='utf-8')
    total = 0
    for collection in COLLECTIONS:
        slug, name = collection['slug'], collection['name']
        destination = ROOT / slug
        source = ROOT / 'source' / slug
        inventory = filtered_issues(slug, json.loads((source / 'inventory.json').read_text(encoding='utf-8')))
        albums = read_source_json(source / 'albums.json')
        scan_notes = json.loads((source / 'scan-notes.json').read_text(encoding='utf-8')) if (source / 'scan-notes.json').exists() else {}
        assets = destination / 'src'
        assets.mkdir(parents=True, exist_ok=True)
        for filename in ('gallery.js', 'viewer.js', 'style.css', 'favicon.svg'):
            shutil.copy2(TILT / 'src' / filename, assets / filename)
        (assets / 'style.css').write_text((assets / 'style.css').read_text(encoding='utf-8') +
            '\n.collection-masthead{font-size:clamp(36px,5.5vw,85px);letter-spacing:-.075em;line-height:.95;white-space:normal;overflow-wrap:anywhere;max-width:690px}' +
            '\n.home-link{display:inline-block;margin-bottom:22px;color:#d92257;font-size:12px;font-weight:700;text-decoration:none}\n', encoding='utf-8')
        (assets / 'issue-template.html').write_text(template.replace('Tilt', name), encoding='utf-8')
        catalog = []
        used = set()
        for item in inventory:
            issue_slug, label, date, year, kind = issue_identity(item['title'], item['id'])
            if slug == 'amiga-news' and item['listing_page'] == 7:
                number = int(re.search(r'Numéro\s+(\d+)', item['title']).group(1))
                issue_slug = f'anews-{number:03d}'
                label = f'N° {number:02d} · ANews'
                kind = 'special'
            if issue_slug in used:
                issue_slug += '-' + item['id']
            used.add(issue_slug)
            data, card = complete_issue(issue_slug, label, date, year, kind, name,
                item['source_page'], item['cover_url'], albums[item['id']])
            if scan_notes.get(item['id']):
                data['notes'] = [{'name': 'Note du site source', 'text': scan_notes[item['id']]}]
            directory = destination / issue_slug
            directory.mkdir(exist_ok=True)
            (directory / 'index.html').write_text(template.replace('Tilt', name), encoding='utf-8')
            write_js(directory / 'data.js', ISSUE, compact_issue(data))
            catalog.append(card)
        write_js(assets / 'catalogue.js', CATALOGUE, catalog)
        (assets / 'index.html').write_text(make_gallery_html(slug, name, collection['mag_id'], catalog), encoding='utf-8')
        print(f'{name}: {len(catalog)} issues, {sum(c["missingCount"] for c in catalog)} missing positions')
        total += len(catalog)
    return total


def match_tilt_scan(scan, images, by_key):
    original = scan['original'].replace('\\', '/').split('/')[-1]
    exact = by_key.get(source_key(original))
    if exact:
        return exact
    nums = page_numbers(original)
    if not nums:
        return None
    candidates = [image for image in images if page_numbers(image['filename']) == nums]
    if not candidates:
        return None
    return max(candidates, key=lambda image: SequenceMatcher(None, source_key(original), source_key(image['filename'])).ratio())


def convert_tilt():
    inventory = json.loads((TILT / 'source/inventory.json').read_text(encoding='utf-8'))
    albums = read_source_json(TILT / 'source/albums.json')
    catalog = read_js(TILT / 'src/catalogue.js')
    lost = []
    for item, card in zip(inventory, catalog):
        path = TILT / card['slug'] / 'data.js'
        data = read_js(path)
        images = albums[item['id']]
        by_key = {source_key(image['filename']): image for image in images}
        for number, scan in list(data['pages'].items()):
            if scan['src'].startswith('https://'):
                continue
            match = match_tilt_scan(scan, images, by_key)
            if match:
                scan['src'] = match['url']
            else:
                del data['pages'][number]
                lost.append((card['slug'], number, scan['original']))
        if card['slug'] == '082' and '145' not in data['pages']:
            # This file exists on the image server (HTTP 200), although the
            # source album does not link it.
            image_144 = data['pages']['144']['src']
            data['pages']['145'] = {
                'src': image_144.replace('Page%20144.jpg', 'Page%20145.jpg'),
                'side': None, 'original': 'TILT 082 (Octobre 1990) Page 145.jpg',
            }
        for extra in data.get('extras', []):
            if not extra.get('src', '').startswith('img/'):
                continue
            match = match_tilt_scan({'original': extra.get('original', extra['name'])}, images, by_key)
            if match:
                extra['src'] = match['url']
            else:
                extra['src'] = data['source']
        data['missing'] = [number for number in range(1, data['lastPage'] + 1) if str(number) not in data['pages']]
        data['scanCount'] = len(data['pages'])
        card['missingCount'] = len(data['missing'])
        card['cover'] = item['cover_url']
        write_js(path, ISSUE, compact_issue(data))
    write_js(TILT / 'src/catalogue.js', CATALOGUE, catalog)
    print(f'Tilt: {len(catalog)} issues, {len(lost)} scans unavailable in online album')
    for entry in lost:
        print('  missing remotely:', entry)


if __name__ == '__main__':
    count = build_new_collections()
    convert_tilt()
    print(f'Total: {count + 139} issues')
