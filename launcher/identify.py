"""Offline NES identification. Only exact catalogue matches can get a check."""
from collections import defaultdict
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import unicodedata

DB = Path(__file__).resolve().parents[1]/'catalogue'
# Order is the badge ABI shared with video.s.
KINDS = ('Unrecognised', 'Official', 'Hacks', 'Homebrew', 'Translations', 'Unlicensed', 'Prototypes')
REGION = re.compile(r' \((USA|Europe|Japan|World|Asia|Taiwan|China|Spain|Korea|Russia|Brazil|Hong Kong|'
                    r'Australia|Canada|France|Germany|Italy|Sweden|United Kingdom)(?:, [A-Za-z ]+)*\)')


def classify(name):
    if re.search(r'\((Proto|Beta|Demo|Sample)(?: |\))', name):
        return 'Prototypes'
    if '(Pirate)' in name:
        return 'Unlicensed'
    if '(Aftermarket)' in name:
        return 'Homebrew'
    if '(Unl)' in name:
        return 'Unlicensed'
    if '(Hack)' in name:
        return 'Hacks'
    # Keep unclear, bad and non-game entries out of the official set.
    if not REGION.search(name) or '[' in name or re.search(r'\((BIOS|Bad|Test|Program|Kiosk)', name):
        return 'Unrecognised'
    return 'Official'


def database():
    names = defaultdict(set)
    for line in (DB/'nes.tsv').read_text().splitlines():
        if line.startswith('#'):
            continue
        sha, size, name = line.split('\t')
        names[int(size), sha].add(name)
    return names


def safe_name(name):
    ascii_name = unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode()
    clean = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '-', ascii_name).strip(' .')
    if not clean or len(clean) > 250:
        raise ValueError(f'Unsupported FAT title {name!r}')
    return clean


@dataclass(frozen=True)
class Game:
    path: Path
    digest: str
    kind: str
    release: str
    source: str

    @property
    def title(self):
        if self.release and (region := REGION.search(self.release)):
            return self.release[:region.start()]
        return ''

    @property
    def destination(self):
        name = safe_name(self.release)+'.nes' if self.release else self.path.name
        letter = name[0].upper()
        folder = Path(self.kind)
        if self.kind == 'Official':
            folder /= letter if 'A' <= letter <= 'Z' else '0-9'
        return folder/name


def roms(root):
    if not root.is_dir():
        raise ValueError(f'No games directory at {root}. Set GAMES or put ROMs in games/.')
    for p in sorted(root.rglob('*')):
        parts = p.relative_to(root).parts
        if p.suffix.lower() != '.nes' or any(s.startswith('.') for s in parts):
            continue
        if re.fullmatch(r'EDFC|N8OLD|N8NEW|N8B[0-9]{4}', parts[0], re.I):
            continue
        if not p.is_file():
            raise ValueError(f'Missing or unreadable ROM: {p}')
        yield p


def identify(raw, names):
    # DAT .unh includes all data after the iNES header. Never trim padding,
    # skip a trainer, or accept a filename as evidence for an official match.
    if len(raw) <= 16 or raw[:4] != b'NES\x1a':
        return '', 'invalid header'
    if raw[6] & 4:
        return '', 'trainer'
    sha = hashlib.sha1(raw[16:]).hexdigest()
    hits = names.get((len(raw)-16, sha), set())
    if len(hits) == 1:
        return next(iter(hits)), 'No-Intro'
    return '', 'ambiguous' if hits else 'no match'


def scan(root):
    names = database()
    overrides = json.loads((DB/'overrides.json').read_text())
    games = []
    for path in roms(root):
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        release, source = identify(raw, names)
        kind = classify(release) if release else 'Unrecognised'
        if digest in overrides:
            kind, _note = overrides[digest]
            if kind not in KINDS or kind == 'Official':
                raise ValueError(f'Invalid class override for {path}')
            source = 'local override'
        games.append(Game(path, digest, kind, release, source))
    if not games:
        raise ValueError(f'No NES games found in {root}')
    return games


def profile(games):
    """Return fingerprint and per-game battery slots independent of current paths."""
    # Slot zero means no replay. Break ties between byte-identical copies
    # by their canonical name, then by path for copies with the same name.
    ordered = sorted(games, key=lambda g: (g.digest, g.destination.name, str(g.path)))
    slots = {g.path: i for i, g in enumerate(ordered, 1)}
    fingerprint = hashlib.sha256(b'N8L2'+b''.join(bytes.fromhex(g.digest) for g in ordered)).digest()[:4]
    return fingerprint, [slots[g.path] for g in games]
