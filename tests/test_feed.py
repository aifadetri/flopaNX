"""Feed orchestration tests. Signature verification stays in the installed nx."""
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch, Mock

with patch.dict(sys.modules, {'nx':types.ModuleType('nx')}):
    from updater import feed


class FeedTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.cache=Path(folder.name)
        self.nx=types.SimpleNamespace(
            DEFAULT='0.7', CACHE=self.cache, version=str,
            index=lambda:{'0.10':{}}, fetch=Mock(), catalog=Mock(),
            atomic=lambda p,b:p.write_bytes(b))
        for ctx in (patch.object(feed,'nx',self.nx),patch.object(feed.time,'sleep'),
                    patch.dict(os.environ,{'NX_VERSION':'0.10'})):
            ctx.start()
            self.addCleanup(ctx.stop)

    def test_retry_uses_new_url_and_records_success(self):
        self.nx.fetch.side_effect=[TimeoutError(),b'old',b'fresh']
        self.nx.catalog.side_effect=[{'0.9.2':{}},{'0.10.1':{}}]
        attempts=[]
        feed.refresh(attempts.append)
        self.assertEqual(attempts,[1,2,3])
        self.assertEqual(len({c.args[0] for c in self.nx.fetch.call_args_list}),3)
        self.assertEqual((self.cache/'catalog.nx').read_bytes(),b'fresh')
        self.assertGreater(feed.last_ok(),0)

    def test_bad_catalog_keeps_last_verified_copy(self):
        (self.cache/'catalog.nx').write_bytes(b'previous')
        self.nx.catalog.side_effect=ValueError('bad catalog')
        with self.assertRaises(ValueError):feed.refresh()
        self.assertEqual(self.nx.fetch.call_count,3)
        self.assertEqual((self.cache/'catalog.nx').read_bytes(),b'previous')
        self.assertEqual(feed.last_ok(),0)

    def test_home_notice_compares_numerically(self):
        entries={'0.9.2':{},'0.10':{},'0.10.1':{}}
        self.assertEqual(feed.newer(entries,'0.10'),'0.10.1')
        self.assertIsNone(feed.newer(entries,'0.10.1'))
