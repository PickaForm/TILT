"""Validate the single data.js and compare it with legacy manifests if present."""

import json
import sys
from pathlib import Path
from urllib.parse import urlsplit

sys.dont_write_bytecode = True
from build_social_data import build_payload


ROOT = Path(__file__).resolve().parents[1]


def read_js(path):
    return json.loads(path.read_text(encoding='utf-8').split('=', 1)[1].strip(' ;\n'))


def decode_page(issue, number, encoded):
    if issue.get('scanLayout') == 'double-page':
        assert 0 <= encoded < len(issue['files'])
        side = 'right' if number == 1 or (number < len(issue['pages']) and number % 2) else 'left'
        return issue['files'][encoded], side
    assert 0 <= encoded < len(issue['files']) * 3
    return issue['files'][encoded // 3], (None, 'left', 'right')[encoded % 3]


collections = read_js(ROOT / 'data.js')
assert len(collections) == 20
assert (ROOT / 'netlify/social-data.js').read_text(encoding='utf-8') == (
    'export default ' + json.dumps(build_payload(), ensure_ascii=False, separators=(',', ':')) + ';\n'
)
assert len({collection['slug'] for collection in collections}) == len(collections)
assert (ROOT / 'index.html').is_file()
assert (ROOT / 'app.js').is_file()

legacy_home = ROOT / 'collections.js'
home = read_js(legacy_home) if legacy_home.exists() else None
issue_count = scan_count = gap_count = 0

for index, collection in enumerate(collections):
    slug = collection['slug']
    assert collection['name'] and collection['heading'] and collection['intro']
    assert urlsplit(collection['cover']).hostname == 'www.abandonware-magazines.org'
    if home:
        assert (slug, collection['name'], len(collection['issues'])) == (
            home[index]['slug'], home[index]['name'], home[index]['issues'])
        legacy_catalogue = read_js(ROOT / slug / 'src/catalogue.js')
        assert len(legacy_catalogue) == len(collection['issues'])
    else:
        legacy_catalogue = [None] * len(collection['issues'])

    assert len({issue['slug'] for issue in collection['issues']}) == len(collection['issues'])
    for issue, card in zip(collection['issues'], legacy_catalogue):
        assert issue['label'] and issue['date'] and issue['source']
        assert urlsplit(issue['cover']).hostname == 'www.abandonware-magazines.org'
        assert urlsplit(issue['source']).hostname == 'www.abandonware-magazines.org'
        assert issue['pages'] and len(issue['pages']) % 2 == 0
        assert issue.get('scanLayout') in (None, 'double-page')
        for number, encoded in enumerate(issue['pages'], 1):
            if encoded is None:
                gap_count += 1
                continue
            assert isinstance(encoded, int)
            file, _ = decode_page(issue, number, encoded)
            url = file if file.startswith('https://') else issue['base'] + file
            assert urlsplit(url).hostname in ('download.abandonware.org', 'www.abandonware-magazines.org'), (slug, issue['slug'])
            scan_count += 1
        issue_count += 1

        if card:
            assert (issue['slug'], issue['label'], issue['date'], issue['cover']) == (
                card['slug'], card['label'], card['date'], card['cover'])
            legacy = read_js(ROOT / slug / issue['slug'] / 'data.js')
            assert len(issue['pages']) == legacy['lastPage']
            assert issue.get('pageLabels', {}) == legacy.get('pageLabels', {})
            assert issue.get('notes', []) == [
                {'name': note['name'], 'text': note['text']}
                for note in legacy.get('notes', [])]
            assert issue.get('extras', []) == [
                {'name': extra['name'], 'src': extra['src']}
                for extra in legacy.get('extras', [])]
            for number, encoded in enumerate(issue['pages'], 1):
                old = legacy['pages'].get(str(number))
                if encoded is None:
                    assert old is None, (slug, issue['slug'], number)
                else:
                    file, side = decode_page(issue, number, encoded)
                    url = file if file.startswith('https://') else issue['base'] + file
                    assert old and url == old['src'], (slug, issue['slug'], number)
                    assert side == old.get('side')
        for extra in issue.get('extras', []):
            assert extra['name'] and urlsplit(extra['src']).hostname == 'download.abandonware.org'
    print(f'{collection["name"]}: {len(collection["issues"])} numéros', flush=True)

hebdogiciel = next(collection for collection in collections if collection['slug'] == 'hebdogiciel')
issues = {issue['slug']: issue for issue in hebdogiciel['issues']}
assert len(issues) == 161 and {'HS-01', 'HS-02', '042-045', '094-097', '146-149'} <= issues.keys()
assert issues['030']['pages'][9] // 3 == issues['030']['pages'][10] // 3
assert [issues['030']['pages'][9] % 3, issues['030']['pages'][10] % 3] == [1, 2]
assert issues['060']['pageLabels']['13'] == '12a' and issues['060']['pageLabels']['28'] == '24'
assert {slug: [number for number, page in enumerate(issue['pages'], 1) if page is None]
        for slug, issue in issues.items() if None in issue['pages']} == {
            '037': [20], '075': [20], '093': [11], '110': [9, 10], '137': [13, 14]}

jeux = next(collection for collection in collections if collection['slug'] == 'jeux-et-strategie')
folded = {issue['slug']: issue for issue in jeux['issues'] if issue.get('scanLayout') == 'double-page'}
assert set(folded) == {'019', '020', '027', '030', '052', '057', '058', 'NF-06'}
inventory = json.loads((ROOT / 'source/jeux-et-strategie/inventory.json').read_text(encoding='utf-8'))
assert sum(record.get('scanLayout') == 'double-page' for record in inventory) == len(folded)
for issue in folded.values():
    pages = issue['pages']
    assert pages[0] == pages[-1]
    for left, right in zip(pages[1:-1:2], pages[2:-1:2]):
        assert (left is None) == (right is None)
        if left is not None:
            assert left == right

st = next(collection for collection in collections if collection['slug'] == 'st-magazine')
st_issues = {issue['slug']: issue for issue in st['issues']}
assert len(st_issues) == 128 and {'001', '067', '079', '127', 'HS-01'} <= st_issues.keys()
st_inventory = json.loads((ROOT / 'source/st-magazine/inventory.json').read_text(encoding='utf-8'))
assert sum(item.get('sourceScanLayout') == 'numbered-spreads' for item in st_inventory) == 15
assert sum(item.get('sourceScanLayout') == 'single-pages' for item in st_inventory) == 10
assert st_issues['001']['pages'][1] // 3 == st_issues['001']['pages'][2] // 3
assert [st_issues['001']['pages'][1] % 3, st_issues['001']['pages'][2] % 3] == [1, 2]
assert st_issues['010']['pages'][1] // 3 == st_issues['010']['pages'][2] // 3
assert [number for number, page in enumerate(st_issues['067']['pages'], 1) if page is None] == [2]
assert None not in st_issues['079']['pages']
assert sum(page is None for issue in st_issues.values() for page in issue['pages']) == 26

micro = next(collection for collection in collections if collection['slug'] == 'micro-7')
micro_issues = {issue['slug']: issue for issue in micro['issues']}
assert len(micro_issues) == 14 and {'005', '011', '029', 'HS-00', 'HS-01'} <= micro_issues.keys()
assert [number for number, page in enumerate(micro_issues['005']['pages'], 1) if page is None] == [59, 60, 61, 62]
assert [number for number, page in enumerate(micro_issues['011']['pages'], 1) if page is None] == [51, 52, 93, 94]
assert [number for number, page in enumerate(micro_issues['012']['pages'], 1) if page is None] == [49, 50, 51, 52]
assert micro_issues['HS-00']['pages'][1] // 3 == micro_issues['HS-00']['pages'][2] // 3
assert [micro_issues['HS-00']['pages'][1] % 3, micro_issues['HS-00']['pages'][2] % 3] == [1, 2]
assert {slug for slug, issue in micro_issues.items() if issue.get('notes')} == {'020', '021', '028', '029'}

micro_mag = next(collection for collection in collections if collection['slug'] == 'micro-mag')
mag_issues = {issue['slug']: issue for issue in micro_mag['issues']}
assert len(mag_issues) == 16 and '002' not in mag_issues
assert {'001', '008', '009', '014', 'HS-01', 'HS-02', 'HS-13'} <= mag_issues.keys()
assert len(mag_issues['001']['pages']) == 136
assert [mag_issues['001']['pageLabels'][str(number)] for number in range(3, 7)] == ['2e1', '2e2', '2e3', '2e4']
assert [number for number, page in enumerate(mag_issues['008']['pages'], 1) if page is None] == [10, 71, 89, 90, 155]
assert [number for number, page in enumerate(mag_issues['009']['pages'], 1) if page is None] == [11, 13, 52, 73, 74, 92, 102, 116]
assert mag_issues['008']['pages'][-1] is not None and mag_issues['HS-01']['year'] is None
assert len(mag_issues['HS-13']['pages']) == 68 and None not in mag_issues['HS-13']['pages']

strad = next(collection for collection in collections if collection['slug'] == 'micro-strad')
strad_issues = {issue['slug']: issue for issue in strad['issues']}
assert len(strad_issues) == 10 and '007' not in strad_issues
assert {'001', '002', '004', '009', '010', 'HS-04'} <= strad_issues.keys()
assert [number for number, page in enumerate(strad_issues['002']['pages'], 1) if page is None] == [2, 3, 6, 7, 13, 18, 24, 33, 34, 55, 56, 57, 58, 59]
assert [number for number, page in enumerate(strad_issues['009']['pages'], 1) if page is None] == [40, 41, 42, 43, 44, 45]
assert strad_issues['004']['pages'][1] // 3 == strad_issues['004']['pages'][2] // 3
assert [strad_issues['004']['pages'][53] % 3, strad_issues['004']['pages'][56] % 3] == [1, 2]
assert strad_issues['004']['pages'][53] // 3 == strad_issues['004']['pages'][56] // 3
assert len(strad_issues['006']['extras']) == 1

assert issue_count == 1509
assert scan_count == 171137
assert gap_count == 4083
print(f'Validated {issue_count} issues, {scan_count} scans, {gap_count} missing positions.')
