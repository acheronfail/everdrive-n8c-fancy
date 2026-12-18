"""Build the two eight-row menus in the catalogue header, with live library counts."""
from collections import Counter
import json
from pathlib import Path
import struct

CATALOGUE = Path(__file__).resolve().parents[1]/'catalogue'
DISPLAY = json.loads((CATALOGUE/'display.json').read_text())

GENRES = {
    'Action': ('Action', "Beat'em Up", 'Fighting'),
    'Platform': ('Platform',),
    'Adventure / RPG': ('Adventure', 'Role-playing (RPG)'),
    'Shooter': ('Shooter', "Shoot'em Up", 'Lightgun Shooter'),
    'Puzzle / Board': ('Puzzle', 'Board', 'Card', 'Quiz', 'Thinking'),
    'Racing': ('Racing',),
    'Sports': ('Sports', 'Sports with Animals', 'Hunting and Fishing'),
    'Strategy / Sim': ('Strategy', 'Simulation'),
}
GROUP = {key: i for i, names in enumerate(GENRES.values(), 1) for key in names}
LETTERS = '#ABCDEFGHIJKLMNOPQRSTUVWXYZ'


def pack(entries, slots):
    data = json.loads((CATALOGUE/'browse.json').read_text())
    tags = Counter()
    packed = bytearray()
    for game, slot in zip(entries, slots, strict=True):
        genre, users = data.get(game.release, (None, 0))
        settings = DISPLAY.get(game.release, {})
        group = GROUP.get(settings.get('genre', genre), 0)
        users = settings.get('players', users)
        mod = game.kind in ('Hacks', 'Homebrew')
        # Bits 0..10 hold the stable slot. The other five encode Browse filters.
        flags = 9 if mod else group
        tags[flags] += 1
        tags['multi'] += users > 1
        if users > 1:
            flags |= 16
        packed.extend(struct.pack('<H', slot | flags << 11))
    return packed, tags


def menus(entries, tags, keys):
    official = sum(game.kind == 'Official' for game in entries)
    def row(text, count=None):
        suffix = '' if count is None else str(count)
        return f'{text.upper():<20}{suffix:>4}'.encode('ascii')
    rows = [row('Surprise me'), row('All games', len(entries)), row('Official', official),
            row('By letter'), row('By genre'), row('Multiplayer', tags['multi']),
            row('Hacks & homebrew', tags[9]), row('File browser')]
    rows += [row(name, tags[i]) for i, name in enumerate(GENRES, 1)]
    letters = Counter(chr(key[0] & 127) for key in keys)
    counts = [sum(n for ch, n in letters.items() if not 'A' <= ch <= 'Z')]
    counts += [letters[ch] for ch in LETTERS[1:]]
    return b''.join(rows) + struct.pack('<27H', *counts)
