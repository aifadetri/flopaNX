"""Run from the repository root with python3 -m unittest discover -s tests."""
from itertools import permutations
import unittest

from motion.controls import ControlState, PanelControls, list_step, tile_step


class InputTests(unittest.TestCase):
    def setUp(self):
        self.pad = ControlState()
        self.buttons = {544:'up', 545:'down', 546:'left', 547:'right', 305:'ok'}

    def send(self, *events):
        return [edge for event in events for edge in self.pad.pad(*event, self.buttons)]

    def test_hat_and_buttons_in_either_order(self):
        for code in range(544, 548):
            key = self.buttons[code]
            axis = 17 if code < 546 else 16
            button = (8, 1, code, 1)
            hat = (8, 3, axis, 1 if code % 2 else -1)
            for down in permutations([button, hat]):
                for up in permutations([(8, 1, code, 0), (8, 3, axis, 0)]):
                    self.assertEqual(self.send(*down, *up), [(key, True), (key, False)])

    def test_two_taps_with_no_delay(self):
        tap = [(3, 1, 545, 1), (3, 3, 17, 1), (3, 1, 545, 0), (3, 3, 17, 0)]
        self.assertEqual(self.send(*tap, *tap), [('down', True), ('down', False)] * 2)

    def test_repeated_down_and_mirrored_confirm(self):
        self.assertEqual(self.send((3,1,305,1), (3,1,305,2), (3,1,305,1),
                                   (4,1,305,1), (3,1,305,0)), [('ok',True)])
        self.assertEqual(self.pad.forget(4), [('ok', False)])
        self.assertEqual(self.send((3,1,305,1)), [('ok', True)])

    def test_keyboard_mirror_and_unplug(self):
        self.assertEqual(self.send((3,3,17,-1)), [('up', True)])
        self.assertEqual(self.pad.change(('sdl',82), 'up'), [])
        self.assertEqual(self.pad.forget(3), [])
        self.assertEqual(self.pad.forget('sdl'), [('up', False)])
        self.assertFalse(self.pad.pressed)

    def test_direct_reversal_and_diagonal(self):
        self.assertEqual(self.send((3,3,17,-1), (3,3,16,1), (3,3,17,1)),
                         [('up', True), ('right', True), ('up', False), ('down', True)])

    def test_grid(self):
        for key, positions in [('right',[1,1,3,3,5,5]), ('left',[0,0,2,2,4,4]),
                               ('up',[0,1,0,1,2,3]), ('down',[2,3,4,5,4,5])]:
            self.assertEqual([tile_step(i, key) for i in range(6)], positions)

    def test_catalog_wifi_and_picker(self):
        for size in (3,4,6):
            for key, delta in [('up',-1), ('down',1), ('left',-1), ('right',1),
                               ('prev',-size), ('next',size)]:
                self.assertEqual(list_step(8,key,24,size),8+delta)
                self.assertEqual(list_step(0,key,0,size),0)
                self.assertEqual(list_step(0,key,1,size),0)

class MirrorTests(unittest.TestCase):
    def setUp(self):
        self.now=4.0
        self.state=ControlState(lambda: self.now)
        self.pad=(5,1,545)

    def test_late_mirrors_in_both_processes(self):
        for mirror in [('gtk',116),('sdl',81),(42,3,17)]:
            self.assertEqual(self.state.change(self.pad,'down'),[('down',True)])
            self.state.change(self.pad,None)
            self.now+=.055
            self.assertEqual(self.state.change(mirror,'down'),[])
            # A second pad press still registers before the mirror releases.
            self.assertEqual(self.state.change(self.pad,'down'),[('down',True)])
            self.assertEqual(self.state.change(mirror,None),[])
            self.assertEqual(self.state.change(self.pad,None),[('down',False)])

    def test_keyboard_remains_available(self):
        self.state.change(self.pad,'down')
        self.state.change(self.pad,None)
        self.now+=.18
        self.assertEqual(self.state.change(('gtk',116),'down'),[('down',True)])

    def test_hardware_bounce_and_strict_mode(self):
        for strict,expected in [(False,[('down',True)]),(True,[])]:
            c=ControlState()
            c.strict=strict
            self.assertEqual(c.change(self.pad,'down',3),[('down',True)])
            c.change(self.pad,None,3.008)
            self.assertEqual(c.change(self.pad,'down',3.015),[])
            c.change(self.pad,None,3.017)
            self.assertEqual(c.change(self.pad,'down',3.080),expected)
            c.change(self.pad,None,3.101)
            self.assertEqual(c.change(self.pad,'down',3.250),[('down',True)])


