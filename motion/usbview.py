"""Read-only FlipCTL USB bus view with a compatibility link for Wi-Fi Scanner."""
import os
from pathlib import Path
import subprocess

BUS = Path('/sys/bus/usb/devices')
NET = Path('/sys/class/net')
RADIO = '2-1.1'


def radio_device(net):
    adapters = [p for p in net.iterdir() if (p/'device').exists()
                and ((p/'wireless').exists() or (p/'phy80211').exists())
                and not p.name.startswith(('p2p', 'ap', 'mon'))]
    if not adapters:
        return None
    iface = min(adapters, key=lambda p: ((p/'device/driver').resolve().name != 'brcmfmac',
                                         p.name != 'wlan0', p.name))
    return iface/'device'


def refresh(view, bus=BUS, net=NET):
    # The view is mounted at the same depth as the real bus in the sandbox.
    # Preserve the kernel's relative links into /sys/devices, including interfaces.
    wanted = {}
    for entry in bus.iterdir():
        try:
            wanted[entry.name] = os.readlink(entry)
        except FileNotFoundError:
            continue  # unplug during enumeration
    if RADIO not in wanted:
        radio = radio_device(net)
        if radio:
            wanted[RADIO] = str(radio)
    for entry in view.iterdir():
        if entry.is_symlink() and entry.name not in wanted:
            entry.unlink()
    for name, target in wanted.items():
        dest = view/name
        if dest.is_symlink() and os.readlink(dest) == target:
            continue
        if os.path.lexists(dest) and not dest.is_symlink():
            continue
        pending = view.parent/('.next-' + view.name)
        pending.unlink(missing_ok=True)
        pending.symlink_to(target)
        os.replace(pending, dest)


def watch(view, proc):
    # No elevated access to /dev/bus/usb or the system log. A bounded poll also
    # covers older kernels where some uevents are hidden from this session.
    while True:
        try:
            proc.wait(timeout=.5)
            return
        except subprocess.TimeoutExpired:
            pass
        try:
            refresh(view)
        except OSError:
            if not view.is_dir():
                return


def prepare(runtime):
    import tempfile
    if BUS.is_dir():
        try:
            view = Path(tempfile.mkdtemp(prefix='usb-', dir=runtime))
            refresh(view)
            return view
        except OSError as exc:
            print('Using native USB tree:', exc, flush=True)
    return None
