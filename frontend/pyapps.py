"""User-owned local FlipCTL scripts. All launches go through the panel API."""
from pathlib import Path
import socket,os,tempfile
root=Path('/opt/flopa/home/user/Apps')
local=root/'Local'
sample=Path(__file__).with_name('sample.fap.py')
def folder():
    if root.is_symlink():raise ValueError('Apps must be a regular folder')
    local.mkdir(mode=0o755,parents=True,exist_ok=True)
    if local.is_symlink() or root.is_symlink():raise ValueError('Apps/Local must be a regular folder.')
    return local
def validate(p):
    if p.name.startswith('.') or not p.name.endswith('.fap.py') or not p.name[:-7].strip():
        raise ValueError('Use a filename such as counter.fap.py.')
    if p.is_symlink():raise ValueError('Select a regular script.')
def save(p,code,original):
    validate(p)
    if p.parent!=folder():raise ValueError('Choose a file inside Apps/Local.')
    if original is not None:
        if p.read_bytes()!=original:raise ValueError('The file changed on disk. Reopen it before saving.')
        if original==code:return
    with tempfile.NamedTemporaryFile(dir=p.parent,prefix='.save-',delete=False) as t:
        temp=Path(t.name)
        t.write(code)
    try:
        if original is None:os.link(temp,p)
        else:os.replace(temp,p)
    finally:temp.unlink(missing_ok=True)
def run(path):
    validate(path)
    path=path.resolve(strict=True)
    if not path.is_relative_to(root):raise ValueError('Save the file inside the Flipper Apps folder.')
    if b'# /// flipctl' not in path.read_bytes()[:8192].splitlines():
        raise ValueError('Missing # /// flipctl header. See New for an example.')
    # The HTTP endpoint may have a stale in-memory list after a new file.
    # The native desktop hand-off rediscovers the scripts before launching.
    inside='/home/user/Apps/'+str(path.relative_to(root))
    if any(ch in inside for ch in ('\r','\n','\0')):raise ValueError('Invalid app name.')
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as conn:
        conn.settimeout(8)
        run_dir='.flopa-24' if os.getenv('FLOPANX_CTL')=='24' else '.flopa-run'
        conn.connect('/opt/flopa/home/user/'+run_dir+'/flipctl.sock')
        conn.sendall(('open '+inside+'\n').encode())
        reply=conn.makefile('rb').readline(4096).decode().strip()
    if not reply.startswith('ok '):raise ValueError(reply or 'FlipCTL did not reply.')
    return reply[3:]

# motion/pack.py pins and embeds the single-file release in the signed panel.
DROP_BUNDLE = b''  # @flopadrop

def install_drop():
    """Publish a complete file before discovery. Leave user copies untouched."""
    if not DROP_BUNDLE:
        raise ValueError('Missing flopaDrop bundle')
    if root.is_symlink() or local.is_symlink():
        raise ValueError('Apps/Local must be a regular folder.')
    directory = folder()
    for name in ('flopaDrop.fap.py', 'flopaDrop-nx.fap.py'):
        path = directory / name
        if not os.path.lexists(path):
            try:
                save(path, DROP_BUNDLE, None)
                return path
            except FileExistsError:
                pass
        if (not path.is_symlink() and path.is_file()
                and path.stat().st_size == len(DROP_BUNDLE)
                and path.read_bytes() == DROP_BUNDLE):
            return path
    raise ValueError('Both flopaDrop filenames are in use.')


STORE_BUNDLE = b''  # @flopastore
USB_BUNDLE = b''  # @usbanalyzer
STORE_020 = '2c7780e51474f13938637566cc263bc5b57809ef3f3c0b57b826784a9e7c0112'
STORE_010 = '9e322492c093697bf3725e63ecdd1a91c07dff4fe9860ecf6967e621078323e6'


def install_usb():
    if not USB_BUNDLE:
        raise ValueError('Missing USB Analyzer bundle')
    target = root/'USB'/'usb-analyzer.fap.py'
    if root.is_symlink() or target.parent.is_symlink():
        raise ValueError('Apps/USB must be a regular folder')
    target.parent.mkdir(parents=True, mode=0o755, exist_ok=True)
    if os.path.lexists(target):
        return  # Keep catalog updates and user edits.
    publish(target, USB_BUNDLE)


def publish(target, data, replace=False):
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as out:
        tmp = Path(out.name)
        try:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
            out.close()
            if replace:
                os.replace(tmp, target)
            else:
                os.link(tmp, target)
        finally:
            tmp.unlink(missing_ok=True)


def install_store():
    """Consolidate released copies without downgrading an in-app update."""
    import hashlib
    if not STORE_BUNDLE:
        raise ValueError('Missing FlopaStore bundle')
    target = folder()/'FlopaStore.fap.py'
    current = hashlib.sha256(STORE_BUNDLE).hexdigest()
    known = {STORE_010, current}

    def identify(path):
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 1024*1024:
            return None
        return hashlib.sha256(path.read_bytes()).hexdigest()

    if not os.path.lexists(target):
        publish(target, STORE_BUNDLE)
    elif identify(target) in (STORE_010, STORE_020):
        publish(target, STORE_BUNDLE, replace=True)
    elif identify(target) != current:
        # Never destroy a local edit or overwrite a future self-update.
        return
    # Only remove exact matches, after the canonical copy is in place.
    for directory in root.iterdir():
        if directory.is_symlink() or not directory.is_dir():
            continue
        for other in directory.glob('*.fap.py'):
            if other != target and 'flopastore' in other.name.lower() and identify(other) in known:
                other.unlink()
