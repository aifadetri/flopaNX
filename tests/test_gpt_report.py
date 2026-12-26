"""Use synthetic sectors and a stub reader. Never touch a real block device."""
import os
from pathlib import Path
import stat
import struct
import unittest
from unittest.mock import patch, Mock
import uuid
import zlib

from owner import device, expand, gpt_report as report
if __package__:
    from .test_gpt import STOCK, LAST, BASIC, TARGET, tail, wizard
else:
    from test_gpt import STOCK, LAST, BASIC, TARGET, tail, wizard

FRONT = STOCK+bytes(33*512)
EFI = uuid.UUID('c12a7328-f81f-11d2-ba4b-00a0c93ec93b').bytes_le
MAC = tail([(EFI,40,409639),(BASIC,409640,LAST-33)])


def describe(data=MAC,front=FRONT):
    return report.describe(front,data,LAST+1,expand.FACTORY)


class Report(unittest.TestCase):
    def test_efi_and_data(self):
        r = describe()
        self.assertEqual((r['primary'],r['backup'],r['mbr']),('absent','CRC OK','stock'))
        self.assertEqual(r['rows'][0][:5],(1,'EFI System',40,409639,'200.0 MiB'))
        self.assertEqual(r['rows'][1][1],'MS basic data')
        self.assertEqual(r['message'],'#1  Unsupported type C12A7328')
        with self.assertRaises(ValueError):
            expand.validate_tail(MAC,LAST)

    def test_bad_checksums_do_not_show_entries(self):
        for pos,status in ((50,'bad table CRC'),(-496,'bad CRC')):
            data = bytearray(MAC)
            data[pos] ^= 1
            r = describe(data)
            self.assertEqual(r['backup'],status)
            self.assertEqual(r['rows'],[])
        self.assertEqual(describe(tail(address=LAST-1))['backup'],'bad LBA')
        self.assertEqual(describe(tail(entries=256))['backup'],'format')
        with self.assertRaises(ValueError):
            describe(MAC[:-1])

    def test_primary_and_privacy(self):
        header = bytearray(MAC[-512:])
        table = bytearray(MAC[:-512])
        table[56:76] = 'MY SD CARD'.encode('utf-16le')
        struct.pack_into('<QQ',header,24,1,LAST)
        struct.pack_into('<Q',header,72,2)
        struct.pack_into('<I',header,88,zlib.crc32(table))
        struct.pack_into('<I',header,16,0)
        struct.pack_into('<I',header,16,zlib.crc32(header[:92]))
        r = describe(bytes(len(MAC)),STOCK+header+table)
        self.assertEqual((r['source'],r['primary']),('Primary','CRC OK'))
        self.assertIn('blocked',r['message'])
        self.assertEqual(len(r['rows']),2)
        for s in ('MY SD CARD','41414141','01010101','02020202','AAAA'):
            self.assertNotIn(s,str(r))

    def test_reasons_and_blank_card(self):
        for entries,reason in (
                ([(BASIC,2048,5000),(BASIC,6000,8000)],'Multiple data'),
                ([(BASIC,2048,5000),(BASIC,5000,8000)],'Overlapping'),
                ([(BASIC,31000000,LAST-33)],'outside'),
                ([(BASIC,expand.START,LAST-33)],'past'),
                ([(BASIC,2048,LAST)],'Invalid'),
                ([(expand.MS_RESERVED,2048,expand.START)],'reserved')):
            self.assertIn(reason,describe(tail(entries))['message'])
        self.assertIn('passed',describe(tail())['message'])
        self.assertIn('No GPT',describe(bytes(len(MAC)))['message'])

    def test_fixed_reads_and_secret_cleanup(self):
        card = Path('/sys/mock/mmcblk1'),expand.FACTORY,TARGET
        node = Mock(st_mode=stat.S_IFBLK,st_rdev=os.makedev(1,2))
        with patch.object(expand,'inspect_card',return_value=card), \
             patch.object(expand,'read',return_value='1:2'), \
             patch.object(os,'lstat',return_value=node), \
             patch.object(report.subprocess,'run',side_effect=[
                 Mock(returncode=0,stdout=data) for data in (FRONT,MAC)]) as run:
            self.assertEqual(report.scan('test-password'),describe())
        self.assertEqual(run.call_count,2)
        for call,(start,n) in zip(run.call_args_list,((0,34),(LAST-32,33))):
            args = call.args[0]
            self.assertIn('if=/dev/mmcblk1',args)
            self.assertIn('skip='+str(start),args)
            self.assertIn('count='+str(n),args)
            self.assertFalse(any(arg.startswith('of=') for arg in args))
            self.assertNotIn('test-password',str(call))
            self.assertFalse(any(call.kwargs['input']))

    def test_auth_failure_does_not_echo_stderr(self):
        result = Mock(returncode=1,stderr=b'sudo: secret',stdout=b'')
        with patch.object(report.subprocess,'run',return_value=result):
            with self.assertRaisesRegex(ValueError,'^Check your sudo password and access.$'):
                report._sectors('/dev/mmcblk0',0,34,b'test')

    def test_wizard_never_queues_setup(self):
        w = wizard()
        w.admin = True
        w.options = [False,True]
        w.screen,w.message = 'error','SD1'
        with patch.object(device,'stage') as stage, patch.object(device,'mark') as mark:
            w.action('run')
            w.action('charx')
            w.action('cancel')
            self.assertEqual((w.screen,w.message,w.value),('error','SD1',''))
            w.action('gpt-report')
            w.action('charx')
            def immediate(target,args):
                return Mock(start=lambda:target(*args))
            with patch('threading.Thread',side_effect=immediate), \
                 patch.object(report,'scan',return_value=describe()) as scan:
                w.action('join')
                scan.assert_called_once_with('x')
            self.assertEqual((w.screen,w.value),('gpt-reading',''))
            self.assertTrue(w.poll())
            self.assertEqual(w.screen,'gpt-show')
            for key in ('ok','run','apply','approve','reboot','left','right'):
                w.action(key)
                self.assertEqual(w.screen,'gpt-show')
            w.action('back')
            self.assertEqual((w.screen,w.message),('error','SD1'))
            stage.assert_not_called()
            mark.assert_not_called()

    def test_missing_sudo_and_pagination(self):
        w = wizard()
        w.admin = False
        w.action('run')
        w.action('ok')
        self.assertEqual(w.screen,'gpt-unavailable')
        w.action('back')
        w.admin = True
        w.action('run')
        # A report with the first flagged row on the second page.
        r = describe()
        r['rows'] = [r['rows'][1]]*5 + [r['rows'][0]]
        w.screen = 'gpt-reading'
        w.read_result = (r,'')
        w.poll()
        self.assertEqual(w.gpt_page,1)
        w.action('right')
        self.assertEqual(w.gpt_page,0)
        w.action('left')
        self.assertEqual(w.gpt_page,1)
        w.action('back')
        self.assertEqual(w.screen,'choose')
