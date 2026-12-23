"""Wi-Fi Monitor, no radio changes or elevated privileges."""
import ast
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock
from pixels import monitor as m


class RadioTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.now = 12.
        self.available = True
        settings = patch.multiple(m, NET=root/'net', WIRELESS=root/'signal',
                                  RUN=root, installed=lambda: self.available,
                                  time=Mock(monotonic=lambda: self.now))
        settings.start()
        self.addCleanup(settings.stop)
        self.view = m.Monitor()
        self.nic('wlp1s0', 1)
        m.WIRELESS.write_text('wlp1s0: 0000 40. -59. -256\n')
        self.view.poll()

    def nic(self, name, kind):
        dev = m.NET/name
        (dev/'phy80211').mkdir(parents=True)
        (dev/'statistics').mkdir()
        (dev/'statistics/rx_packets').write_text('123')
        (dev/'operstate').write_text('up')
        (dev/'type').write_text(str(kind))
        return dev

    def state(self, name):
        (m.RUN/'status.json').write_text(json.dumps({'state': name, 'until': 55}))
        self.view.poll(True)

    def test_graph(self):
        self.assertEqual(self.view.info, ('wlp1s0', 123, -59, False, True))
        self.now += 2
        (m.NET/'wlp1s0/statistics/rx_packets').write_text('143')
        self.view.poll()
        self.assertEqual(list(self.view.rates), [10])
        self.nic('mon0', 803)
        self.now += 1
        self.view.poll()
        self.assertEqual(self.view.info, ('mon0', 123, None, True, True))
        self.assertFalse(self.view.rates)
        self.assertFalse(self.view.can_start())

    def test_monitor_requires_helper(self):
        self.available = False
        for key in ('ok', 'ok'):
            self.assertIsNone(self.view.action(key))
        self.assertFalse(self.view.confirm)
        self.assertEqual(self.view.action('view'), 'terminal')

    def test_warning(self):
        self.assertIsNone(self.view.action('ok'))
        self.assertIsNone(self.view.action('back'))
        self.assertFalse(self.view.confirm)
        self.view.action('ok')
        self.now += 13
        self.assertIsNone(self.view.action('ok'))
        self.assertEqual(self.view.action('ok'), 'authorize')
        self.assertEqual(self.view.action('back'), 'back')

    def test_recheck_before_prompt(self):
        self.view.action('ok')
        (m.NET/'wlp1s0/operstate').write_text('down')
        self.assertIsNone(self.view.action('ok'))
        self.assertFalse(self.view.confirm)

    def test_stop_and_lockout(self):
        stop = m.RUN/'stop'
        stop.touch()
        self.state('monitor')
        self.assertEqual(self.view.seconds, 43)
        self.assertIsNone(self.view.action('ok'))
        self.assertEqual(stop.read_bytes(), b'1')
        for s in ('restoring','failed','retry'):
            self.state(s)
            self.assertFalse(self.view.can_start())
        self.state('ready')
        self.assertTrue(self.view.can_start())

    def test_no_follow(self):
        (m.RUN/'stop').symlink_to(m.WIRELESS)
        self.state('starting')
        self.view.action('ok')
        self.assertTrue(m.WIRELESS.read_text().startswith('wlp1s0:'))

    def test_missing_stats(self):
        (m.NET/'wlp1s0/statistics/rx_packets').unlink()
        m.WIRELESS.write_text('wlp1s0: 0 0 --')
        (m.RUN/'status.json').write_text('{"state": "monitor", "until": null}')
        self.view.poll(True)
        self.assertEqual(self.view.info[1:3], (None, None))
        self.assertEqual(self.view.stage, 'idle')

    def test_keyboard_and_touch(self):
        # Use the actual panel's event handler with no SDL or terminal.
        source = (Path(__file__).parents[1]/'frontend/panel.py').read_text()
        body = next(n for n in ast.parse(source).body
                    if isinstance(n, ast.FunctionDef) and n.name == 'event')
        for key in ('run','monitor'):
            terms = []
            ns = dict(now=lambda:self.now, on_desk=False, term_visible=False,
                      aquarium=False, page='wifi', busy=True, working='scan',
                      request_id=1, radio_panel=m.Monitor(), term_command=terms.append)
            exec(compile(ast.Module([body], []), 'panel', 'exec'), ns)
            ns['event'](key, True)
            self.assertEqual(ns['page'], 'monitor')
            self.assertFalse(ns['busy'])
            ns['event']('ok', True)
            self.assertFalse(terms)
            ns['event']('ok', True)
            self.assertEqual(terms, ['show'])
            self.assertTrue(ns['term_authorize'])
