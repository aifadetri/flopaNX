"""One-shot expansion for the stock flopaNX 0.7 microSD only.

The panel also uses inspect_card() without disk access. At boot independently
identify the running root and validate both on-disk and kernel geometry.
"""
import ctypes as C
import fcntl
import hashlib
import os
from pathlib import Path
import re
import struct
import subprocess
import time
import tempfile
import uuid
import zlib

START = 2105344
FACTORY = 25944064
STATUS = Path('/var/lib/flopanx-expansion')
REPORT = STATUS.with_name('flopanx-expansion.log')
HELPER = Path('/usr/local/sbin/flopanx-expand')
UNIT = Path('/etc/systemd/system/flopanx-expand.service')
LINK = UNIT.parent / 'multi-user.target.wants' / UNIT.name
GPT_BACKUP = STATUS.with_name('flopanx-gpt.before')
GPT_MAGIC = b'EFI PART'
GPT_SECTORS = 33  # 128 entries of 128 bytes and one backup header
STOCK_MBR = '25c17d13fe1a10fe3db9a269f88aa586b1422a006db446bf6e0c4b4b67921cbc'
DATA_TYPES = {uuid.UUID(g).bytes_le for g in (
    'ebd0a0a2-b9e5-4433-87c0-68b6b72699c7',  # Microsoft basic data
    '0fc63daf-8483-4772-8e79-3d69d8477de4',  # Linux filesystem
)}
MS_RESERVED = uuid.UUID('e3c9e316-0b5c-4db8-817d-f92df00215ae').bytes_le


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return path.read_text().strip()


def inspect_card():
    dev = os.stat('/').st_dev
    root = Path('/sys/dev/block/%d:%d' % (os.major(dev), os.minor(dev))).resolve(strict=True)
    disk = root.parent
    require(re.fullmatch(r'mmcblk[0-9]+', disk.name) and root.name == disk.name+'p2'
            and read(disk/'device/type') == 'SD', 'Boot from a flopaNX microSD.')
    boot = disk / (disk.name+'p1')
    require(set(p.parent for p in disk.glob('*/partition')) == {root, boot},
            'This card has a custom partition layout.')
    require(read(disk/'ro') == read(root/'ro') == read(boot/'ro') == '0',
            'The microSD is read-only.')
    require(read(disk/'queue/logical_block_size') == '512'
            and int(read(boot/'start')) == 8192 and int(read(boot/'size')) == 2097152
            and int(read(root/'start')) == START, 'Expected the original flopaNX layout.')
    size, total = int(read(root/'size')), int(read(disk/'size'))
    require(START + FACTORY <= START + size <= total <= 0xffffffff,
            'Unsupported microSD capacity.')
    return disk, size, total - START


def check_mbr(mbr, size):
    require(len(mbr) == 512 and mbr[440:446] == bytes.fromhex('fab001160000')
            and mbr[478:] == bytes(32)+b'\x55\xaa', 'Unexpected MBR.')
    for off, kind, start, length in [(446, 12, 8192, 2097152), (462, 131, START, size)]:
        require(mbr[off] == 0 and mbr[off+4] == kind and
                struct.unpack_from('<II', mbr, off+8) == (start, length),
                'Unexpected partition entry.')


