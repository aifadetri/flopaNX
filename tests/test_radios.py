"""Radio changes must be confirmed by Linux, including on slow controllers."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, MagicMock
import sys

with patch.dict(sys.modules,dbus=MagicMock()):
    from pixels import radios
    from frontend import wifi


class Controls(unittest.TestCase):
    def test_explicit_dbus_variant_for_no_introspection(self):
        for key in ('wifi','bt'):
            with patch.object(radios,'dbus') as dbus:
                obj = dbus.Interface.return_value
                obj.GetManagedObjects.return_value = {'/hci0':{radios.BLUE:{}}}
                radios.service(key,False)
                obj.Set.assert_called_once()
                self.assertEqual(obj.Set.call_args.kwargs['signature'],'ssv')
                dbus.Boolean.assert_called_once_with(False,variant_level=1)
                dbus.SystemBus.return_value.close.assert_called_once()

    def test_delayed_request_succeeds_after_timeout(self):
        with patch.object(radios,'block_state',return_value='clear'), \
                patch.object(radios,'service',side_effect=[TimeoutError(),False]), \
                patch.object(radios,'set_block') as fallback:
            value,detail = radios.change('bt',False)
            self.assertFalse(value)
            self.assertIn('verified',detail)
            fallback.assert_not_called()

    def test_cannot_enable_hard_blocked_device(self):
        with patch.object(radios,'block_state',return_value='hard'), \
                patch.object(radios,'service') as service:
            self.assertFalse(radios.state('wifi'))
            with self.assertRaisesRegex(radios.RadioError,'Hardware blocked'):
                radios.change('wifi',True)
            service.assert_not_called()

    def test_do_not_silently_change_other_adapters(self):
        with patch.object(radios,'switches',return_value=[Path('rfkill1'),Path('rfkill2')]), \
                patch.object(radios.subprocess,'run') as command:
            with self.assertRaisesRegex(radios.RadioError,'unique'):
                radios.set_block('wifi',True)
            command.assert_not_called()

    def test_fallback_only_changes_board_switch_and_verifies(self):
        with tempfile.TemporaryDirectory() as folder:
            paths = [Path(folder)/('rfkill'+str(i)) for i in range(3)]
            for node,kind,name in zip(paths,['wlan','bluetooth','bluetooth'],['phy0','hci0','bluedroid_pm0']):
                node.mkdir()
                for k,v in [('soft','0'),('hard','0'),('type',kind),('name',name)]:
                    (node/k).write_text(v)
            with patch.object(Path,'glob',return_value=paths), patch.object(radios.time,'sleep'), \
                    patch.object(radios,'service',side_effect=TimeoutError()), \
                    patch.object(radios.subprocess,'run',side_effect=lambda *a,**k:(paths[2]/'soft').write_text('1')) as run:
                self.assertFalse(radios.change('bt',False)[0])
                self.assertEqual(run.call_args.args[0],['/usr/sbin/rfkill','block','2'])
                self.assertEqual(radios.block_state('wifi'),'clear')
                self.assertEqual(radios.block_state('bt'),'soft')

    def test_refuse_to_report_success_if_state_did_not_change(self):
        with patch.object(radios,'service',return_value=True), patch.object(radios,'block_state',return_value='clear'), \
                patch.object(radios,'switches',return_value=[Path('rfkill0')]), \
                patch.object(radios,'set_block'), patch.object(radios.time,'sleep'):
            with self.assertRaisesRegex(radios.RadioError,'unchanged'):
                radios.change('bt',False)

    def test_scanning_does_not_override_home_switch(self):
        with patch.object(wifi,'nm',return_value='disabled') as nm:
            with self.assertRaisesRegex(wifi.Problem,'Wi-Fi is off'):
                wifi.networks()
            nm.assert_called_once_with('radio','wifi')
