"""Card-free regression tests. No real mount, partition write or credential change."""
import importlib.util
import io
from pathlib import Path
import struct
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from owner import device, expand, setup


def wizard():
    spec = importlib.util.spec_from_file_location('setup_view', Path(__file__).parents[1]/'pixels/setup_view.py')
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, nxdevice=device, nxexpand=expand):
        spec.loader.exec_module(module)
    return module.Setup()


class Layout(unittest.TestCase):
    def setUp(self):
        self.mbr = bytearray(512)
        self.mbr[440:444] = bytes.fromhex('fab00116')
        self.mbr[510:] = b'\x55\xaa'
        self.mbr[450], self.mbr[466] = 12, 131
        struct.pack_into('<II', self.mbr, 454, 8192, 2097152)
        struct.pack_into('<II', self.mbr, 470, expand.START, expand.FACTORY)

    def test_only_original_layout(self):
        expand.check_mbr(self.mbr, expand.FACTORY)
        for offset in (440, 450, 454, 458, 466, 470, 474, 478, 498, 510):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                bad = self.mbr.copy()
                bad[offset] ^= 1
                expand.check_mbr(bad, expand.FACTORY)

    def test_resume_between_partition_and_fs_without_second_table_write(self):
        for gb in (16, 32, 64, 128, 256, 512):
            target = gb*10**9//512-expand.START
            n = expand.FACTORY
            self.assertEqual(expand.geometry(n, target, n//8), (True, True))
            self.assertEqual(expand.geometry(target, target, n//8), (False, True))
            self.assertEqual(expand.geometry(target, target, target//8), (False, False))

    def test_never_shrink_or_resize_custom_partition(self):
        n = expand.FACTORY
        for args in ((n,n-1,n//8), (n+1,n+10,n//8), (n,n+10,n//8+1), (n,2**32,n//8)):
            with self.assertRaises(ValueError):
                expand.geometry(*args)

    def test_refuse_internal_flash_extra_partition_readonly(self):
        with tempfile.TemporaryDirectory() as name:
            disk = Path(name)/'mmcblk1'
            root = disk/'mmcblk1p2'
            for rel, value in {'device/type':'SD','queue/logical_block_size':512,'ro':0,'size':31000000,
                               'mmcblk1p1/partition':1,'mmcblk1p1/start':8192,'mmcblk1p1/size':2097152,
                               'mmcblk1p1/ro':0,'mmcblk1p2/partition':2,'mmcblk1p2/start':expand.START,
                               'mmcblk1p2/size':expand.FACTORY,'mmcblk1p2/ro':0}.items():
                (disk/rel).parent.mkdir(exist_ok=True, parents=True)
                (disk/rel).write_text(str(value))
            with patch.object(Path, 'resolve', return_value=root):
                self.assertEqual(expand.inspect_card()[0], disk)
                for rel, value in [('device/type','MMC'), ('ro','1'), ('mmcblk1p1/ro','1'), ('mmcblk1p2/start','1')]:
                    old = (disk/rel).read_text()
                    (disk/rel).write_text(value)
                    with self.assertRaises(ValueError):
                        expand.inspect_card()
                    (disk/rel).write_text(old)
                (disk/'mmcblk1p3').mkdir()
                (disk/'mmcblk1p3/partition').write_text('3')
                with self.assertRaises(ValueError):
                    expand.inspect_card()


class Provision(unittest.TestCase):
    def test_password_never_in_archive_or_arguments(self):
        for who, grow in [(True,False), (True,True), (False,True)]:
            secret = 'test-pass-12345'
            with patch('subprocess.check_output', return_value=b'$6$sample$'+b'Z'*86) as openssl:
                raw = device.archive(secret if who else '', grow)
            with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
                self.assertEqual(setup.REQUEST in tar.getnames(), who)
                self.assertEqual(str(expand.HELPER)[1:] in tar.getnames(), grow)
                for item in tar:
                    if item.isfile():
                        self.assertNotIn(secret.encode(), tar.extractfile(item).read())
                if who:
                    self.assertNotIn(secret, str(openssl.call_args.args))
                    self.assertEqual(tar.getmember(setup.REQUEST).mode, 0o600)
                    self.assertEqual(tar.extractfile(setup.PROGRAM).read(), setup.APPLY)
                else:
                    openssl.assert_not_called()

    def test_invalid_inputs(self):
        for value in ('short','x'*65,' '+('p'*15), 'z'*12+'\n'):
            with self.assertRaises(ValueError):
                device.archive(value, True)
        with self.assertRaises(ValueError):
            device.archive('', False)

    def test_existing_owner_and_card_change(self):
        with patch.object(expand, 'inspect_card', return_value=(Path('card'), 2, 3)), \
                patch.object(device, 'enrolled', return_value=True), patch.object(device,'udisks') as mount:
            for expected in [None, (Path('card'), 2, 3)]:
                with self.assertRaises(ValueError):
                    device.stage('sample-password', False, expected)
            mount.assert_not_called()

    def test_dismiss_and_retry(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(device, 'MARK',Path(folder)/'mark'), \
                patch.object(expand,'inspect_card',return_value=(Path('card'),expand.FACTORY,32000000)), \
                patch.object(device,'enrolled',return_value=False):
            ui = wizard()
            self.assertTrue(ui.open(True))
            ui.action('ok')
            for ch in 'valid-long-password':
                ui.action('char'+ch)
            ui.action('ok')
            self.assertEqual(ui.screen, 'repeat')
            ui.value = 'different-long-password'
            ui.action('ok')
            self.assertEqual(ui.screen, 'repeat')
            ui.action('back')
            self.assertFalse(ui.value or ui.secret)
            self.assertEqual(ui.action('back'),'exit')
            self.assertFalse(ui.open(True))
            self.assertTrue(ui.open())
            ui.action('owner')
            ui.action('next')
            self.assertEqual(ui.screen,'confirm')
            ui.action('ok')
            self.assertEqual(ui.screen,'confirm')

    def test_skip_enrolled_user(self):
        with patch.object(device, 'previous',return_value=[]), patch.object(device,'enrolled',return_value=True), \
                patch.object(expand,'inspect_card',return_value=(Path('card'),expand.FACTORY,32000000)):
            ui = wizard()
            self.assertTrue(ui.open(True))
            ui.action('owner')
            self.assertEqual(ui.options,[False,True])

    def test_refuse_pending_or_shared_boot_volume(self):
        card = (Path('disk'), expand.FACTORY, 32000000)
        with tempfile.TemporaryDirectory() as folder, patch.object(device,'volume',return_value=Path(folder).resolve()), \
                patch.object(expand,'inspect_card',return_value=card), patch.object(expand,'capacity_ok'), \
                patch.object(device,'publish') as publish:
            boot = Path(folder).resolve()
            path = boot/'switchroot/ubuntu-noble'
            path.mkdir(parents=True)
            (path/'initramfs').write_bytes(b'test')
            with self.assertRaisesRegex(ValueError, 'original'):
                device.stage('', True, card)
            with patch.object(setup, 'INIT', device.hashlib.sha256(b'test').hexdigest()):
                for blocker in (boot/'emuMMC',path/'update.tar.gz',path/'modules.tar.gz',path/'.reinit'):
                    blocker.write_bytes(b'preserve me')
                    with self.assertRaises(ValueError):
                        device.stage('', True, card)
                    self.assertEqual(blocker.read_bytes(),b'preserve me')
                    blocker.unlink()
            publish.assert_not_called()

    def test_low_battery(self):
        with tempfile.TemporaryDirectory() as folder:
            supply = Path(folder)/'battery'
            supply.mkdir()
            (supply/'type').write_text('Battery')
            (supply/'capacity').write_text('21')
            with patch.object(Path,'glob',return_value=[supply]):
                with self.assertRaisesRegex(ValueError, '40%'):
                    expand.capacity_ok()
