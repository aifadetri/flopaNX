"""Pure checks for preferences, power readings and offline package retention."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sys

import types

# These tests run without the guest's D-Bus service or process sampler.
with patch.dict(sys.modules, {k: types.ModuleType(k) for k in ('dbus','psutil')}):
    from pixels import systeminfo as hw


class HomeTests(unittest.TestCase):
    def test_invalid_preferences(self):
        for raw in [None, [], {'tone':-1,'profile':4,'stick':'1','timeout':True}]:
            self.assertEqual(hw.settings(raw), hw.DEFAULTS)
        self.assertEqual(hw.settings({'profile':2,'theme':1})['profile'],2)

    def test_cleanup_keeps_running_pending_and_nonpackages(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(hw,'CACHE',Path(folder)):
            (hw.CACHE/'active').write_text('0.10')
            (hw.CACHE/'pending').write_text('0.9.2')
            keep=['flopanx-0.10.nx','flopanx-0.9.2.nx','notes.nx','catalog.nx','flopanx-experiment.nx']
            for name in keep+['flopanx-0.8.nx']:(hw.CACHE/name).write_bytes(b'test')
            (hw.CACHE/'flopanx-0.9.nx').symlink_to('catalog.nx')
            self.assertEqual(hw.cache_size(),4)
            hw.clean()
            self.assertTrue(all((hw.CACHE/n).is_file() for n in keep))
            self.assertFalse((hw.CACHE/'flopanx-0.8.nx').exists())
            self.assertTrue((hw.CACHE/'flopanx-0.9.nx').is_symlink())

    def test_power_and_runtime(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(Path,'glob',return_value=[Path(folder)]):
            d=Path(folder)
            self.assertIsNone(hw.battery()['charge'])
            for k,v in dict(type='Battery',capacity=50,voltage_now=4000000,current_now=-1000000,
                            charge_now=2500000,status='Discharging').items():
                (d/k).write_text(str(v))
            b=hw.battery()
            self.assertEqual((b['charge'],b['watts'],b['remaining']),(50,4,'~2h 30m'))
            (d/'current_now').write_text('0')
            self.assertEqual(hw.battery()['remaining'],'--')

    def test_old_flipctl_swap_is_retired(self):
        for old in (0,1):
            prefs = hw.settings({'swap':old,'guard':1,'xy':1,'animations':0})
            self.assertNotIn('swap',prefs)
            self.assertEqual(prefs['ab_layout'],0)
            self.assertEqual((prefs['guard'],prefs['xy'],prefs['animations']),(1,1,0))
        self.assertEqual(hw.settings({'ab_layout':1})['ab_layout'],1)
