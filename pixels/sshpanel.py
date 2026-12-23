"""Opt-in OpenSSH for the signed panel. No privileged service or system config."""

import base64
import hashlib
import ipaddress
import json
import lzma
import os
import queue
import re
import select
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
IPC = Path("/opt/flopa/home/user/.flopa-24/flopassh.sock")
PORTS = (2222, 2223, 8022)
TIMERS = (15, 30, 60)
DAEMON = "092b9a55c07b9f8c3b089e0461d00d375e8f8dac4ac7754e2363361a3b7846b0"
PRIVATE = tuple(
    map(ipaddress.ip_network, ["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"])
)


def clock():
    # A sleeping Switch must still count down the access window.
    if hasattr(time, "CLOCK_BOOTTIME"):
        return time.clock_gettime(time.CLOCK_BOOTTIME)
    return time.monotonic()


def clean_key(key):
    """Accept one bare Ed25519 public key. Discard options and file metadata."""
    if not isinstance(key, str) or not re.fullmatch(
        r"ssh-ed25519 [A-Za-z0-9+/]{68}", key
    ):
        raise ValueError("Bad key")
    from cryptography.hazmat.primitives import serialization as s

    canonical = s.load_ssh_public_key(key.encode()).public_bytes(
        s.Encoding.OpenSSH, s.PublicFormat.OpenSSH
    )
    if canonical != key.encode():
        raise ValueError("Bad key")
    return key


def fingerprint(key):
    blob = base64.b64decode(key.split()[1], validate=True)
    return base64.b64encode(hashlib.sha256(blob).digest()).decode().rstrip("=")


def endpoint():
    from external import network

    addr = network()
    if not any(addr.network.subnet_of(n) for n in PRIVATE):
        raise RuntimeError("Use private Wi-Fi")
    return addr


def prepare():
    from cryptography.hazmat.primitives import serialization as s
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    if os.getuid() == 0 or os.getuid() != os.geteuid():
        raise RuntimeError("Run as flopa")
    folder = Path.home() / ".local/share/flopanx-ssh"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    if folder.is_symlink() or folder.stat().st_uid != os.getuid():
        raise RuntimeError("Check SSH folder")
    folder.chmod(0o700)
    host = folder / "host_ed25519"
    if not host.exists():
        generated = Ed25519PrivateKey.generate()
        raw = generated.private_bytes(
            s.Encoding.PEM, s.PrivateFormat.OpenSSH, s.NoEncryption()
        )
        with tempfile.NamedTemporaryFile(dir=folder) as tmp:
            tmp.write(raw)
            tmp.flush()
            os.link(tmp.name, host)
    if host.is_symlink() or host.stat().st_mode & 0o077:
        raise RuntimeError("Check host key")
    loaded = s.load_ssh_private_key(host.read_bytes(), None)
    pub = (
        loaded.public_key()
        .public_bytes(s.Encoding.OpenSSH, s.PublicFormat.OpenSSH)
        .decode()
    )
    return host, fingerprint(clean_key(pub))


def config(host, keys, addr):
    return f"""HostKey {host}
AuthorizedKeysFile {keys}
AllowUsers flopa@{addr.network}
AuthenticationMethods publickey
PubkeyAcceptedAlgorithms ssh-ed25519
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
UsePAM no
PermitUserEnvironment no
PermitUserRC no
DisableForwarding yes
PermitTunnel no
X11Forwarding no
LoginGraceTime 30
MaxAuthTries 3
MaxSessions 4
ClientAliveInterval 30
ClientAliveCountMax 2
Subsystem sftp internal-sftp
"""


def close_peer(sock, proc):
    try:
        sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass
    sock.close()
    if proc.poll() is None:
        try:
            proc.wait(timeout=0.4)
        except subprocess.TimeoutExpired:
            proc.terminate()
            try:
                proc.wait(timeout=0.4)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


