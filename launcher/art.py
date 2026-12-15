"""Optional, explicit Libretro box art import. Only public artwork paths are requested."""
import argparse
import concurrent.futures
import hashlib
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import quote

REPO = 'libretro-thumbnails/Nintendo_-_Nintendo_Entertainment_System'


def key(title):
    title = re.split(r'[\[(]', title)[0].strip().lower()
    return re.sub('[^a-z0-9]', '', re.sub(r', the\b|^the ', '', title))


def matches(games, tree):
    boxes = {}
    for entry in tree['tree']:
        path = entry['path']
        if path.startswith('Named_Boxarts/') and path.endswith('.png'):
            boxes.setdefault(key(Path(path).stem), []).append(entry)
    for game in sorted(games.rglob('*')):
        if game.suffix.lower() != '.nes' or game.with_suffix('.png').exists():
            continue
        choices = boxes.get(key(game.stem), [])
        if not choices:
            continue
        # Use the organised No-Intro region, with short tags for loose files.
        tag = re.search(r'\((Japan|Europe|USA|World|J|E|U)(?:, [A-Za-z ]+)*\)', game.stem)
        region = tag[1] if tag else 'USA'
        region = {'J': 'Japan', 'E': 'Europe', 'U': 'USA'}.get(region, region)

        def score(entry):
            name = entry['path']
            return (region not in name, 'World' not in name, entry['mode'] == '120000', len(name))

        yield game, min(choices, key=score)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('games', type=Path)
    p.add_argument('index', type=Path)
    p.add_argument('--download', action='store_true')
    args = p.parse_args()
    tree = json.loads(args.index.read_text())
    items = list(matches(args.games, tree))
    print(f'{len(items)} matches, {sum(e["size"] for _, e in items) // 1048576} MiB', flush=True)
    if not args.download:
        return

    blobs = {entry['sha'] for entry in tree['tree'] if entry['path'].startswith('Named_Boxarts/')}

    def fetch(pair):
        game, entry = pair
        url = f'https://raw.githubusercontent.com/{REPO}/{tree["sha"]}/' + quote(entry['path'])
        try:
            raw = subprocess.check_output(['curl', '-fsSL', '--max-time', '30', '--retry', '2', url])
            digest = hashlib.sha1(b'blob %d\0' % len(raw) + raw).hexdigest()
            # GitHub serves the target bytes for some symlink entries. Require
            # that the content is itself a box art blob in this revision.
            if entry['mode'] == '120000':
                if digest == entry['sha']:
                    target = Path(raw.decode()).name
                    url = url.rsplit('/', 1)[0] + '/' + quote(target)
                    raw = subprocess.check_output(['curl', '-fsSL', '--max-time', '30', '--retry', '2', url])
                    digest = hashlib.sha1(b'blob %d\0' % len(raw) + raw).hexdigest()
                if digest not in blobs:
                    raise ValueError('unlisted image')
            elif digest != entry['sha']:
                raise ValueError('bad digest')
            if not raw.startswith(b'\x89PNG'):
                raise ValueError('bad image')
            with game.with_suffix('.png').open('xb') as f:
                f.write(raw)
            return 1
        except (OSError, subprocess.CalledProcessError, ValueError):
            print('Skipped', entry['path'], flush=True)
            return 0

    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        print('Saved', sum(pool.map(fetch, items)), 'covers')


if __name__ == '__main__':
    main()
