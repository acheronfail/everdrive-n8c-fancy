"""Build offline Browse metadata from Libretro's NES genre and maxusers DATs."""
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys

CATALOGUE = Path(__file__).resolve().parents[1]/'catalogue'


def fields(raw, pattern):
    by_name = defaultdict(set)
    for name, value in re.findall(r'comment "([^"]+)"\s+' + pattern, raw.decode()):
        by_name[name].add(value)
    return {name: next(iter(values)) for name, values in by_name.items() if len(values) == 1}


def main(genre_dat, users_dat):
    raw = [Path(p).read_bytes() for p in (genre_dat, users_dat)]
    genre = fields(raw[0], r'genre "([^"]+)"')
    users = fields(raw[1], r'users (\d+)')
    releases = {row.split('\t')[2] for row in (CATALOGUE/'nes.tsv').read_text().splitlines()
                if not row.startswith('#')}
    rows = []
    for name in sorted(releases):
        # Earlier DATs omit a trailing English-language tag on Japanese releases.
        key = name
        if key not in genre and key not in users and name.endswith(' (Japan) (En)'):
            key = name.removesuffix(' (En)')
        if key in genre or key in users:
            rows.append('  '+json.dumps(name)+': '+json.dumps([genre.get(key), int(users.get(key, 0))]))
    if not genre or not users or not rows:
        raise ValueError('Expected NES genre and maxusers DAT files, in that order')
    (CATALOGUE/'browse.json').write_text('{\n'+',\n'.join(rows)+'\n}\n')
    print(len(rows), 'tagged releases')
    for data in raw:
        print(hashlib.sha256(data).hexdigest())


if __name__ == '__main__':
    main(*sys.argv[1:])
