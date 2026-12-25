"""Radio power from the logged-in session. No elevated helper or shell."""
from pathlib import Path
import os
import subprocess
import time

import dbus

NM = 'org.freedesktop.NetworkManager'
BLUE = 'org.bluez.Adapter1'
LABEL = {'wifi':'Wi-Fi', 'bt':'Bluetooth'}
KIND = {'wifi':'wlan', 'bt':'bluetooth'}


class RadioError(Exception):
    pass


def switches(key):
    nodes = sorted(p for p in Path('/sys/class/rfkill').glob('rfkill[0-9]*')
                   if p.name[6:].isdigit() and read(p/'type') == KIND[key])
    # On Switchroot, unblocking the board brings up the HCI controller.
    if key == 'bt':
        board = [p for p in nodes if read(p/'name').startswith('bluedroid_pm')]
        if board:
            return board
    return nodes


def read(path):
    try:
        return path.read_text().strip()
    except OSError:
        return ''


def block_state(key):
    nodes = switches(key)
    if not nodes:
        return 'absent'
    if all(read(p/'hard') == '1' for p in nodes):
        return 'hard'
    if all(read(p/'soft') == '1' for p in nodes):
        return 'soft'
    if all(read(p/'soft') == read(p/'hard') == '0' for p in nodes):
        return 'clear'
    return 'mixed'


def set_block(key, blocked):
    nodes = switches(key)
    if len(nodes) != 1:
        raise RadioError('No unique rfkill switch')
    node = nodes[0]
    if read(node/'hard') == '1':
        raise RadioError('Hardware blocked')
    try:
        subprocess.run(['/usr/sbin/rfkill', 'block' if blocked else 'unblock', node.name[6:]],
                       check=True, timeout=5, capture_output=True)
    except subprocess.CalledProcessError as e:
        if b'permitted' in e.stderr or b'denied' in e.stderr:
            raise RadioError('rfkill permission denied') from e
        raise RadioError('rfkill exit '+str(e.returncode)) from e


def service(key, value=None):
    bus = dbus.SystemBus(private=True)
    try:
        if key == 'wifi':
            path = '/org/freedesktop/NetworkManager'
            name, iface, prop = NM, NM, 'WirelessEnabled'
        else:
            name, iface, prop = 'org.bluez', BLUE, 'Powered'
            root = bus.get_object(name, '/', introspect=False)
            objects = dbus.Interface(root, 'org.freedesktop.DBus.ObjectManager').GetManagedObjects(timeout=4)
            paths = sorted(p for p, fields in objects.items() if BLUE in fields)
            if not paths:
                raise RadioError('No BlueZ adapter')
            if len(paths) > 1:
                # Never switch off a USB controller just because it enumerated first.
                paths = [p for p in paths if '/usb' not in str((Path('/sys/class/bluetooth')/Path(p).name).resolve())]
                if len(paths) != 1:
                    raise RadioError('Multiple Bluetooth adapters')
            path = paths[0]
        proxy = dbus.Interface(bus.get_object(name, path, introspect=False), dbus.PROPERTIES_IFACE)
        if value is not None:
            # With introspection off, dbus-python otherwise infers ssb, not ssv.
            proxy.Set(iface, prop, dbus.Boolean(value, variant_level=1), signature='ssv', timeout=10)
        return bool(proxy.Get(iface, prop, timeout=4))
    finally:
        bus.close()


def reason(exc):
    if isinstance(exc, RadioError):
        return str(exc)
    if isinstance(exc, (TimeoutError, subprocess.TimeoutExpired)):
        return 'Timed out'
    if hasattr(exc, 'get_dbus_name'):
        return (exc.get_dbus_name() or 'DBus error').split('.')[-1][:32]
    return type(exc).__name__[:32]


def state(key):
    block = block_state(key)
    if block in ('hard','soft'):
        return False
    return service(key)


def wait_for(key, value):
    for delay in (.15,.25,.5,.75,1):
        time.sleep(delay)
        if state(key) == value:
            return True
    return False


def change(key, value):
    block = block_state(key)
    if block == 'hard':
        if value:
            raise RadioError('Hardware blocked')
        return False, 'Hardware blocked'
    if key == 'bt' and value and block == 'soft':
        set_block(key, False)
        # The platform driver starts nvwifibt asynchronously.
        for _ in range(20):
            if list(Path('/sys/class/bluetooth').glob('hci*')):
                break
            time.sleep(.2)
    backend = 'NetworkManager' if key == 'wifi' else 'BlueZ'
    try:
        service(key, value)
        if wait_for(key, value):
            return value, backend+' verified'
        cause = 'State unchanged'
    except Exception as exc:
        cause = reason(exc)
    # A slow Set can time out after the controller already changed state.
    try:
        if state(key) == value:
            return value, backend+' verified after '+cause
    except Exception:
        pass
    if key == 'wifi' and cause in ('UnknownMethod','UnknownProperty','InvalidArgs'):
        try:
            subprocess.run(['/usr/bin/nmcli','radio','wifi','on' if value else 'off'],
                           check=True, timeout=10, capture_output=True)
            if wait_for(key, value):
                return value, 'nmcli verified'
        except Exception as exc:
            cause = reason(exc)
    if not switches(key) or cause == 'Multiple Bluetooth adapters':
        raise RadioError(backend+' / '+cause)
    try:
        set_block(key, not value)
        if value:
            time.sleep(.5)
            service(key, True)
        if wait_for(key, value):
            return value, 'rfkill verified after '+cause
    except Exception as exc:
        raise RadioError(cause+' / '+reason(exc)) from exc
    raise RadioError(cause+' / state unchanged')


def diagnostics(results):
    import nxdevice as device
    import nxexpand as storage
    try:
        _, current, target = storage.inspect_card()
        fs = os.statvfs('/')
        disk = '%.1f / %.1f GiB    ext4 usable %.1f GiB' % (
            current/2097152, target/2097152, fs.f_blocks*fs.f_frsize/2**30)
    except (OSError,ValueError) as exc:
        disk = str(exc) if isinstance(exc,ValueError) else 'SD check failed'
    rows = [('Linux partition', disk), ('Device setup', device.setup_status())]
    for key in ('wifi','bt'):
        try:
            status = 'On' if service(key) else 'Off'
        except Exception as exc:
            status = reason(exc)
        rows.extend([(LABEL[key], status+'    /    rfkill '+block_state(key)),
                     ('Last change', results.get(key, 'No request this session'))])
    return rows
