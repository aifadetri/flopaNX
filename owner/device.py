"""Local console setup. The only write to the boot volume is a one-shot Switchroot update."""
import ctypes
import errno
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
import time

if __package__:
    from . import expand, setup as kit, gpt_report
else:
    import nxexpand as expand
    import nxgpt as gpt_report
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


def archive(secret, grow, repair=False):
    require(secret or grow, 'Select an action.')
    require(not repair or grow, 'GPT recovery requires storage expansion.')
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
            unit = EXPANSION
            if repair:
                unit = unit.replace(b'/flopanx-expand\nUMask', b'/flopanx-expand --repair-backup-gpt\nUMask')
            add(str(expand.UNIT)[1:], 0o644, unit)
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
    result = subprocess.run(['/usr/bin/udisksctl', action, '--no-user-interaction',
                             '-b', '/dev/'+part.name], timeout=30, capture_output=True,
                            env=dict(os.environ, LC_ALL='C'))
    if action == 'mount' and result.returncode:
        if volume(part) is not None:
            return False  # mounted concurrently by the desktop
        err = result.stderr.lower()
        if b'notauthorized' in err or b'not authorized' in err:
            raise ValueError('FAT1  UDisks denied mount. Use local login.')
        if b'busy' in err:
            raise ValueError('FAT1  FLOPAOS is busy. Retry setup.')
        raise ValueError('FAT1  FLOPAOS mount failed (%d).' % result.returncode)
    return result.returncode == 0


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
            if libc.renameat2(-100, bytes(path), -100, bytes(dest), 1):
                code = ctypes.get_errno()
                raise ValueError('FAT3  Cannot queue update: '+errno.errorcode.get(code,str(code)))
            os.sync()
            require(dest.read_bytes() == body, 'FAT4  Update read-back failed.')
        finally:
            path.unlink(missing_ok=True)


def stage(secret, grow, expected, repair=False):
    card = expand.inspect_card()
    require(card == expected, 'Card changed. Reopen Setup.')
    disk, size, target = card
    require(not repair or (grow and size == expand.FACTORY and target > size and
            gpt_candidate()), 'GPT request changed. Reopen setup.')
    if grow:
        expand.capacity_ok()
        require(size in (expand.FACTORY, target), 'Custom partition length.')
    require(not secret or not enrolled(), 'Already enrolled. Use Terminal > Admin.')
    part = disk/(disk.name+'p1')
    mounted = volume(part) is None and udisks('mount', part)
    try:
        boot = volume(part)
        for _ in range(20):
            if boot is not None:
                break
            time.sleep(.1)
            boot = volume(part)
        require(boot is not None, 'FAT1  FLOPAOS is unavailable.')
        require(not (boot/'emuMMC').exists(), 'Shared emuMMC cards are unsupported.')
        path = boot/'switchroot/ubuntu-noble'
        require(path.is_dir() and path.resolve() == path and
                path.stat().st_dev == boot.stat().st_dev, 'FAT2  Check the FLOPAOS boot folder.')
        require(os.access(path, os.W_OK), 'FAT2  Boot folder is not writable.')
        require(hashlib.sha256((path/'initramfs').read_bytes()).hexdigest() == kit.INIT,
                'Expected the original 0.7 boot files.')
        for name in ('update.tar.gz', '.reinit', '.cleanup', 'modules.tar.gz'):
            require(not (path/name).exists(), 'FAT2  Pending '+name+'. Reboot first.')
        require(shutil.disk_usage(path).free >= 1048576, 'Free 1 MiB on FLOPAOS.')
        payload = archive(secret, grow, repair)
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


def last_report():
    try:
        return expand.read(expand.REPORT)[:80]
    except (OSError, UnicodeError):
        return ''


def gpt_candidate():
    # 0.18.1 did not distinguish primary and secondary signatures.
    # This is only a UI hint. The boot job must verify the live disk again.
    return ' '.join(last_report().split()) in (
        'SD1 GPT signature detected.', 'SD1 GPT backup found. Reopen setup.')


def setup_status():
    prev = previous()
    if len(prev) == 4 and prev[0] == 'pending':
        if prev[1] == boot_id():
            return 'Queued. Restart into flopaNX.'
        if prev[3] == '1':
            return last_report() or 'No boot report. Check Switchroot update.'
        return 'Password setup requested'
    if prev[:1] == ['error']:
        return ' '.join(prev[1:])[:80]
    return last_report() or 'No pending request'
