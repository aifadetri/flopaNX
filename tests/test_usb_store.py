"""Regression cases for live USB links and the signed app bundles."""
import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from frontend import pyapps
from motion import usbview


class Setup(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)


class USBTests(Setup):
    def setUp(self):
        super().setUp()
        self.view, self.bus, self.net = (self.dir / d for d in ('view', 'bus', 'net'))
        for d in self.view, self.bus, self.net:
            d.mkdir()

    def refresh(self):
        usbview.refresh(self.view, self.bus, self.net)

    def test_hotplug_replace_and_unplug(self):
        self.refresh()
        for name in ('usb1', '1-1', '1-1:1.0', '1-1.2'):
            (self.bus / name).symlink_to('../../../devices/' + name)
        self.refresh()
        for item in self.bus.iterdir():
            self.assertEqual(os.readlink(item), os.readlink(self.view / item.name))
        (self.bus / '1-1.2').unlink()
        (self.bus / '1-1:1.0').unlink()
        (self.bus / '1-1:1.0').symlink_to('../../../devices/replacement')
        self.refresh()
        self.assertFalse(os.path.lexists(self.view/'1-1.2'))
        self.assertEqual(os.readlink(self.view/'1-1:1.0'), '../../../devices/replacement')

    def test_wifi_alias_defers_to_real_port(self):
        wlan = self.net / 'wlan0'
        (wlan / 'device').mkdir(parents=True)
        (wlan / 'phy80211').mkdir()
        self.refresh()
        link = self.view / '2-1.1'
        self.assertTrue(link.samefile(wlan/'device'))
        port = self.bus / link.name
        port.symlink_to('../../../devices/real')
        self.refresh()
        self.assertEqual(os.readlink(link), os.readlink(port))
        port.unlink()
        self.refresh()
        self.assertTrue(link.samefile(wlan/'device'))
        (wlan / 'device').rmdir()
        self.refresh()
        self.assertFalse(os.path.lexists(link))


class BundleTests(Setup):
    def setUp(self):
        super().setUp()
        self.app = self.dir/'Apps/Local/FlopaStore.fap.py'
        self.app.parent.mkdir(parents=True)
        self.usb = self.dir/'Apps/USB/usb-analyzer.fap.py'
        self.before = b'store-old'
        self.after = b'store-new'
        override = patch.multiple(pyapps, root=self.dir/'Apps', local=self.app.parent,
                                  STORE_BUNDLE=self.after, USB_BUNDLE=b'usb',
                                  STORE_010=hashlib.sha256(self.before).hexdigest())
        override.start()
        self.addCleanup(override.stop)

    def test_fresh_install_and_repeat(self):
        pyapps.install_store()
        pyapps.install_usb()
        self.assertEqual(self.app.read_bytes(), self.after)
        self.assertEqual(self.usb.read_bytes(), b'usb')
        old = self.app.stat()
        pyapps.install_store()
        self.assertEqual(self.app.stat(), old)

    def test_upgrade(self):
        self.app.write_bytes(self.before)
        other = self.dir/'Apps/Games/FlopaStore (1).fap.py'
        other.parent.mkdir()
        other.write_bytes(self.before)
        mine = self.app.with_name('my-FlopaStore.fap.py')
        mine.write_bytes(b'local edits')
        pyapps.install_store()
        self.assertEqual(self.app.read_bytes(), self.after)
        self.assertFalse(other.exists())
        self.assertEqual(mine.read_bytes(), b'local edits')

    def test_upgrade_020(self):
        self.app.write_bytes(b'old-020')
        with patch.object(pyapps,'STORE_020',hashlib.sha256(b'old-020').hexdigest()):
            pyapps.install_store()
        self.assertEqual(self.app.read_bytes(), self.after)

    def test_failed_upgrade_keeps_old_copy(self):
        self.app.write_bytes(self.before)
        with patch.object(os,'replace',side_effect=OSError('disk error')):
            with self.assertRaises(OSError):
                pyapps.install_store()
        self.assertEqual(self.app.read_bytes(), self.before)
        self.assertEqual(list(self.app.parent.iterdir()), [self.app])

    def test_preserve_newer_or_custom_files(self):
        self.app.write_bytes(b'self-update')
        self.usb.parent.mkdir()
        self.usb.write_bytes(b'catalog update')
        pyapps.install_store()
        pyapps.install_usb()
        self.assertEqual(self.app.read_bytes(), b'self-update')
        self.assertEqual(self.usb.read_bytes(), b'catalog update')

    def test_symlinks_are_not_targets(self):
        outer = self.dir/'FlopaStore.fap.py'
        outer.write_bytes(self.before)
        self.app.symlink_to(outer)
        self.usb.parent.symlink_to(self.dir, target_is_directory=True)
        pyapps.install_store()
        self.assertTrue(self.app.is_symlink())
        with self.assertRaises(ValueError):
            pyapps.install_usb()
        self.assertEqual(outer.read_bytes(), self.before)
        self.assertFalse((self.dir/self.usb.name).exists())
