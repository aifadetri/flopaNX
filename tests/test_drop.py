"""Install the pinned app only in the FlipCTL user home, with no overwrite."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from frontend import pyapps


class DropTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "Apps"
        self.local = self.root / "Local"
        self.app = self.local / "flopaDrop.fap.py"
        self.bundle = b"# /// flipctl\n# name = 'flopaDrop'\n# ///\n"
        settings = patch.multiple(pyapps, root=self.root, local=self.local,
                                  DROP_BUNDLE=self.bundle)
        settings.start()
        self.addCleanup(settings.stop)

    def test_seed_and_reuse(self):
        self.assertEqual(pyapps.install_drop(), self.app)
        self.assertEqual(self.app.read_bytes(), self.bundle)
        before = self.app.stat()
        self.assertEqual(pyapps.install_drop().stat(), before)
        self.assertEqual(list(self.local.iterdir()), [self.app])

    def test_existing_script(self):
        self.local.mkdir(parents=True)
        self.app.write_bytes(b"my own script")
        alt = pyapps.install_drop()
        self.assertNotEqual(alt, self.app)
        self.assertEqual(alt.read_bytes(), self.bundle)
        self.assertEqual(pyapps.install_drop(), alt)
        alt.write_bytes(b"custom")
        with self.assertRaises(ValueError):
            pyapps.install_drop()
        self.assertEqual(self.app.read_bytes(), b"my own script")
        self.assertEqual(alt.read_bytes(), b"custom")

    def test_ignore_link(self):
        self.local.mkdir(parents=True)
        other = self.root / "mine"
        other.write_bytes(self.bundle)
        self.app.symlink_to(other)
        self.assertNotEqual(pyapps.install_drop(), self.app)
        self.assertTrue(self.app.is_symlink())

    def test_no_external_folders(self):
        outside = self.root.parent / "outside"
        outside.mkdir()
        self.root.symlink_to(outside, target_is_directory=True)
        with self.assertRaises(ValueError):
            pyapps.install_drop()
        self.assertFalse(list(outside.iterdir()))
