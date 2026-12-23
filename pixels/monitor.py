"""Read-only Linux radio view with an optional, owner-provisioned control path."""
import json
import math
import os
import stat
import time
from collections import deque
from pathlib import Path

HELPER = Path('/usr/local/sbin/nxmon')
MARKER = Path('/usr/local/share/flopanx-monitor/v1')
NET = Path('/sys/class/net')
WIRELESS = Path('/proc/net/wireless')
RUN = Path('/run/flopanx-monitor')
BUSY = {'starting', 'settling', 'monitor', 'restoring', 'retry', 'failed'}


def read(path):
    try:
        return path.read_text().strip()
    except (OSError, UnicodeError):
        return ''


def trusted(path):
    try:
        for i, p in enumerate([path, *path.parents]):
            s = p.lstat()
            if s.st_uid or s.st_mode & 0o022:
                return False
            if not (stat.S_ISDIR(s.st_mode) if i else stat.S_ISREG(s.st_mode)):
                return False
        return True
    except OSError:
        return False


def installed():
    return (trusted(HELPER) and trusted(MARKER) and os.access(HELPER, os.X_OK)
            and read(MARKER) == 'flopanx-monitor-v1')


def state():
    try:
        data = json.loads(read(RUN / 'status.json'))
        stage = data['state']
        until = float(data['until'])
        if stage in BUSY | {'ready', 'blocked'} and math.isfinite(until):
            return stage, max(0, min(180, math.ceil(until - time.monotonic())))
    except (KeyError, TypeError, ValueError, OverflowError):
        pass
    return 'idle', 0


def radio():
    try:
        devices = sorted((p for p in NET.iterdir() if (p / 'phy80211').exists()),
                         key=lambda p: (p.name != 'wlp1s0', p.name))
    except OSError:
        devices = []
    mon = NET / 'mon0'
    if read(mon / 'type') in ('801', '803'):
        dev = mon
    elif devices:
        dev = devices[0]
    else:
        return '', None, None, False, False
    monitor = read(dev / 'type') in ('801', '803')
    count = read(dev / 'statistics/rx_packets')
    signal = None
    if not monitor:
        for line in read(WIRELESS).splitlines():
            parts = line.split()
            if len(parts) >= 4 and parts[0] == dev.name + ':':
                try:
                    dbm = int(parts[3].rstrip('.'))
                    if -127 <= dbm < 0:
                        signal = dbm
                except ValueError:
                    pass
    return (dev.name, int(count) if count.isdecimal() and len(count) <= 20 else None,
            signal, monitor, read(dev / 'operstate') == 'up')


