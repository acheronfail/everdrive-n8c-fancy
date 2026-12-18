"""Exercise recognition and real file moves with disposable files only."""
from dataclasses import replace
import hashlib
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import organise
import identify
import art
import library
import browse
import struct


class Identification(unittest.TestCase):
    def test_exact_match(self):
        payload = b'abcd'*4096
        rom = b'NES\x1a\x01' + bytes(11) + payload
        sha = hashlib.sha1(payload).hexdigest()
        hits = {'Example (USA)'}
        names = {(len(payload), sha): hits}
        self.assertEqual(identify.identify(rom, names), ('Example (USA)', 'No-Intro'))
        self.assertEqual(identify.identify(rom[:6]+b'\x10'+rom[7:], names)[0], 'Example (USA)')
        self.assertEqual(identify.identify(rom[:6]+b'\x04'+rom[7:], names)[1], 'trainer')
        for bad in (rom[:-1], rom+b'x', bytes(16)+payload, rom[:-1]+b'X'):
            self.assertFalse(identify.identify(bad, names)[0])
        hits.add('Different (USA)')
        self.assertEqual(identify.identify(rom, names)[1], 'ambiguous')

    def test_flags(self):
        for tag, kind in [('', 'Official'), ('(Proto 2) (Unl)', 'Prototypes'),
                          ('(Pirate)', 'Unlicensed'), ('(Aftermarket) (Unl)', 'Homebrew'),
                          ('(Unl)', 'Unlicensed'), ('(Hack)', 'Hacks'), ('[b]', 'Unrecognised')]:
            self.assertEqual(identify.classify('Example (USA) '+tag), kind)

    def test_canonical_artwork_path(self):
        game = identify.Game(Path('loose/file.nes'), 'ab'*32, 'Official',
                             'Example (Japan) (En)', 'No-Intro')
        self.assertEqual(game.destination, Path('Official/E/Example (Japan) (En).nes'))
        self.assertEqual(replace(game, path=Path('renamed.nes')).destination, game.destination)
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/game.destination
            path.parent.mkdir(parents=True)
            path.touch()
            boxes = [{'path': f'Named_Boxarts/Example ({region}).png', 'mode': '100644'}
                     for region in ['USA', 'Japan']]
            self.assertEqual(list(art.matches(Path(tmp), {'tree': boxes})), [(path, boxes[1])])

    def test_duplicate_slots(self):
        a = identify.Game(Path('a.nes'), 'ab'*32, 'Unrecognised', '', '')
        b = replace(a, path=Path('b.nes'))
        fingerprint, slots = identify.profile([a, b])
        self.assertEqual(slots, [1, 2])
        self.assertEqual(identify.profile([b, replace(a, path=Path('z/a.nes'))]),
                         (fingerprint, [2, 1]))
        self.assertNotEqual(identify.profile([a])[0], fingerprint)

    def test_stable_slots(self):
        a, b = (identify.Game(Path(n), hashlib.sha256(n.encode()).hexdigest(),
                               'Official', '', '') for n in ('a', 'b'))
        before, slots = identify.profile([a, b])
        after, moved = identify.profile([replace(b, path=Path('foo/new')), a])
        self.assertEqual((before, slots), (after, moved[::-1]))