class FlipCTLTests(unittest.TestCase):
    def setUp(self):
        self.now = 8.0
        self.live = True
        self.pad = PanelControls(lambda: self.live, lambda: self.now)
        self.a = (3,1,305)
        self.b = (3,1,304)
        self.escape = ('sdl',41)

    def test_escape_before_confirm_does_not_close_the_menu(self):
        for other in (self.escape, (3,1,1), (6,1,304)):
            self.setUp()
            self.pad.physical.add(3)
            self.assertEqual(self.pad.change(other,'back'), [])
            self.now += .025
            self.assertEqual(self.pad.change(self.a,'ok'), [('ok',True)])
            self.assertEqual(self.pad.change(other,None), [])
            self.now += .20
            self.assertEqual(self.pad.flush(), [])
            self.assertEqual(self.pad.change(self.a,None), [('ok',False)])

    def test_mirror_after_release_and_fast_real_back(self):
        self.pad.change(self.a,'ok')
        self.pad.change(self.a,None)
        self.now += .045
        for mirror,key in [(self.escape,'back'), (('sdl',40),'ok'), ((7,1,304),'back')]:
            self.assertEqual(self.pad.change(mirror,key), [])
            self.assertEqual(self.pad.change(mirror,None), [])
        self.assertEqual(self.pad.change(self.b,'back'), [('back',True)])
        self.assertEqual(self.pad.change(self.b,None), [('back',False)])
        self.now += .3
        self.assertEqual(self.pad.flush(), [])

    def test_keyboard_tap_works_and_focus_loss_cancels_pending_input(self):
        for cancel in (None, 'forget', 'overlay'):
            self.pad.change(self.escape,'back')
            self.pad.change(self.escape,None)
            if cancel == 'forget':
                self.pad.forget('sdl')
            if cancel == 'overlay':
                self.live = False
            self.now += .10
            self.assertEqual(self.pad.flush(), [] if cancel else [('back',True), ('back',False)])
            self.assertFalse(self.pad.pressed)
        self.assertEqual(self.pad.change(self.escape,'back'), [('back',True)])

    def test_swapped_buttons_and_unplug(self):
        self.assertEqual(self.pad.change(self.b,'ok'), [('ok',True)])
        self.assertEqual(self.pad.forget(3), [('ok',False)])
        self.assertEqual(self.pad.change((4,1,305),'back'), [('back',True)])


class MenuLayoutTests(unittest.TestCase):
    def setUp(self):
        self.now = 5.0
        self.pad = PanelControls(lambda: True, lambda: self.now)

    def tap(self, code, buttons):
        return [edge for v in (1,2,0) for edge in
                self.pad.pad(3,1,code,v,buttons,self.now)]

    def test_quick_menu_layout_everywhere(self):
        # Even a stale per-view dictionary must not reverse the shared layout.
        for buttons in ({}, {304:'ok',305:'back'}, {304:'back',305:'ok'}):
            self.assertEqual(self.tap(305,buttons), [('ok',True),('ok',False)])
            self.assertEqual(self.tap(304,buttons), [('back',True),('back',False)])

    def test_alternate_driver_and_change_while_held(self):
        self.assertEqual(self.pad.pad(3,1,305,1,{}), [('ok',True)])
        self.pad.alternate = True
        self.assertEqual(self.pad.pad(3,1,305,0,{}), [('ok',False)])
        self.assertEqual(self.tap(304,{}), [('ok',True),('ok',False)])
        self.assertEqual(self.tap(305,{}), [('back',True),('back',False)])

    def test_one_confirm_in_picker_and_home(self):
        for mirror in (('gtk',36),('sdl',40)):
            self.now += .5
            self.assertEqual(self.pad.change(mirror,'ok'), [])
            self.now += .02
            self.assertEqual(self.tap(305,{}), [('ok',True),('ok',False)])
            self.assertEqual(self.pad.change(mirror,None), [])
            self.now += .04
            self.assertEqual(self.pad.change(mirror,'ok'), [])
            self.assertEqual(self.pad.change(mirror,None), [])
            self.now += .2
            self.assertEqual(self.pad.flush(), [])
