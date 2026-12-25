"""Local console setup. The only write to the boot volume is a one-shot Switchroot update."""
import ctypes
import grp
import hashlib
import io
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile

if __package__:
    from . import expand, setup as kit
else:
    import nxexpand as expand
    import nxkit as kit

require = expand.require
EXPANSION = b"""[Unit]
Description=Verify and grow the dedicated flopaNX microSD once
After=local-fs.target flopanx-owner.service
Before=systemd-user-sessions.service display-manager.service
ConditionPathExists=/usr/local/sbin/flopanx-expand

[Service]
Type=oneshot
TimeoutStartSec=infinity
ExecStart=/usr/bin/python3 -IB /usr/local/sbin/flopanx-expand
UMask=0077
PrivateTmp=yes
ProtectHome=yes
RestrictAddressFamilies=AF_UNIX AF_NETLINK
"""
MARK = Path.home()/'.local/share/flopanx-updates/setup-v1'


def enrolled():
    return grp.getgrnam('sudo').gr_gid in os.getgroups()


def password_ok(value):
    return 12 <= len(value) <= 64 and value.isascii() and value.isprintable() and value.strip() == value


def archive(secret, grow):
    require(secret or grow, 'Select an action.')
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode='w:gz', format=tarfile.USTAR_FORMAT) as tar:
        def add(name, mode, body):
            entry = tarfile.TarInfo(name)
            entry.mode, entry.size = mode, len(body)
            tar.addfile(entry, io.BytesIO(body))

        def enable(name):
            link = tarfile.TarInfo(name)
            link.type, link.linkname = tarfile.SYMTYPE, '../'+Path(name).name
            tar.addfile(link)

        if secret:
            require(password_ok(secret), 'Use 12 to 64 characters without outer spaces.')
            hashed = subprocess.check_output(
                ['/usr/bin/openssl', 'passwd', '-6', '-stdin'],
                input=secret.encode('ascii')+b'\n', timeout=12,
                env={'PATH':'/usr/bin:/bin', 'OPENSSL_CONF':'/dev/null'}).strip()
            require(re.fullmatch(rb'\$6\$[a-zA-Z0-9./]{1,16}\$[a-zA-Z0-9./]{86}', hashed),
                    'Password hashing unavailable.')
            add(kit.UNIT, 0o644, kit.SERVICE)
            add(kit.PROGRAM, 0o700, kit.APPLY)
            add(kit.REQUEST, 0o600, b'flopa:'+hashed+b'\n')
        if grow:
            add(str(expand.UNIT)[1:], 0o644, EXPANSION)
            add(str(expand.HELPER)[1:], 0o700, Path(expand.__file__).read_bytes())
        if secret:
            enable(kit.LINK)
        if grow:
            enable(str(expand.LINK)[1:])
    return buf.getvalue()


def volume(part):
    dev = (part/'dev').read_text().strip()
    for line in Path('/proc/self/mountinfo').read_text().splitlines():
        fields = line.split()
        if fields[2] == dev and fields[3] == '/' and ' - vfat ' in line:
            path = Path(re.sub(r'\\([0-7]{3})', lambda m: chr(int(m[1], 8)), fields[4]))
            require(path.stat().st_dev == os.stat('/dev/'+part.name).st_rdev,
                    'FLOPAOS mount changed.')
            return path
    return None


def udisks(action, part):
    return subprocess.run(['/usr/bin/udisksctl', action, '--no-user-interaction',
                           '-b', '/dev/'+part.name], timeout=30, capture_output=True).returncode == 0


def publish(directory, body):
    # FAT has no hard links. RENAME_NOREPLACE prevents overwriting a competing update.
    dest = directory/'update.tar.gz'
    with tempfile.NamedTemporaryFile(dir=directory, prefix='nx-', delete=False) as out:
        path = Path(out.name)
        try:
            out.write(body)
            out.flush()
            os.fsync(out.fileno())
            require(path.read_bytes() == body, 'Card verification failed.')
            libc = ctypes.CDLL(None, use_errno=True)
            require(libc.renameat2(-100, bytes(path), -100, bytes(dest), 1) == 0,
                    'Cannot stage safely. Check pending updates.')
            os.sync()
        finally:
            path.unlink(missing_ok=True)


def stage(secret, grow, expected):
    card = expand.inspect_card()
    require(card == expected, 'Card changed. Reopen Setup.')
    disk, size, target = card
    if grow:
        expand.capacity_ok()
        require(size in (expand.FACTORY, target), 'Custom partition length.')
    require(not secret or not enrolled(), 'Already enrolled. Use Terminal > Admin.')
    part = disk/(disk.name+'p1')
    mounted = volume(part) is None
    if mounted:
        require(udisks('mount', part), 'Cannot mount FLOPAOS. Use a local session.')
    try:
        boot = volume(part)
        require(boot is not None, 'FLOPAOS is unavailable.')
        require(not (boot/'emuMMC').exists(), 'Shared emuMMC cards are unsupported.')
        path = boot/'switchroot/ubuntu-noble'
        require(path.resolve() == path and os.access(path, os.W_OK) and
                path.stat().st_dev == boot.stat().st_dev, 'Check the FLOPAOS boot folder.')
        require(hashlib.sha256((path/'initramfs').read_bytes()).hexdigest() == kit.INIT,
                'Expected the original 0.7 boot files.')
        require(not any((path/name).exists() for name in
                        ('update.tar.gz', '.reinit', '.cleanup', 'modules.tar.gz')),
                'Another update is pending. Reboot first.')
        require(shutil.disk_usage(path).free >= 1048576, 'Free 1 MiB on FLOPAOS.')
        payload = archive(secret, grow)
        require(expand.inspect_card() == card and volume(part) == boot, 'Card changed.')
        publish(path, payload)
    finally:
        if mounted:
            try:
                udisks('unmount', part)
            except (OSError, subprocess.SubprocessError):
                pass


def mark(value):
    MARK.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=MARK.parent, delete=False) as f:
        f.write(value.encode('ascii'))
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, MARK)


def previous():
    try:
        return MARK.read_text().split()
    except (OSError, UnicodeError):
        return []


def boot_id():
    return expand.read(Path('/proc/sys/kernel/random/boot_id'))
