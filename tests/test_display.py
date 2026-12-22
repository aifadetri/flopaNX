"""External Display admission, approval and lifecycle without an X server."""
import asyncio
import ipaddress
import json
import socket
import unittest
from unittest.mock import patch

from pixels import external


class Headers(dict):
    def get_all(self, key):
        return self.get(key, [])


class Browser:
    path = "/display"
    closed = False
    remote_address = ("192.168.3.8", 51002)

    def __init__(self):
        self.messages = []

    async def close(self, *args):
        self.closed = True

    async def send(self, value):
        self.messages.append(value)


class DisplayTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.sock, self.panel = socket.socketpair(socket.AF_UNIX, socket.SOCK_DGRAM)
        self.addCleanup(self.sock.close)
        self.addCleanup(self.panel.close)
        self.session = external.Session(
            self.sock, None, ipaddress.ip_interface("192.168.3.2/24")
        )

    def test_only_wireless_address(self):
        data = [
            {"ifname": "eth0", "addr_info": [
                {"scope": "global", "local": "192.168.3.2", "prefixlen": 24}
            ]}
        ]
        with patch.object(external.subprocess, "check_output", return_value=json.dumps(data)), patch.object(
            external.Path, "exists", return_value=False
        ):
            with self.assertRaises(RuntimeError):
                external.network()
        data[0]["ifname"] = "wlan0"
        with patch.object(external.subprocess, "check_output", return_value=json.dumps(data)), patch.object(
            external.Path, "exists", return_value=True
        ):
            self.assertEqual(self.session.iface, external.network())

    async def test_host_and_origin(self):
        request = self.session.request
        host = "192.168.3.2:8443"
        h = Headers(Host=[host], Origin=["https://" + host])
        self.assertIsNone(await request("/display", h))
        self.assertEqual((await request("/", h))[0], 200)
        h["Origin"] = ["https://example.org"]
        self.assertEqual((await request("/display", h))[0], 404)
        h["Host"] = ["example.org"]
        self.assertEqual((await request("/", h))[0], 403)

    async def test_pairing_is_bound_to_one_connection(self):
        first = Browser()
        task = asyncio.create_task(self.session.serve(first))
        await asyncio.sleep(0)
        pair = json.loads(self.panel.recv(2048))
        self.assertEqual(first.messages, ["pair " + pair["code"]])
        second = Browser()
        await self.session.serve(second)
        self.assertTrue(second.closed)
        self.panel.send(b"wrong")
        self.session.command()
        self.assertFalse(self.session.approve.is_set())
        self.panel.send(b"stop")
        self.session.command()
        await asyncio.wait_for(task, 1)
        self.assertEqual(len(first.messages), 1)
        self.assertFalse(self.session.approve.is_set())

    async def test_routed_client_denied(self):
        browser = Browser()
        browser.remote_address = ("192.168.5.7", 1234)
        await self.session.serve(browser)
        self.assertTrue(browser.closed)
        self.assertIsNone(self.session.viewer)
        self.assertFalse(browser.messages)

    def test_keys(self):
        self.assertEqual(external.keysym("KeyC"), "c")
        self.assertEqual(external.keysym("ControlLeft"), "Control_L")
        self.assertEqual(external.keysym("ArrowLeft"), "Left")
        self.assertIsNone(external.keysym("unknown"))
