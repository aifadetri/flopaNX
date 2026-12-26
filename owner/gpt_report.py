"""Read-only GPT diagnostics. Never stage updates or expose card identifiers."""
import hashlib
import os
from pathlib import Path
import re
import stat
import struct
import subprocess
import uuid
import zlib

if __package__:
    from . import expand
else:
    import nxexpand as expand

# Partition type codes, not per-card or per-partition identifiers.
TYPES = {uuid.UUID(k).bytes_le: name for k, name in (
    ('c12a7328-f81f-11d2-ba4b-00a0c93ec93b', 'EFI System'),
    ('ebd0a0a2-b9e5-4433-87c0-68b6b72699c7', 'MS basic data'),
    ('0fc63daf-8483-4772-8e79-3d69d8477de4', 'Linux FS'),
    ('e3c9e316-0b5c-4db8-817d-f92df00215ae', 'MS reserved'),
    ('48465300-0000-11aa-aa11-00306543ecac', 'Apple HFS+'),
    ('7c3457ef-0000-11aa-aa11-00306543ecac', 'Apple APFS'),
    ('426f6f74-0000-11aa-aa11-00306543ecac', 'Apple boot'),
    ('0657fd6d-a4ab-43c4-84e5-0933c84b4f4f', 'Linux swap'),
    ('de94bba4-06d1-4d40-a16a-bfd50179d6ac', 'Win recovery'),
)}


def _sectors(dev, skip, count, password):
    # No shell, output file, credential cache or arbitrary command. stdin is
    # consumed by sudo only. The block device is always the input to dd.
    cmd = ['/usr/bin/sudo', '-k', '-S', '-p', '', '--', '/usr/bin/dd',
           'if='+dev, 'iflag=fullblock,nofollow', 'bs=512', 'skip='+str(skip),
           'count='+str(count), 'status=none']
    result = subprocess.run(cmd, input=password, capture_output=True, timeout=16,
                            env={'PATH':'/usr/bin:/bin', 'LC_ALL':'C'})
    if result.returncode:
        if b'sudo:' in result.stderr or b'password' in result.stderr:
            raise ValueError('Check your sudo password and access.')
        raise ValueError('Cannot read microSD metadata.')
    expand.require(len(result.stdout) == count*512, 'Incomplete SD read.')
    return result.stdout


def scan(secret):
    expand.require(secret and secret.isprintable() and len(secret) <= 128,
                   'Enter the current sudo password.')
    card = expand.inspect_card()
    disk, size, target = card
    expand.require(re.fullmatch('mmcblk[0-9]+', disk.name), 'Unexpected SD device.')
    dev = '/dev/'+disk.name
    node = os.lstat(dev)
    expand.require(stat.S_ISBLK(node.st_mode) and node.st_rdev ==
                   os.makedev(*map(int,expand.read(disk/'dev').split(':'))),
                   'Unexpected SD device.')
    total = expand.START+target
    password = bytearray(secret+'\n','utf-8')
    try:
        front = _sectors(dev,0,34,password)
        tail = _sectors(dev,total-33,33,password)
    finally:
        password[:] = bytes(len(password))
    expand.require(card == expand.inspect_card(), 'SD changed. Try again.')
    return describe(front,tail,total,size)


def _header(header, table, last, backup):
    if header[:8] != expand.GPT_MAGIC:
        return 'absent', None
    rev, length, crc = struct.unpack_from('<III',header,8)
    if rev != 65536 or not 92 <= length <= 512:
        return 'format', None
    if zlib.crc32(header[:16]+bytes(4)+header[20:length]) != crc:
        return 'bad CRC', None
    here, other, low, high = struct.unpack_from('<4Q',header,24)
    start, count, stride, expected = struct.unpack_from('<QIII',header,72)
    if (here,other,start) != ((last,1,last-32) if backup else (1,last,2)):
        return 'bad LBA', None
    if count != 128 or stride != 128:
        return 'format', None
    if zlib.crc32(table) != expected:
        return 'bad table CRC', None
    if not 34 <= low <= high < last-32:
        return 'bad bounds', None
    return 'CRC OK', (low,high)


def _entries(table, bounds):
    low, high = bounds
    rows, ranges = [], []
    data = msr = False
    for i in range(128):
        entry = table[i*128:(i+1)*128]
        if not any(entry):
            continue
        kind, ident, start, end = struct.unpack_from('<16s16sQQ',entry)
        prefix = uuid.UUID(bytes_le=kind).hex[:8].upper()
        name = TYPES.get(kind,'Other '+prefix)
        issue = ''
        if not any(ident) or not any(kind) or not low <= start <= end <= high:
            issue = 'Invalid partition entry'
        elif start >= expand.START+expand.FACTORY:
            issue = 'Starts outside the stock image'
        elif any(start <= b and end >= a for a,b in ranges):
            issue = 'Overlapping entries'
        elif kind == expand.MS_RESERVED:
            if msr or end >= expand.START:
                issue = 'Unexpected MS reserved range'
            msr = True
        elif kind in expand.DATA_TYPES:
            if data:
                issue = 'Multiple data partitions'
            elif start >= expand.START:
                issue = 'Data starts past the boot partition'
            data = True
        else:
            issue = 'Unsupported type '+prefix
        ranges.append((start,end))
        sectors = end-start+1
        size = ('%.2f GiB' % (sectors/2097152) if sectors >= 2097152 else
                '%.1f MiB' % (sectors/2048) if sectors > 0 else '--')
        rows.append((i+1,name,start,end,size,issue))
    return rows


def describe(front,tail,total,size):
    expand.require(len(front)==34*512 and len(tail)==33*512, 'Incomplete SD read.')
    last = total-1
    mbr = front[:512]
    primary, p = _header(front[512:1024],front[1024:],last,False)
    backup, b = _header(tail[-512:],tail[:-512],last,True)
    source = 'Backup' if b else 'Primary' if p else 'GPT'
    rows = (_entries(tail[:-512],b) if b else
            _entries(front[1024:],p) if p else [])
    stock = hashlib.sha256(mbr).hexdigest() == expand.STOCK_MBR
    try:
        expand.check_mbr(mbr,size)
        layout = 'stock' if stock else 'custom'
    except ValueError:
        layout = 'other'
    # Match the actual recovery gate. Never call the expansion worker here.
    if primary != 'absent':
        message = 'Primary GPT present. Recovery blocked.'
    elif backup == 'absent':
        message = 'No GPT signatures found.'
    elif not stock or size != expand.FACTORY or total-size-expand.START < 33:
        message = 'Outside the stock recovery layout.'
    elif any(front[512:]):
        message = 'Primary GPT area in use.'
    else:
        try:
            expand.validate_tail(tail,last)
            message = 'Backup passed the GPT checks.'
        except ValueError as exc:
            message = str(exc)
            if b and message in ('Shared or unknown GPT layout. Stop.', 'Invalid GPT entry.',
                                  'Overlapping GPT entries.', 'GPT partition outside image. Stop.'):
                message = next(('#%d  %s' % (row[0],row[5]) for row in rows if row[5]),message)
    return dict(total=total, linux=size, mbr=layout, primary=primary, backup=backup, bounds=b or p,
                source=source, rows=rows, message=message)