def geometry(size, target, blocks):
    require(FACTORY <= size <= target <= 0xffffffff - START and
            size in (FACTORY, target), 'Custom partition length.')
    require(FACTORY//8 <= blocks <= size//8, 'Unexpected filesystem size.')
    return size < target, blocks < target//8


def exact_read(fd, length, offset):
    data = os.pread(fd, length, offset)
    require(len(data) == length, 'Short SD read. Check the card.')
    return data


def validate_tail(tail, last):
    # UEFI 2.x, conventional 512-byte sectors. Never use an offset or length
    # from untrusted metadata to issue a disk read or write.
    require(len(tail) == GPT_SECTORS*512, 'GPT truncated. No repair.')
    table, h = tail[:-512], tail[-512:]
    magic, revision, length, crc, reserved, here, other, low, high, guid, entries, count, stride, table_crc = (
        struct.unpack_from('<8sIIIIQQQQ16sQIII', h))
    require(magic == GPT_MAGIC and revision == 0x10000 and length == 92 and
            reserved == 0 and not any(h[92:]) and any(guid), 'Unsupported GPT header.')
    require(zlib.crc32(h[:16]+bytes(4)+h[20:92]) == crc, 'GPT header CRC mismatch.')
    require(here == last and other == 1 and entries == last-32 and
            count == stride == 128 and 34 <= low < START and low <= high < entries,
            'GPT geometry is ambiguous.')
    require(zlib.crc32(table) == table_crc, 'GPT table CRC mismatch.')
    # Only an empty table or a former data volume starting in the part
    # overwritten by the stock image is eligible. Reject surviving volumes.
    data = reserved_part = False
    ranges = []
    for pos in range(0, len(table), 128):
        entry = table[pos:pos+128]
        if not any(entry):
            continue
        kind, ident, start, end = struct.unpack_from('<16s16sQQ', entry)
        require(any(ident) and low <= start <= end <= high, 'Invalid GPT entry.')
        require(start < START+FACTORY, 'GPT partition outside image. Stop.')
        require(all(end < a or start > b for a,b in ranges), 'Overlapping GPT entries.')
        ranges.append((start,end))
        if kind == MS_RESERVED and not reserved_part and end < START:
            reserved_part = True
        elif kind in DATA_TYPES and not data and start < START:
            data = True
        else:
            raise ValueError('Shared or unknown GPT layout. Stop.')


def inspect_gpt(fd, old, size, target, consent):
    last = START+target-1
    require(exact_read(fd,8,512) != GPT_MAGIC, 'Primary GPT present. No repair.')
    if exact_read(fd,8,last*512) != GPT_MAGIC:
        require(not consent, 'GPT no longer present. Review card.')
        return None
    require(size == FACTORY and target-size >= GPT_SECTORS and
            hashlib.sha256(old).hexdigest() == STOCK_MBR, 'Expected original 0.7 MBR.')
    require(not any(exact_read(fd,33*512,512)), 'Primary GPT area in use. Stop.')
    tail = exact_read(fd,GPT_SECTORS*512,(last-32)*512)
    validate_tail(tail,last)
    require(consent, 'GPT backup found. Reopen setup.')
    return tail


def save_metadata(path, data):
    if not path.exists():
        with path.open('xb') as saved:
            os.fchmod(saved.fileno(),0o600)
            saved.write(data)
            saved.flush()
            os.fsync(saved.fileno())
        directory = os.open(path.parent,os.O_DIRECTORY | os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    require(path.read_bytes() == data, 'Backup mismatch. Stop.')


def clear_backup_magic(fd, target, tail):
    last = START+target-1
    offset = (last-32)*512
    require(exact_read(fd,len(tail),offset) == tail, 'GPT changed. Stop.')
    require(os.pwrite(fd,bytes(8),last*512) == 8, 'Short GPT write. Stop.')
    os.fsync(fd)
    require(exact_read(fd,len(tail),offset) == tail[:-512]+bytes(8)+tail[-504:],
            'GPT read-back failed. Stop.')


def capacity_ok():
    for path in Path('/sys/class/power_supply').glob('*'):
        if ('joy' in path.name.lower() or path.name.startswith('hid-') or
                ((path/'scope').exists() and read(path/'scope') == 'Device')):
            continue
        if (path/'type').exists() and read(path/'type') == 'Battery' and (path/'capacity').exists():
            require(int(read(path/'capacity')) >= 40, 'Charge to 40% before expanding.')


def report(message):
    # Only controlled stage names and numeric codes, never subprocess output.
    with tempfile.NamedTemporaryFile(dir=REPORT.parent, delete=False) as tmp:
        tmp.write(message.encode('ascii'))
        tmp.flush()
        os.fchmod(tmp.fileno(), 0o644)
        os.fsync(tmp.fileno())
    os.replace(tmp.name, REPORT)


def lock_card(fd):
    for attempt in range(41):
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return
        except BlockingIOError:
            if attempt == 40:
                raise ValueError('SD busy for 10s. Retry setup.')
            time.sleep(.25)


class NeedBoot(Exception):
    """Partition verified on disk, kernel still exposes the old size."""


def refresh_partition(dev, disk, size, target):
    if inspect_card() == (disk, target, target):
        return
    require(inspect_card() == (disk, size, target), 'SD geometry changed.')
    subprocess.run(['/usr/bin/resizepart', dev, '2', str(target)], check=False)
    for _ in range(12):
        current = inspect_card()
        if current == (disk, target, target):
            return
        require(current == (disk, size, target), 'SD geometry changed.')
        time.sleep(.25)
    raise NeedBoot


def resize_label(device, size, target):
    # libfdisk uses zero-based partition indices. Do not recreate the table.
    lib = C.CDLL('libfdisk.so.1')
    ptr, idx = C.c_void_p, C.c_size_t(1)

    def call(name, result, *args):
        fn = getattr(lib, 'fdisk_'+name)
        fn.restype = result
        return fn(*args)

    def ok(name, *args):
        require(call(name, C.c_int, *args) == 0, 'libfdisk '+name+' failed.')

    ctx = ptr(call('new_context', ptr))
    require(ctx, 'No fdisk context.')
    part = ptr()
    try:
        ok('disable_dialogs', ctx, 1)
        ok('assign_device', ctx, os.fsencode(device), 0)
        ok('get_partition', ctx, idx, C.byref(part))
        require(call('partition_get_start', C.c_uint64, part) == START and
                call('partition_get_size', C.c_uint64, part) == size, 'Partition changed.')
        ok('partition_set_size', part, C.c_uint64(target))
        ok('partition_size_explicit', part, 1)
        ok('set_partition', ctx, idx, part)
        ok('write_disklabel', ctx)
        ok('deassign_device', ctx, 0)
    finally:
        if part:
            call('unref_partition', None, part)
        call('unref_context', None, ctx)


def filesystem_blocks(root):
    with open(root, 'rb', buffering=0) as f:
        sb = os.pread(f.fileno(), 1024, 1024)
    require(sb[56:58] == b'\x53\xef' and int.from_bytes(sb[24:28], 'little') == 2
            and sb[104:120].hex() == '38058ee0b8d946d5aa2b4e26053d7581'
            and not (int.from_bytes(sb[58:60], 'little') & 2), 'Unexpected ext4 superblock.')
    return int.from_bytes(sb[4:8], 'little') + (int.from_bytes(sb[336:340], 'little') << 32)


def expand(resume=False, repair=False):
    require(os.geteuid() == 0 and Path('/usr/local/share/flopanx/release.pem').is_file(),
            'Expected flopaNX.')
    disk, size, target = inspect_card()
    if resume:
        require(size == target, 'Kernel still reports old SD size.')
    dev = '/dev/'+disk.name
    root = dev+'p2'
    require(os.stat(root).st_rdev == os.stat('/').st_dev, 'Root device changed.')
    require(os.access('/usr/sbin/resize2fs', os.X_OK) and
            (size == target or os.access('/usr/bin/resizepart', os.X_OK)),
            'Missing storage tools.')
    capacity_ok()
    with open(dev, 'r+b' if repair and not resume else 'rb', buffering=0) as f:
        fd = f.fileno()
        lock_card(fd)
        require(os.fstat(fd).st_rdev == os.makedev(*map(int,read(disk/'dev').split(':'))),
                'Unexpected SD device.')
        old = exact_read(fd,512,0)
        check_mbr(old, size)
        require(os.pread(fd, 11, 8192*512+71) == b'FLOPAOS    ', 'Unexpected boot volume.')
        label, fs = geometry(size, target, filesystem_blocks(root))
        tail = inspect_gpt(fd, old, size, target, repair and not resume)
        if label:
            report('SD2  Backing up MBR')
            backup = STATUS.with_name('flopanx-mbr.before')
            save_metadata(backup,old)
            if tail is not None:
                save_metadata(GPT_BACKUP,tail)
            os.sync()
            capacity_ok()
            require(inspect_card() == (disk, size, target) and exact_read(fd,512,0) == old and
                    inspect_gpt(fd,old,size,target,repair) == tail,
                    'Card changed.')
            if tail is not None:
                report('SD2  Clearing old backup GPT signature')
                clear_backup_magic(fd,target,tail)
            report('SD3  Growing Linux partition')
            resize_label(dev, size, target)
            new = os.pread(fd, 512, 0)
            check_mbr(new, target)
            require(old[:462] == new[:462], 'Boot partition changed.')
            os.sync()
            report('SD4  Refreshing kernel partition size')
            refresh_partition(dev, disk, size, target)
        require(inspect_card() == (disk, target, target), 'Restart and retry expansion.')
        if fs:
            report('SD5  Growing ext4')
            subprocess.run(['/usr/sbin/resize2fs', root], check=True)
            os.sync()
        require(filesystem_blocks(root) == target//8, 'Filesystem expansion incomplete.')


def run_once(repair=False):
    keep = False
    try:
        resume = STATUS.exists() and read(STATUS) == 'resume'
        STATUS.write_text('pending')
        report('SD1  Checking microSD')
        if repair and not resume:
            expand(repair=True)
        else:
            expand(resume)
        STATUS.unlink(missing_ok=True)
        report('SD6  Partition and ext4 verified')
        print('flopaNX storage verified')
    except NeedBoot:
        # Keep the unit for exactly one filesystem-only boot. No second MBR write.
        STATUS.write_text('resume')
        report('SD4  Restart once more to finish ext4')
        os.sync()
        keep = True
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        if isinstance(exc, ValueError):
            reason = str(exc)
        elif isinstance(exc, subprocess.CalledProcessError):
            reason = Path(exc.cmd[0]).name+' exit '+str(exc.returncode)
        else:
            reason = 'I/O error '+str(getattr(exc,'errno',None))
        stage = read(REPORT).split()[0] if REPORT.exists() else 'SD1'
        report(stage+'  '+reason)
        raise
    finally:
        if not keep:
            for path in (LINK, UNIT, HELPER):
                path.unlink(missing_ok=True)


if __name__ == '__main__':
    import sys
    os.umask(0o077)
    run_once(repair=sys.argv[1:] == ['--repair-backup-gpt'])
