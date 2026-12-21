"""Functional checks for Files without requiring a display or real user data."""
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from pixels import filemanager as fm


class FileTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.work = self.root/'work'
        self.work.mkdir()
        self.data = self.work/'sample.txt'
        self.data.write_text('Привет\n\n'+'a'*85)
        (self.work/'Apps').mkdir()
        (self.work/'.hidden').touch()
        for key,value in [('WRITE_ROOTS',(self.work,)),('PLACES',[('Work',self.work)])]:
            override = patch.object(fm,key,value)
            override.start()
            self.addCleanup(override.stop)
        self.wake = threading.Event()
        self.app = fm.Files(self.wake.set)

    def send(self,*keys):
        for k in keys:
            self.app.event(k)
            while self.app.busy:
                self.assertTrue(self.wake.wait(2))
                self.wake.clear()
                self.app.poll()

    def test_enter_read_and_restore_cursor(self):
        self.send('ok','down','ok')
        self.assertEqual(self.app.mode,'preview')
        self.assertEqual(self.app.content[1],['Привет',' ','a'*80,'a'*5])
        self.send('back')
        self.assertEqual(self.app.current.path,self.data)
        self.send('up','ok')
        self.assertIsNone(self.app.current)
        self.send('down','ok','back')
        self.assertEqual(self.app.current.name,'Apps')
        self.send('back')
        self.assertIsNone(self.app.path)
        self.assertEqual(self.app.event('back'),'exit')

    def test_pages_hidden_and_sort(self):
        for i in range(13):
            (self.work/f'{i}.bin').write_bytes(bytes(i))
        self.send('ok','right')
        self.assertEqual(self.app.pos,7)
        self.send('right','right')
        self.assertEqual(self.app.pos,14)
        self.app.choose('Show hidden files')
        self.send('left')
        self.assertIn('.hidden',[i.name for i in self.app.rows])
        _,entries,_=fm.listing(self.work,False,'Size')
        self.assertEqual([x.name for x in entries[:3]],['Apps','sample.txt','12.bin'])

    def test_clipboard_folder_and_keyboard(self):
        self.send('ok','down','run','down','ok','up','ok')
        self.assertEqual(self.app.clip,self.data)
        self.send('run','ok')
        copied=self.work/'Apps/sample.txt'
        self.assertEqual(copied.read_bytes(),self.data.read_bytes())
        self.send('run','down','down','ok','ok','run')
        self.assertTrue((self.work/'Apps/1').is_dir())
        self.assertEqual(self.app.current.name,'1')

    def test_existing_files_and_links_never_overwritten(self):
        d=self.work/'dest'
        d.write_bytes(b'old')
        with self.assertRaises(FileExistsError):
            fm.modify('Paste',self.work,'dest',self.data)
        link=self.work/'link'
        link.symlink_to(d)
        with self.assertRaises(FileExistsError):
            fm.modify('Paste',self.work,'link',self.data)
        self.assertEqual(d.read_bytes(),b'old')
        for bad in ['.','..','../test','a/b','bad\nname','']:
            with self.assertRaises(ValueError):
                fm.modify('New folder',self.work,bad)

    def test_read_only_and_special_paths(self):
        alias=self.work/'outside'
        alias.symlink_to(self.root)
        for folder in (self.root,alias):
            with self.assertRaises(ValueError):
                fm.modify('New folder',folder,'new')
        with self.assertRaises(ValueError):
            fm.preview(Path('/dev/null'))
        fifo=self.work/'pipe'
        fm.os.mkfifo(fifo)
        with self.assertRaises(ValueError):
            fm.preview(fifo)

    def test_bounded_text_hex_and_empty(self):
        self.data.write_bytes(b'')
        self.assertEqual(fm.preview(self.data)[0],'Empty file')
        self.data.write_bytes(bytes(range(256))*70)
        self.assertEqual(len(fm.preview(self.data)[1]),512)
        self.data.write_bytes(b'x'*(fm.TEXT_LIMIT+100))
        self.assertEqual(sum(map(len,fm.preview(self.data)[1])),fm.TEXT_LIMIT)
        with patch.object(fm,'COPY_LIMIT',10):
            with self.assertRaises(ValueError):
                fm.modify('Paste',self.work,'too-big',self.data)
            self.assertFalse((self.work/'too-big').exists())

    def test_cancel_discards_stale_folder(self):
        self.app.event('ok')
        self.app.event('back')
        self.assertTrue(self.wake.wait(2))
        self.assertFalse(self.app.poll())
        self.assertIsNone(self.app.path)
        self.assertEqual(self.app.current.name,'Work')
