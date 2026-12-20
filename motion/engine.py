# The switchroot image stores the Flipper guest in /opt/flopa. Keep its system
# partition read-only and use separate runtime paths for the two panel servers.
def start24(engine):
    from pathlib import Path
    import os,subprocess
    host=Path('/opt/flopa')
    home=host/'home/user'
    run=home/'.flopa-24'
    run.mkdir(mode=0o700,exist_ok=True)
    # Recreate the local radio alias without accessing systemd's private directory.
    radio=runtime/'radio'
    radio.mkdir(mode=0o700,exist_ok=True)
    for old in radio.iterdir():
        if old.is_symlink():old.unlink()
    usb=Path('/sys/bus/usb/devices')
    if usb.is_dir():
        for path in usb.iterdir():
            if path.name!='2-1.1' and path.is_symlink():
                (radio/path.name).symlink_to(os.readlink(path))
    candidates=[p for p in Path('/sys/class/net').iterdir() if (p/'device').exists()
                and ((p/'wireless').exists() or (p/'phy80211').exists())
                and not p.name.startswith(('p2p','ap','mon'))]
    if candidates:
        iface=min(candidates,key=lambda p:((p/'device/driver').resolve().name!='brcmfmac',p.name!='wlan0',p.name))
        (radio/'2-1.1').symlink_to(iface/'device')
    label=runtime/'profile.txt'
    label.write_text('1 0 0:1 /@Desktop / rw - ext4 /dev/root rw\n')
    env=dict(PATH='/usr/local/bin:/usr/bin:/bin:/usr/games',LANG='C.UTF-8',HOME='/home/user',
             USER='user',XDG_RUNTIME_DIR='/home/user/.flopa-24',WLR_RENDERER='pixman',
             LIBGL_ALWAYS_SOFTWARE='1',SDL_AUDIODRIVER='dummy',SDL_RENDER_DRIVER='software',
             SDL_VIDEO_EGL_DRIVER='/opt/flipper-web/mesa/lib/libEGL.so.1',
             SDL_VIDEO_GL_DRIVER='/opt/flipper-web/mesa/lib/libGLESv2.so.2',
             LD_LIBRARY_PATH='/opt/flipper-web/mesa/lib',LD_PRELOAD='/run/profile.so')
    cmd=['/usr/bin/bwrap','--die-with-parent','--unshare-pid','--unshare-ipc',
         '--ro-bind',str(host),'/','--proc','/proc','--dev','/dev','--tmpfs','/dev/shm',
         '--ro-bind','/sys','/sys','--tmpfs','/tmp','--tmpfs','/run','--bind',str(home),'/home/user',
         '--ro-bind',str(engine/'flipctl'),'/usr/bin/flipctl',
         '--ro-bind',str(runtime/'profile.so'),'/run/profile.so',
         '--ro-bind',str(label),'/run/flopalab-mountinfo',
         '--chdir','/home/user','--clearenv']
    if usb.is_dir():cmd.extend(['--ro-bind',str(radio),str(usb)])
    for k,v in env.items():cmd.extend(['--setenv',k,v])
    cmd+=['/usr/bin/flipctl','--headless','--remote','127.0.0.1:8898','--assets','/usr/share/flipctl/assets/remote']
    return subprocess.Popen(cmd)

# These digests are part of the signed panel. Never launch an unchecked download.
import base64,gzip,hashlib,urllib.request,io,tempfile,zlib
GZIP_SHA='f3d1254bc3970179ee916e9031b96cc12f3af41ee3b3d46414b755cf9c064f28'
BIN_SHA='e71048f42c55963a38f2db53c0f06e6daf217872cdfa6a30355be527ff2ff7ba'
BINARY='https://github.com/aifadetri/flopaNX/releases/download/v0.8/flipctl-24.arm64.gz'
runtime=Path(__file__).parent
cache24=Path.home()/'.local/share/flopanx-updates/flipctl-24'
backend=None
port=8899
engine_status='Checking FlipCTL'
engine_percent=0
engine_done=False
engine_issue=False
abandon=threading.Event()

def verified(raw,sha):
    if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError('Bad FlipCTL digest')
    return raw

def provision():
    global engine_status,engine_percent
    path=cache24/'flipctl'
    if path.is_file() and path.stat().st_size==13443040:
        try:
            verified(path.read_bytes(),BIN_SHA)
            return
        except ValueError:pass
    engine_status='Downloading FlipCTL 24'
    data=bytearray()
    end=now()+120
    with urllib.request.urlopen(BINARY,timeout=12) as res:
        if res.status!=200 or not res.url.startswith('https://'):raise ValueError('Release unavailable')
        while True:
            if now()>end or abandon.is_set():raise TimeoutError()
            chunk=res.read(65536)
            if not chunk:break
            data.extend(chunk)
            if len(data)>6241508:raise ValueError('Unexpected release length')
            engine_percent=len(data)*100//6241508
    engine_status='Verifying FlipCTL'
    raw=verified(gzip.decompress(verified(data,GZIP_SHA)),BIN_SHA)
    cache24.mkdir(mode=0o700,parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=cache24,delete=False) as out:
        tmp=Path(out.name)
        try:
            out.write(raw)
            out.flush()
            os.fchmod(out.fileno(),0o700)
            os.fsync(out.fileno())
            os.replace(tmp,path)
        finally:tmp.unlink(missing_ok=True)

def prepare24():
    global port,backend,engine_done,engine_status,engine_issue,engine_percent
    engine_done=engine_issue=False
    abandon.clear()
    try:
        provision()
        if abandon.is_set():raise InterruptedError()
        engine_status='Starting FlipCTL 24'
        engine_percent=100
        wifi.engine24=cache24/'flipctl'
        backend=start24(cache24)
        end=now()+12
        while backend.poll() is None and now()<end and not abandon.is_set():
            c=HTTPConnection('127.0.0.1',8898,timeout=1.5)
            try:
                c.request('GET','/stream')
                res=c.getresponse()
                if res.status!=200:raise ValueError('No stream')
                while now()<end:
                    x,y,w,h=struct.unpack('<HHHH',res.read(8))
                    if (w,h)==(256,144) and len(res.read(w*h))==w*h:
                        port=8898
                        os.environ['FLOPANX_CTL']='24'
                        engine_status='FlipCTL 24'
                        print('flopaNX: verified FlipCTL 24 ready',flush=True)
                        return
                    if w*h>36864:raise ValueError('Invalid frame')
                    res.read(w*h)
            except (OSError,HTTPException,struct.error):time.sleep(.12)
            finally:c.close()
        raise RuntimeError('No FlipCTL 24 display')
    except Exception as exc:
        if backend and backend.poll() is None:backend.terminate()
        engine_status='Offline  /  using 862'
        engine_issue=True
        print('flopaNX 24 fallback:',repr(exc),flush=True)
    finally:
        engine_done=True
        wake()
