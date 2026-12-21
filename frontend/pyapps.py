"""User-owned local FlipCTL scripts. All launches go through the panel API."""
from pathlib import Path
import socket,os,tempfile
root=Path('/opt/flopa/home/user/Apps')
local=root/'Local'
sample=Path(__file__).with_name('sample.fap.py')
def folder():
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
