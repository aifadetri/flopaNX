"""Policy and local approval tests without sockets or real keys."""

import ipaddress
import sys
import time
import unittest
from unittest.mock import Mock, patch

from pixels import sshpanel as ssh


class PolicyTests(unittest.TestCase):
    def test_wifi_scope(self):
        for addr, ok in (
            ("10.0.4.4/24", True),
            ("172.21.1.1/16", True),
            ("192.168.10.3/24", True),
            ("192.168.1.4/8", False),
            ("192.0.2.3/24", False),
            ("100.64.1.2/24", False),
        ):
            interface = ipaddress.ip_interface(addr)
            with patch.dict(sys.modules, external=Mock(network=lambda i=interface: i)):
                if ok:
                    self.assertEqual(ssh.endpoint(), interface)
                else:
                    with self.assertRaises(RuntimeError):
                        ssh.endpoint()

    def test_fixed_config(self):
        cfg = ssh.config("/host", "/client", ipaddress.ip_interface("192.168.3.15/24"))
        for line in [
            "PasswordAuthentication no",
            "AuthenticationMethods publickey",
            "PermitRootLogin no",
            "KbdInteractiveAuthentication no",
            "AuthorizedKeysFile /client",
            "AllowUsers flopa@192.168.3.0/24",
            "DisableForwarding yes",
            "Subsystem sftp internal-sftp",
        ]:
            self.assertIn(line, cfg.splitlines())

    def test_no_options_or_multiple_keys(self):
        for raw in [
            "ssh-rsa abc",
            "ssh-ed25519 abc",
            "ssh-ed25519 " + "a" * 68 + "\nssh-ed25519 " + "b" * 68,
            "no-pty ssh-ed25519 " + "a" * 68,
            42,
        ]:
            with self.assertRaises(ValueError):
                ssh.clean_key(raw)

    def test_approval_is_local_explicit_and_expires(self):
        with patch.object(ssh.threading, "Thread") as thread:
            m = ssh.Manager()
            thread.reset_mock()
            event = {"action": "review"}
            m.requests.put_nowait((time.monotonic(), event))
            m.poll(False, False)
            self.assertFalse(m.screen)
            m.requests.put_nowait((time.monotonic(), event))
            m.poll(True, False)
            self.assertEqual(m.screen, "review")
            m.action("ok")
            m.action("run")
            thread.assert_not_called()
            m.opened -= 42
            m.poll(False, True)
            self.assertFalse(m.screen)
            self.assertEqual(m.snapshot()["state"], "off")
            m.cooldown = 0
            m.requests.put_nowait((time.monotonic(), event))
            m.poll(True, False)
            m.opened -= 1
            m.action("approve")
            thread.return_value.start.assert_called_once()
            self.assertEqual(m.state["state"], "starting")
            self.assertTrue(m.requests.empty())
