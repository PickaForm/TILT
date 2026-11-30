"""Remove redundant local scans and cached HTML after remote manifests validate."""
import gzip
import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1].resolve()
TILT = ROOT / 'tilt'
assert TILT.is_dir() and (TILT / 'src/index.html').is_file()
subprocess.run([sys.executable, str(ROOT / 'tools/verify_remote.py')], check=True)


def checked(path):
    resolved = path.resolve()
    if not resolved.is_relative_to(ROOT) or resolved == ROOT:
        raise RuntimeError(f'Unsafe cleanup target: {resolved}')
    return resolved


def remove_tree(directory):
    directory = checked(directory)
    if not directory.exists():
        return 0, 0
    files = 0
    size = 0
    for base, folders, names in os.walk(directory, topdown=False, followlinks=False):
        base = checked(Path(base))
        for name in names:
            file = checked(base / name)
            size += file.stat().st_size
            file.unlink()
            files += 1
        for name in folders:
            folder = checked(base / name)
            folder.rmdir()
    directory.rmdir()
    return files, size


def remove_file(path):
    path = checked(path)
    if not path.exists():
        return 0, 0
    size = path.stat().st_size
    path.unlink()
    return 1, size


removed_files = removed_bytes = 0


def remove(target):
    global removed_files, removed_bytes
    count, size = remove_tree(target) if target.is_dir() else remove_file(target)
    removed_files += count
    removed_bytes += size


for album in [TILT / 'source/albums.json', *sorted((ROOT / 'source').glob('*/albums.json'))]:
    if not album.exists():
        continue
    checked(album)
    compressed = checked(album.with_suffix('.json.gz'))
    temporary = checked(album.with_suffix('.json.gz.part'))
    with album.open('rb') as source, gzip.open(temporary, 'wb', compresslevel=9) as output:
        while chunk := source.read(1024 * 1024):
            output.write(chunk)
    with gzip.open(temporary, 'rb') as stream:
        assert stream.read(1), temporary
    temporary.replace(compressed)
    remove(album)

for target in (TILT / 'source/archives', TILT / 'source/covers', TILT / 'source/info', TILT / 'src/covers'):
    remove(target)
remove(TILT / 'tools')
remove(ROOT / 'tools/__pycache__')
remove(ROOT / 'source/download-errors.json')
remove(TILT / 'source/download-errors.json')
remove(TILT / 'source/extraction-audit.json')
remove(ROOT / 'amiga-news/anews-3-anews')

for issue in TILT.iterdir():
    if issue.is_dir() and (issue / 'data.js').is_file():
        remove(issue / 'img')
        remove(issue / 'notes')

for folder in [TILT / 'source', ROOT / 'source', *sorted((ROOT / 'source').iterdir())]:
    if not folder.is_dir():
        continue
    for html in folder.glob('*.html'):
        remove(html)
    remove(folder / 'info')

for transient in ('download-small.log', 'album-progress.log', 'notes-progress.log',
                  'qa-gen4-reader.png', 'qa-gen4-gallery.png', 'qa-gen4-spread.png', 'qa-home.png',
                  'theme-dark-qa.png', 'amiga-gallery-qa.png', 'amiga-albums.log',
                  'amiga-notes.log'):
    remove(ROOT / transient)
remove(ROOT / '.playwright-mcp')

print(f'Removed {removed_files:,} files, {removed_bytes / 1024**3:.2f} GiB.')
