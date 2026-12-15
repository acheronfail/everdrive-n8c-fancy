"""Extract the headerless size, SHA-1 and release name from a No-Intro NES DAT."""
import hashlib
from pathlib import Path
import re
import sys


def convert(raw):
    rows = set()
    for name, size, sha in re.findall(
            r'rom \( name "(.*)\.unh" size (\d+) [^\n]+ sha1 ([\da-fA-F]{40})\b', raw.decode()):
        rows.add(f'{sha.lower()}\t{size}\t{name}')
    if not rows:
        raise ValueError('Expected a clrmamepro DAT containing headerless .unh entries')
    return '# SHA256 of source DAT: ' + hashlib.sha256(raw).hexdigest() + '\n' + '\n'.join(sorted(rows)) + '\n'


if __name__ == '__main__':
    path = Path(__file__).resolve().parents[1]/'catalogue/nes.tsv'
    path.write_text(convert(Path(sys.argv[1]).read_bytes()))
