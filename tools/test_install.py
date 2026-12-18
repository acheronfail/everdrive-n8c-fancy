"""Exercise upgrades and rollback without touching any removable device."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import install


class InstallTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.card = Path(tmp.name)
        self.device = self.card.stat().st_dev
        self.files = {'OS.BIN': b'new', 'MAPS/255.RBF': b'mapper', 'LIBRARY.BIN': b'N8L3'}
        (self.card/'GAME.NES').write_bytes(b'game')
        install.populate(self.card/'EDFC', {'OS.BIN': b'old', 'SAVE/GAME.sav': b'save',
                                          'STATES/GAME.sst': b'state'})

    def test_upgrade(self):
        for i in range(2):
            install.deploy(self.card, self.files, self.device)
        self.assertEqual((self.card/'N8B0001/OS.BIN').read_bytes(), b'old')
        self.assertEqual((self.card/'N8B0002/OS.BIN').read_bytes(), b'new')
        self.assertEqual((self.card/'GAME.NES').read_bytes(), b'game')
        self.assertEqual((self.card/'EDFC/SAVE/GAME.sav').read_bytes(), b'save')
        self.assertEqual((self.card/'EDFC/STATES/GAME.sst').read_bytes(), b'state')

    def test_rollback(self):
        with patch.object(install, 'verify', side_effect=[None, OSError('bad read')]):
            with self.assertRaises(OSError):
                install.deploy(self.card, self.files, self.device)
        self.assertEqual((self.card/'EDFC/OS.BIN').read_bytes(), b'old')
        with self.assertRaises(FileExistsError):
            install.deploy(self.card, self.files, self.device)

    def test_require_mount(self):
        with self.assertRaises(ValueError):
            install.check_mount(self.card)


if __name__ == '__main__':
    unittest.main()