class Navigation(unittest.TestCase):
    def test_initials(self):
        for title, expected in [('SUPER MARIO BROS. 3', 'SMB3'), ('MEGA MAN 2', 'MM2'),
                                ('LEGEND OF ZELDA, THE', 'LOZ'),
                                ('DOUBLE DRAGON II - THE REVENGE', 'DD2'),
                                ('TEENAGE MUTANT NINJA TURTLES', 'TMNT')]:
            raw = library.search_key(title)
            self.assertEqual(len(raw), 31)
            initials = ''.join(chr(c - 128) if c >= 138 else str(c - 128)
                               for c in raw if c >= 128)
            self.assertEqual(initials, expected)

    def test_short_titles(self):
        label = library.list_label('A VERY LONG ADVENTURE GAME III')
        self.assertEqual(len(label), 24)
        self.assertTrue(label.endswith('III'))

    def test_browse_metadata(self):
        game = identify.Game(Path('contra.nes'), '00'*32, 'Official', 'Contra (USA)', 'No-Intro')
        other = replace(game, release='', kind='Hacks')
        table, tags = browse.pack([game, other], [1, 1983])
        a, b = struct.unpack('<HH', table)
        self.assertEqual((a & 2047, b & 2047), (1, 1983))
        self.assertTrue(a & 0x8000)
        self.assertEqual(b >> 11, 9)
        menus = browse.menus([game, other], tags, [library.search_key(t) for t in ('CONTRA', '123')])
        self.assertEqual(len(menus), 438)
        self.assertEqual(struct.unpack_from('<4H', menus, 384), (1, 0, 0, 1))

    def test_display_metadata(self):
        releases = {name for names in identify.database().values() for name in names}
        for name, fields in browse.DISPLAY.items():
            self.assertIn(name, releases)
            self.assertLessEqual(fields.keys(), {'genre', 'players', 'label'})
            if 'genre' in fields:
                self.assertIn(fields['genre'], browse.GROUP)
            if 'players' in fields:
                self.assertGreater(fields['players'], 0)
            if 'label' in fields:
                self.assertRegex(fields['label'], r'^[ -_]{1,24}$')
        game = identify.Game(Path('kick.nes'), '00'*32, 'Official',
                             'Kick Off (Europe) (En,Fr,De,It,Nl)', 'No-Intro')
        table, tags = browse.pack([game], [72])
        self.assertEqual(int.from_bytes(table, 'little'), 72 | (browse.GROUP['Sports'] | 16) << 11)
        self.assertEqual(tags['multi'], 1)

    def test_small_library_header(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)/'roms'
            root.mkdir()
            (root/'Sample.nes').write_bytes(b'example')
            library.build(root, Path(tmp)/'out')
            data = (Path(tmp)/'out/LIBRARY.BIN').read_bytes()
            self.assertEqual(data[:4], b'N8L3')
            self.assertEqual(struct.unpack_from('<9H', data, 12), (1, 0, 0, 0, 0, 0, 0, 0, 1))


class Organise(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.old = self.root/'A'/'Old.nes'
        self.old.parent.mkdir()
        (self.root/'backup').write_bytes(b'original')
        self.old.symlink_to('../backup')
        self.old.with_suffix('.png').write_bytes(b'art')
        self.game = replace(identify.scan(self.root)[0], release='Example (USA)', kind='Official')
        self.dest = self.root/'Official/E/Example (USA).nes'
        self.save = self.root/'EDFC/SAVE/Old.srm'
        self.save.parent.mkdir(parents=True)
        self.save.write_bytes(b'save')

    def test_move(self):
        games = [self.game]
        organise.apply(self.root, games, *organise.plan(self.root, games))
        self.assertEqual(self.dest.resolve(), self.root/'backup')
        self.assertEqual(self.dest.with_suffix('.png').read_bytes(), b'art')
        self.assertEqual(self.save.read_bytes(), b'save')
        self.assertEqual((self.save.parent/'Example (USA).srm').read_bytes(), b'save')
        self.assertEqual(organise.plan(self.root, [replace(self.game, path=self.dest)]), ([], []))

    def test_rollback(self):
        with self.assertRaises(OSError):
            organise.apply(self.root, [replace(self.game, digest='bad')],
                           *organise.plan(self.root, [self.game]))
        self.assertEqual(os.readlink(self.old), '../backup')
        self.assertTrue(self.old.with_suffix('.png').exists())
        self.assertFalse(self.dest.exists())
        self.assertEqual(list(self.save.parent.iterdir()), [self.save])

    def test_collision(self):
        self.dest.parent.mkdir(parents=True)
        self.dest.with_suffix('.PNG').write_bytes(b'other')
        with self.assertRaises(FileExistsError):
            organise.plan(self.root, [self.game])
        self.assertTrue(self.old.exists())


if __name__ == '__main__':
    unittest.main()
