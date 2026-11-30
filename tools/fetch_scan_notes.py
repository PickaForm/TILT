"""Collect the source site's issue scan notes without downloading archives."""
import argparse
import concurrent.futures
import json
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

from build_remote_site import ROOT, COLLECTIONS, filtered_issues

parser = argparse.ArgumentParser()
parser.add_argument('slugs', nargs='*')
requested = set(parser.parse_args().slugs)


def fetch(task):
    mag_id, issue_id = task
    url = f'https://www.abandonware-magazines.org/affiche_mag.php?mag={mag_id}&num={issue_id}&infos=oui'
    for attempt in range(4):
        try:
            response = requests.get(url, timeout=60)
            response.raise_for_status()
            soup = BeautifulSoup(response.content.decode('utf-8', errors='replace'), 'html.parser')
            candidates = []
            for table in soup.find_all('table'):
                text = table.get_text('\n', strip=True)
                if len(text) < 2000 and any(word in text.lower() for word in ('scann', 'manqu', 'complet')):
                    candidates.append(text)
            if candidates:
                return issue_id, min(candidates, key=len), None
            return issue_id, '', None
        except requests.RequestException as error:
            if attempt == 3:
                return issue_id, '', str(error)
            time.sleep(2 ** attempt)


for collection in COLLECTIONS:
    slug = collection['slug']
    if requested and slug not in requested:
        continue
    source = ROOT / 'source' / slug
    inventory = filtered_issues(slug, json.loads((source / 'inventory.json').read_text(encoding='utf-8')))
    target = source / 'scan-notes.json'
    notes = {}
    pending = [(collection['mag_id'], issue['id']) for issue in inventory if issue['id'] not in notes]
    errors = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        for index, (issue_id, note, error) in enumerate(executor.map(fetch, pending), 1):
            notes[issue_id] = note
            if error:
                errors.append((issue_id, error))
            if index % 25 == 0:
                target.write_text(json.dumps(notes, ensure_ascii=False), encoding='utf-8')
                print(f'{slug}: {index}/{len(pending)} notes', flush=True)
    target.write_text(json.dumps(notes, ensure_ascii=False), encoding='utf-8')
    print(f'{slug}: {len(notes)} notes, {len(errors)} errors', flush=True)
