"""Synthetic backup GPTs and the one-shot recovery wizard. No host device access."""
import io
import os
from pathlib import Path
import struct
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import uuid
import zlib

from owner import device, expand
if __package__:
    from .test_firstboot import wizard
else:
    from test_firstboot import wizard

LAST = 2**28-1
TARGET = LAST+1-expand.START
BASIC = uuid.UUID('ebd0a0a2-b9e5-4433-87c0-68b6b72699c7').bytes_le
DATA = [(BASIC,2048,LAST-33)]
STOCK = bytes(440)+bytes.fromhex(
    'fab00116000000feffff0cfeffff002000000000200000feffff83feffff0020200000e08b01'
)+bytes(32)+b'\x55\xaa'


def tail(parts=DATA, address=LAST, entries=128):
    table = bytearray(16384)
    for i,(kind,first,last) in enumerate(parts):
        struct.pack_into('<16s16sQQ',table,128*i,kind,bytes([i+1])*16,first,last)
    h = bytearray(512)
    h[:8] = b'EFI PART'
    struct.pack_into('<II',h,8,65536,92)
    struct.pack_into('<4Q',h,24,address,1,34,LAST-33)
    h[56:72] = b'A'*16
    struct.pack_into('<QIII',h,72,LAST-32,entries,128,zlib.crc32(table))
    struct.pack_into('<I',h,16,zlib.crc32(h[:92]))
    return bytes(table+h)


class TailTests(unittest.TestCase):
    def test_conventional_old_cards(self):
        for parts in ([], DATA, [(expand.MS_RESERVED,2048,34815),(BASIC,34816,LAST-33)]):
            expand.validate_tail(tail(parts),LAST)

    def test_cannot_repair_shared_or_unknown_partitions(self):
        for parts in ([(BASIC,31000000,LAST-33)],[(BASIC,2048,30000000),(BASIC,30000001,LAST-33)],
                      [(BASIC,2048,5000),(BASIC,6000,8000)],[(b'Z'*16,2048,3000000)],
                      [(BASIC,1,2000)],[(BASIC,2048,LAST)],[(BASIC,2048,1000)],
                      [(expand.MS_RESERVED,2048,20000),(BASIC,8192,LAST-33)]):
            with self.subTest(parts=parts), self.assertRaises(ValueError):
                expand.validate_tail(tail(parts),LAST)

    def test_inconsistent_metadata_even_with_valid_crc(self):
        for bad in [tail(address=LAST-1),tail(entries=256),tail()[:-1]]:
            with self.assertRaises(ValueError):
                expand.validate_tail(bad,LAST)

    def test_crc_and_reserved_bytes(self):
        for pos in (0,16000,-500,-496,-481,-1):
            bad = bytearray(tail())
            bad[pos] ^= 1
            with self.assertRaises(ValueError):
                expand.validate_tail(bad,LAST)

    def test_requires_matching_intact_image_and_consent(self):
        raw = tail()
        def pread(fd,n,offset):
            if offset == LAST*512:
                return raw[-512:-504]
            if offset == (LAST-32)*512:
                return raw
            return bytes(n)
        with patch.object(os,'pread',side_effect=pread):
            self.assertEqual(expand.inspect_gpt(1,STOCK,expand.FACTORY,TARGET,True),raw)
            for mbr,size,allow in [(STOCK,TARGET,True),(STOCK,expand.FACTORY,False),
                                   (b'x'+STOCK[1:],expand.FACTORY,True)]:
                with self.assertRaises(ValueError):
                    expand.inspect_gpt(1,mbr,size,TARGET,allow)
        for data in (b'EFI PART',b'',bytes(7)):
            with patch.object(os,'pread',return_value=data), self.assertRaises(ValueError):
                expand.inspect_gpt(1,STOCK,expand.FACTORY,TARGET,True)
        with patch.object(os,'pread',side_effect=[bytes(8),b'EFI PART',b'x'*16896]), self.assertRaises(ValueError):
            expand.inspect_gpt(1,STOCK,expand.FACTORY,TARGET,True)

    def test_clean_card_does_not_need_repair(self):
        with patch.object(os,'pread',return_value=bytes(8)):
            self.assertIsNone(expand.inspect_gpt(1,STOCK,expand.FACTORY,TARGET,False))
            with self.assertRaises(ValueError):
                expand.inspect_gpt(1,STOCK,expand.FACTORY,TARGET,True)

    def test_write_only_changes_eight_bytes_and_rechecks_tail(self):
        with tempfile.TemporaryFile() as f:
            raw = tail()
            f.write(b'x'*512+raw)
            f.flush()
            target = 34-expand.START
            with self.assertRaises(ValueError):
                expand.clear_backup_magic(f.fileno(), target, tail([]))
            expand.clear_backup_magic(f.fileno(),target,raw)
            f.seek(0)
            self.assertEqual(f.read(), b'x'*512+raw[:-512]+bytes(8)+raw[-504:])

    def test_backup_cannot_be_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'backup'
            expand.save_metadata(path,tail())
            self.assertEqual(path.stat().st_mode & 0o777,0o600)
            expand.save_metadata(path,tail())
            with self.assertRaisesRegex(ValueError,'Backup mismatch'):
                expand.save_metadata(path,tail([]))
            self.assertEqual(path.read_bytes(),tail())


class RecoveryWizard(unittest.TestCase):
    def test_boot_service_requires_explicit_opt_in(self):
        for repair in (False,True):
            with tarfile.open(fileobj=io.BytesIO(device.archive('',True,repair))) as tar:
                service = tar.extractfile(str(expand.UNIT)[1:]).read()
                self.assertEqual(b' --repair-backup-gpt\n' in service,repair)
        with self.assertRaises(ValueError):
            device.archive('sample-secret-1234',False,True)

    def test_repeated_apply_and_cancel_do_not_stage(self):
        with patch.object(device,'previous',return_value=['pending','prev','0','1']), \
                patch.object(device,'boot_id',return_value='new'), patch.object(device,'enrolled',return_value=True), \
                patch.object(device,'last_report',return_value='SD1  GPT signature detected.'), \
                patch.object(expand,'inspect_card',return_value=(Path('disk'),expand.FACTORY,TARGET)), \
                patch('threading.Thread') as thread:
            ui = wizard()
            self.assertTrue(ui.open(True))
            ui.action('ok')
            ui.action('run')
            ui.action('run')
            self.assertEqual(ui.screen,'repair')
            ui.action('back')
            self.assertEqual(ui.screen,'choose')
            thread.assert_not_called()
            for key in ('ok','apply','approve'):
                ui.action(key)
            self.assertEqual(thread.call_args.kwargs['args'],('',True))
            thread.return_value.start.assert_called_once()
