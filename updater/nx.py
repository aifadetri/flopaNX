"""Common verification and storage for the unprivileged flopaNX launcher and UI."""
from pathlib import Path
import hashlib, json, os, re, tempfile, time, urllib.request, zlib
from cryptography.hazmat.primitives.serialization import load_pem_public_key

ROOT = Path(__file__).resolve().parent
STOCK = ROOT/'bundles'
CACHE = Path.home()/'.local/share/flopanx-updates'
BASE = 'https://github.com/aifadetri/flopaNX/releases/'
KEY = load_pem_public_key((ROOT/'release.pem').read_bytes())
MAX = 2*1024*1024
ALLOWED = {'panel.py','desktop.py','editor.py','pointer.py','terminal.py','pyapps.py','wifi.py','sample.fap.py'}
DEFAULT = '0.7'

def require(test):
    if not test: raise ValueError('Invalid flopaNX update')

def version(v):
    require(isinstance(v,str) and re.fullmatch(r'[0-9]{1,4}(?:\.[0-9]{1,4}){1,2}',v))
    return v

def atomic(path, data):
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as out:
        try:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
            os.replace(out.name,path)
            fd=os.open(path.parent,os.O_DIRECTORY)
            try: os.fsync(fd)
            finally: os.close(fd)
        finally: Path(out.name).unlink(missing_ok=True)

def unpack(raw, kind):
    require(64<len(raw)<=MAX)
    KEY.verify(raw[:64],raw[64:])
    z=zlib.decompressobj()
    decoded=z.decompress(raw[64:],MAX*4)
    require(z.eof and not z.unused_data)
    obj=json.loads(decoded)
    require(obj['format']=='flopanx-v1-'+kind)
    return obj

def catalog(raw):
    entries=unpack(raw,'index')['versions']
    require(0<len(entries)<=512)
    for v,item in entries.items():
        version(v)
        version(item['tag'])
        require(re.fullmatch('[a-f0-9]{64}',item['sha256']) and len(item['title'])<70)
    return entries

def filename(v):
    return 'flopanx-'+version(v)+'.nx'

def files(raw,v,item=None):
    if item: require(hashlib.sha256(raw).hexdigest()==item['sha256'])
    obj=unpack(raw,'panel')
    require(version(obj['version'])==version(v))
    sources=obj['files']
    require('panel.py' in sources and set(sources)<=ALLOWED)
    for name,src in sources.items():
        require(isinstance(src,str))
        compile(src,name,'exec')
    return sources

def local(v, item=None):
    for base in (CACHE,STOCK):
        try:return files((base/filename(v)).read_bytes(),v,item)
        except Exception:continue
    raise ValueError('No verified copy of '+v)

def index():
    result=catalog((STOCK/'catalog.nx').read_bytes())
    try: result.update(catalog((CACHE/'catalog.nx').read_bytes()))
    except Exception:pass
    return result

def fetch(path,progress):
    req=urllib.request.Request(BASE+path,headers={'User-Agent':'flopaNX-OTA/1'})
    end=time.monotonic()+35
    with urllib.request.urlopen(req,timeout=9) as r:
        require(r.status==200 and r.url.startswith('https://'))
        size=int(r.headers.get('Content-Length',0))
        require(0<=size<=MAX)
        data=bytearray()
        while True:
            if time.monotonic()>end:raise TimeoutError()
            chunk=r.read(16384)
            if not chunk:break
            data.extend(chunk)
            require(len(data)<=MAX)
            progress(len(data),size)
        require(not size or len(data)==size)
        return bytes(data)

def refresh(progress):
    raw=fetch('latest/download/catalog.nx',progress)
    catalog(raw)
    atomic(CACHE/'catalog.nx',raw)
    return index()

def stage(v,item,online,progress):
    name=filename(v)
    if online:
        raw=fetch('download/v'+version(item['tag'])+'/'+name,progress)
        files(raw,v,item)
        atomic(CACHE/name,raw)
    else:
        local(v,item)
    atomic(CACHE/'pending',v.encode())
    print('flopaNX staged',v,flush=True)