class Monitor:
    def __init__(self):
        self.rates = deque(maxlen=32)
        self.previous = None
        self.confirm = self.next = self.expire = 0
        self.message = ''
        self.stage = 'idle'
        self.seconds = 0
        self.available = False
        self.info = ('', None, None, False, False)

    def notify(self, message):
        self.message = message
        self.expire = time.monotonic() + 6

    def poll(self, force=False):
        now = time.monotonic()
        if not force and now < self.next:
            return False
        self.next = now + 1
        self.available = installed()
        self.stage, self.seconds = state() if self.available else ('idle', 0)
        self.info = radio()
        name, count = self.info[:2]
        if not self.can_start() or now >= self.confirm:
            self.confirm = 0
        if self.previous:
            old, before, stamp = self.previous
            if (old != name or before is None or count is None or count < before
                    or now - stamp > 3):
                self.rates.clear()
            elif now - stamp >= .5:
                self.rates.append(round((count - before) / (now - stamp)))
            else:
                return True
        self.previous = name, count, now
        return True

    def can_start(self):
        return (self.available and self.stage not in BUSY and self.info[0] == 'wlp1s0'
                and self.info[4] and not self.info[3])

    def action(self, key):
        now = time.monotonic()
        if key in ('back', 'menu', 'close', 'esc'):
            if not self.confirm:
                return 'back'
            self.confirm = 0
        if key in ('view', 'terminal') and not self.confirm:
            return 'terminal'
        if key != 'ok':
            return
        self.poll(True)
        if self.stage in ('starting', 'settling', 'monitor'):
            try:
                # The owner service provides only a revocable stop flag.
                fd = os.open(RUN / 'stop', os.O_WRONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
                try:
                    if not stat.S_ISREG(os.fstat(fd).st_mode):
                        raise OSError()
                    os.write(fd, b'1')
                finally:
                    os.close(fd)
                self.notify('Return to Wi-Fi requested')
            except OSError:
                self.notify('Check the recovery timer')
        elif self.can_start():
            if self.confirm > now:
                self.confirm = 0
                return 'authorize'
            self.confirm = now + 12
            self.message = ''

    def draw(self, c, footer, battery):
        import skin
        ink, amber, paper, dim = skin.ink, skin.amber, skin.paper, skin.muted
        def box(x, y, w, h, color, r=0):
            skin.rect(c, x, y, w, h, color, r)
        def label(x, y, s, size, color, width, center=False):
            skin.label(c, x, y, s, size, color, width, center)
        name, count, signal, monitor, up = self.info
        now = time.monotonic()
        mode = 'MONITOR' if monitor else 'WI-FI' if up else 'OFFLINE'
        if self.stage in BUSY and self.stage != 'monitor':
            mode = 'RECOVERY' if self.stage in ('retry','failed','restoring') else 'SWITCHING'
        box(0, 0, 1280, 78, amber)
        label(34, 39, 'flopaNX   /   Wi-Fi   /   Monitor', 52, ink, 1010)
        skin.battery(c, battery, fg=ink)
        label(40, 133, mode, 56, amber, 520)
        label(40, 197, name or 'No wireless interface', 40, paper, 510)
        value = '--' if signal is None else str(signal) + ' dBm'
        label(40, 257, 'Link signal', 33, dim, 226)
        label(274, 257, value, 36, paper, 260)
        label(40, 311, 'RX packets', 33, dim, 226)
        label(274, 311, str(count) if count is not None else '--', 36, paper, 285)
        box(580, 112, 664, 242, skin.brown, 13)
        label(604, 150, 'Receive rate', 36, paper, 290)
        rate = str(self.rates[-1]) if self.rates else '--'
        label(1060, 150, rate + ' pkt/s', 34, amber, 290, True)
        for y in range(194, 339, 44):
            box(606, y, 609, 2, 0x564738)
        peak = max(1, max(self.rates, default=0))
        for i, sample in enumerate(reversed(self.rates)):
            h = max(3, round(130 * sample / peak))
            box(1201 - i*19, 328-h, 14, h, amber)
        title, line, hint = {
            'starting': ('Starting session', 'Disconnecting the current Wi-Fi profile.', 'Wi-Fi and SSH will be offline.'),
            'settling': ('Waiting for the radio', 'The driver change includes a 15 second pause.', 'The recovery timer runs independently.'),
            'monitor': ('Receive only', 'Selected frames from the configured access point.', 'No per-frame RSSI. Use the terminal for Linux tools.'),
            'restoring': ('Restoring Wi-Fi', 'Reloading the original driver and network profile.', 'Restart flopaSSH after Wi-Fi reconnects.'),
            'retry': ('Waiting for recovery', 'Automatic recovery will try again.', 'Keep the console awake.'),
            'failed': ('Check the console', 'Recovery did not finish. Save work before restarting.', 'See the local helper log in Terminal.'),
            'ready': ('Wi-Fi restored', 'The previous profile is connected.', 'Restart flopaSSH if needed.'),
            'blocked': ('Session unavailable', 'Check the configured access point and driver.', 'Check Wi-Fi before trying again.')
        }.get(self.stage, ('Monitor session', 'Receive only on the configured access point.',
                             'The local helper checks the driver before switching.'))
        if not self.available:
            title, line, hint = ('Diagnostics only', 'Switching needs a compatible owner helper and driver.',
                                 'This update leaves your Wi-Fi driver in place.')
        elif self.stage not in BUSY and not self.can_start():
            title, line, hint = ('Check Wi-Fi', 'Connect to the configured access point first.',
                                 'An existing monitor interface is left alone.')
        if self.confirm:
            title, line, hint = ('Pause Wi-Fi and SSH?', 'Use the Linux password prompt to start a short session.',
                                 'Automatic Wi-Fi return. Backup recovery after 120 seconds.')
        if self.message and now < self.expire and not self.confirm:
            hint = self.message
        box(36, 393, 7, 178, amber)
        label(65, 417, title, 46, amber, 915)
        if self.stage in BUSY and self.seconds:
            label(1116, 417, str(self.seconds) + ' s', 47, paper, 230, True)
        label(66, 483, line, 36, paper, 1160)
        label(66, 546, hint, 33, dim, 1160)
        actions = [('back', 990, 263, 'B', 'Cancel' if self.confirm else 'Back')]
        if not self.confirm:
            actions.append(('terminal', 550, 364, 'Y', 'Terminal'))
        if self.can_start() or self.stage in ('starting','settling','monitor'):
            text = ('Confirm' if self.confirm else 'Start monitor') if self.can_start() else 'Restore Wi-Fi'
            actions.append(('ok', 36, 471, 'A', text))
        footer(actions)