class Manager:
    def __init__(self):
        self.offer = None
        self.origin = "live"
        self.screen = ""
        self.state = {"state": "off"}
        self.cancel = threading.Event()
        self.requests = queue.Queue(maxsize=1)
        self.until = 0
        self.peers = []
        self.qr = None
        self.worker = None
        self.cooldown = 0
        threading.Thread(target=self.ipc, daemon=True).start()

    def shutdown(self):
        self.cancel.set()
        if self.worker and self.worker.is_alive():
            self.worker.join(timeout=4)

    def snapshot(self):
        info = dict(self.state)
        if info["state"] == "on":
            info.update(peers=self.peers, seconds=max(0, int(self.until - clock())))
        return info

    def ipc(self):
        # The guest can request review. Only the native panel can approve it.
        while True:
            try:
                IPC.parent.mkdir(exist_ok=True, mode=0o700)
                if IPC.is_socket():
                    IPC.unlink()
                with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as server:
                    server.bind(str(IPC))
                    IPC.chmod(0o600)
                    server.listen(4)
                    server.settimeout(2)
                    while IPC.is_socket():
                        try:
                            conn, _ = server.accept()
                        except TimeoutError:
                            continue
                        with conn:
                            try:
                                conn.settimeout(0.3)
                                req = json.loads(conn.recv(1024))
                                action = req["action"]
                                if action == "stop":
                                    self.cancel.set()
                                elif action in ("review", "card"):
                                    if action == "review":
                                        if (
                                            req["port"] not in PORTS
                                            or req["minutes"] not in TIMERS
                                        ):
                                            continue
                                        req = {
                                            "action": action,
                                            "port": int(req["port"]),
                                            "minutes": int(req["minutes"]),
                                            "key": clean_key(req["key"]),
                                        }
                                    self.requests.put_nowait((time.monotonic(), req))
                                elif action != "status":
                                    continue
                                conn.send(json.dumps(self.snapshot()).encode())
                            except (
                                OSError,
                                KeyError,
                                ValueError,
                                TypeError,
                                RecursionError,
                                queue.Full,
                            ):
                                # A malformed or repeated request gets no reply.
                                pass
            except OSError:
                time.sleep(3)

    def serve(self, offer):
        clients = {}
        try:
            self.listen(offer, clients)
            self.state = {"state": "off"}
        except (
            RuntimeError,
            ValueError,
            OSError,
            subprocess.SubprocessError,
            lzma.LZMAError,
        ) as exc:
            self.state = {
                "state": "error",
                "message": str(exc)
                if isinstance(exc, RuntimeError)
                else "SSH start failed",
            }
            print("flopaSSH", type(exc).__name__, flush=True)
        finally:
            if self.state["state"] in ("starting", "on"):
                self.state = {"state": "error", "message": "Check SSH setup"}
            for sock, proc in clients.values():
                close_peer(sock, proc)
            self.peers = []

    def listen(self, offer, clients):
        addr = endpoint()
        host, fp = prepare()
        key, port, minutes = offer["key"], offer["port"], offer["minutes"]
        with (
            tempfile.TemporaryDirectory(prefix="session-", dir=host.parent) as name,
            socket.socket() as listener,
        ):
            folder = Path(name)
            executable = folder / "sshd"
            binary = lzma.decompress((BASE / "sshd.xz").read_bytes())
            if hashlib.sha256(binary).hexdigest() != DAEMON:
                raise RuntimeError("Check OTA package")
            executable.write_bytes(binary)
            executable.chmod(0o700)
            keys = folder / "client.pub"
            keys.write_text(clean_key(key) + "\n")
            settings = folder / "sshd_config"
            settings.write_text(config(host, keys, addr))
            # Each sshd owns one accepted socket in inetd mode. No global listener.
            args = [str(executable), "-i", "-e", "-f", str(settings)]
            env = {"HOME": str(Path.home()), "LANG": "C.UTF-8", "PATH": "/usr/bin:/bin"}
            subprocess.run(
                [str(executable), "-t", "-f", str(settings)],
                env=env,
                check=True,
                timeout=4,
            )
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                listener.bind((str(addr.ip), port))
            except OSError:
                raise RuntimeError("Port busy or offline") from None
            listener.listen(4)
            listener.setblocking(False)
            self.until = clock() + minutes * 60
            self.state = {
                "state": "on",
                "ip": str(addr.ip),
                "port": port,
                "host": fp,
                "client": fingerprint(key),
            }
            next_check = time.monotonic() + 3
            while not self.cancel.is_set() and clock() < self.until:
                if time.monotonic() >= next_check:
                    if endpoint() != addr:
                        raise RuntimeError("Wi-Fi changed")
                    next_check = time.monotonic() + 3
                for peer, (sock, proc) in list(clients.items()):
                    if proc.poll() is not None:
                        sock.close()
                        del clients[peer]
                self.peers = [peer[0] for peer in clients]
                if not select.select([listener], [], [], 0.25)[0]:
                    continue
                try:
                    sock, peer = listener.accept()
                except BlockingIOError:
                    continue
                sock.setblocking(True)
                if self.cancel.is_set() or clock() >= self.until:
                    sock.close()
                    break
                if (
                    len(clients) >= 4
                    or ipaddress.ip_address(peer[0]) not in addr.network
                ):
                    sock.close()
                    continue
                try:
                    child = subprocess.Popen(
                        args,
                        stdin=sock,
                        stdout=sock,
                        stderr=subprocess.DEVNULL,
                        cwd=Path.home(),
                        env=env,
                    )
                except OSError:
                    sock.close()
                    raise
                clients[peer] = sock, child

    def poll(self, available, visible):
        now = time.monotonic()
        if self.screen and not visible:
            self.dismiss()
        if self.screen == "review" and now - self.opened > 40:
            self.dismiss()
        if self.screen == "card" and self.state["state"] != "on":
            self.dismiss()
        try:
            ts, req = self.requests.get_nowait()
        except queue.Empty:
            return
        if not available or self.screen or now - ts > 2:
            return
        if (
            req["action"] == "review"
            and self.state["state"] in ("off", "error")
            and now >= self.cooldown
        ):
            if self.worker and self.worker.is_alive():
                return
            self.offer = req
            self.opened = now
            self.screen = "review"
        elif req["action"] == "card" and self.state["state"] == "on":
            self.card()

    def card(self):
        from display_qr import QrCode

        info = self.state
        if info["state"] != "on":
            return
        self.info = info
        url = f"ssh://flopa@{info['ip']}:{info['port']}"
        self.qr = QrCode.encode_text(url, QrCode.Ecc.MEDIUM)
        self.screen = "card"

    def dismiss(self):
        self.screen = ""
        self.offer = None
        self.cooldown = time.monotonic() + 0.8

    def action(self, k):
        if k in ("menu", "back", "close", "esc"):
            self.dismiss()
        elif (
            self.screen == "review"
            and k in ("run", "approve")
            and time.monotonic() - self.opened >= 0.8
        ):
            self.cancel.clear()
            self.state = {"state": "starting"}
            self.worker = threading.Thread(
                target=self.serve, args=(self.offer,), daemon=True
            )
            self.worker.start()
            self.dismiss()
        elif self.screen == "card" and k in ("run", "stop"):
            self.cancel.set()
            self.dismiss()

    def draw(self, c, footer):
        import skin

        ink, orange, paper = skin.ink, skin.amber, skin.paper

        def label(*args):
            skin.label(c, *args)

        def rect(*args):
            skin.rect(c, *args)

        rect(0, 0, 1280, 720, orange)
        rect(0, 0, 1280, 82, ink)
        label(40, 40, "flopaNX   /   flopaSSH", 52, orange)
        if self.screen == "review":
            opt = self.offer
            label(1000, 40, "LOCAL ACCESS", 35, paper, 240)
            label(48, 154, "Allow a Linux login as flopa?", 65, ink)
            label(
                50,
                227,
                "Compare this laptop key with ssh-keygen -lf on your computer.",
                38,
                ink,
            )
            rect(45, 274, 1190, 138, ink, 18)
            label(78, 313, "CLIENT KEY   /   SHA256", 32, orange)
            label(78, 368, fingerprint(opt["key"]), 48, paper, 1118, False, False)
            label(
                50,
                484,
                f"Wi-Fi only    /    Port {opt['port']}    /    {opt['minutes']} minutes",
                44,
                ink,
            )
            label(
                50,
                551,
                "This key gives shell and file access. Only approve your own key.",
                35,
                ink,
            )
            footer(
                [
                    ("back", 42, 440, "B", "Deny"),
                    ("approve", 718, 500, "X", "Allow access"),
                ]
            )
        else:
            opt = self.info
            label(1060, 40, "ONLINE", 38, paper, 180)
            rect(42, 128, 430, 430, 0xFFFFFF, 16)
            n = self.qr.get_size()
            step = 424 // (n + 8)
            start = (430 - n * step) // 2
            for y in range(n):
                for x in range(n):
                    if self.qr.get_module(x, y):
                        rect(
                            42 + start + x * step, 128 + start + y * step, step, step, 0
                        )
            label(508, 162, "SSH   /   Same Wi-Fi", 55, ink, 730)
            rect(506, 220, 730, 88, ink, 14)
            label(
                871,
                264,
                f"ssh -p {opt['port']} flopa@{opt['ip']}",
                43,
                orange,
                698,
                True,
            )
            label(510, 368, "Switch host key   /   SHA256", 36, ink)
            label(510, 425, opt["host"][:22], 49, ink, 720, False, False)
            label(510, 475, opt["host"][22:], 49, ink, 720, False, False)
            label(510, 544, "Match both lines before connecting.", 32, ink, 725)
            footer(
                [("back", 42, 440, "B", "Back"), ("stop", 718, 500, "X", "Stop SSH")]
            )
