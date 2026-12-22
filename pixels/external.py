"""External Display worker. Run as the panel user on a separate local X server."""
import asyncio
import contextlib
import ctypes as C
import datetime
import ipaddress
import json
import os
import secrets
import signal
import socket
import ssl
import subprocess
import sys
import tempfile
import time
from http import HTTPStatus
from pathlib import Path

BASE=Path(__file__).resolve().parent
PORT=8443
WIDTH,HEIGHT=1280,720


def network():
    # Bind only to a connected Wi-Fi address, never to all interfaces.
    raw=subprocess.check_output(['ip','-j','-4','addr','show','up'],timeout=3)
    for dev in json.loads(raw):
        path=Path('/sys/class/net')/dev['ifname']
        if not ((path/'wireless').exists() or (path/'phy80211').exists()):continue
        for a in dev['addr_info']:
            if a['scope']=='global' and a['prefixlen']>=8:
                return ipaddress.ip_interface(f"{a['local']}/{a['prefixlen']}")
    raise RuntimeError('Connect to Wi-Fi first')


def certificate(work,ip):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes,serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    name=x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME,'flopaNX External Display')])
    key=ec.generate_private_key(ec.SECP256R1())
    now=datetime.datetime.now(datetime.timezone.utc)
    cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name)
          .public_key(key.public_key()).serial_number(x509.random_serial_number())
          .not_valid_before(now-datetime.timedelta(days=1)).not_valid_after(now+datetime.timedelta(days=2))
          .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ip)]),False).sign(key,hashes.SHA256()))
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version=ssl.TLSVersion.TLSv1_2
    pem=work/'session.pem'
    pem.write_bytes(cert.public_bytes(serialization.Encoding.PEM)+key.private_bytes(
        serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
    ctx.load_cert_chain(pem)
    pem.unlink()
    return ctx,cert.fingerprint(hashes.SHA256()).hex().upper()


def keysym(key):
    keys={'Enter':'Return','Space':'space','Tab':'Tab','Escape':'Escape','Backspace':'BackSpace',
          'ControlLeft':'Control_L','ControlRight':'Control_R','ShiftLeft':'Shift_L','ShiftRight':'Shift_R',
          'AltLeft':'Alt_L','AltRight':'Alt_R','MetaLeft':'Super_L','MetaRight':'Super_R',
          'Backquote':'grave','Minus':'minus','Equal':'equal','BracketLeft':'bracketleft',
          'BracketRight':'bracketright','Backslash':'backslash','Semicolon':'semicolon','Quote':'apostrophe',
          'Comma':'comma','Period':'period','Slash':'slash','PageUp':'Prior','PageDown':'Next',
          'NumpadEnter':'KP_Enter'}
    if key in keys:return keys[key]
    if key in ('Home','End','Insert','Delete','CapsLock') or key in ('F'+str(i) for i in range(1,13)):return key
    if key in ('ArrowUp','ArrowDown','ArrowLeft','ArrowRight'):return key[5:]
    if key.startswith('Key') and len(key)==4 and 'A'<=key[-1]<='Z':return key[-1].lower()
    if key.startswith('Digit') and len(key)==6 and key[-1] in '0123456789':return key[-1]


class Screen:
    """Input and pixels are confined to the new X display."""
    def __init__(self):
        from pointer import bind
        from PIL import Image
        self.image=Image
        p,i,l=C.c_void_p,C.c_int,C.c_ulong
        x=C.CDLL('libX11.so.6')
        xt=C.CDLL('libXtst.so.6')
        self.d=bind(x,'XOpenDisplay',p,C.c_char_p)(os.environ['DISPLAY'].encode())
        if not self.d:raise RuntimeError('X display unavailable')
        self.win=bind(x,'XDefaultRootWindow',l,p)(self.d)
        self.grab=bind(x,'XGetImage',p,p,l,i,i,C.c_uint,C.c_uint,l,i)
        self.destroy=bind(x,'XDestroyImage',i,p)
        self.close_display=bind(x,'XCloseDisplay',i,p)
        self.move=bind(xt,'XTestFakeMotionEvent',i,p,i,i,i,l)
        self.button=bind(xt,'XTestFakeButtonEvent',i,p,C.c_uint,i,l)
        self.key=bind(xt,'XTestFakeKeyEvent',i,p,C.c_uint,i,l)
        self.code=bind(x,'XKeysymToKeycode',C.c_ubyte,p,l)
        self.sym=bind(x,'XStringToKeysym',l,C.c_char_p)
        self.flush=bind(x,'XFlush',i,p)
        self.down=set()
        self.buttons=set()

    def frame(self):
        import io
        image=self.grab(self.d,self.win,0,0,WIDTH,HEIGHT,0xffffffff,2)
        if not image:raise RuntimeError('Display read failed')
        try:
            # XImage data is the first pointer after four int fields.
            pixels=C.string_at(C.c_void_p.from_address(image+16).value,WIDTH*HEIGHT*4)
        finally:self.destroy(image)
        buf=io.BytesIO()
        self.image.frombytes('RGB',(WIDTH,HEIGHT),pixels,'raw','BGRX').save(buf,'JPEG',quality=78)
        return buf.getvalue()

    def input(self,event):
        d=self.d
        match event:
            case ['move',int(x),int(y)]:
                self.move(d,0,min(WIDTH-1,max(0,x)),min(HEIGHT-1,max(0,y)),0)
            case ['btn',int(b),bool(pressed)] if 1<=b<=3:
                self.button(d,b,pressed,0)
                (self.buttons.add if pressed else self.buttons.discard)(b)
            case ['scroll',int(b)] if b in (4,5):
                self.button(d,b,1,0)
                self.button(d,b,0,0)
            case ['key',str(name),bool(pressed)]:
                sym=keysym(name)
                if not sym:return
                k=self.code(d,self.sym(sym.encode()))
                if not k:return
                self.key(d,k,pressed,0)
                (self.down.add if pressed else self.down.discard)(k)
            case ['blur']:
                for k in self.down:self.key(d,k,0,0)
                for b in self.buttons:self.button(d,b,0,0)
                self.buttons.clear()
                self.down.clear()
            case _:return
        self.flush(d)


async def finish(proc):
    if proc and proc.returncode is None:
        with contextlib.suppress(ProcessLookupError):proc.terminate()
        try:await asyncio.wait_for(proc.wait(),2)
        except asyncio.TimeoutError:
            with contextlib.suppress(ProcessLookupError):proc.kill()
            await proc.wait()


@contextlib.asynccontextmanager
async def desktop(work):
    auth=work/'Xauthority'
    auth.touch(mode=0o600)
    display=next(':'+str(n) for n in range(40,100) if not Path('/tmp/.X11-unix/X'+str(n)).exists() and not Path(f'/tmp/.X{n}-lock').exists())
    number=display[1:]
    os.environ.update(DISPLAY=display,XAUTHORITY=str(auth),XDG_RUNTIME_DIR=str(work),
                      NX_EXTERNAL='1',LIBGL_ALWAYS_SOFTWARE='1',GDK_BACKEND='x11')
    for key in ('DBUS_SESSION_BUS_ADDRESS','WAYLAND_DISPLAY','SESSION_MANAGER','XDG_ACTIVATION_TOKEN'):
        os.environ.pop(key,None)
    subprocess.run(['xauth','-f',str(auth)],input=f'add {display} MIT-MAGIC-COOKIE-1 {secrets.token_hex(16)}\n',
                   text=True,check=True,timeout=3)
    subprocess.run(['dpkg-deb','-x',str(BASE/'xvfb.deb'),str(work/'x')],check=True,timeout=12)
    start=asyncio.create_subprocess_exec
    x=await start(str(work/'x/usr/bin/Xvfb'),display,'-screen','0','1280x720x24',
                  '-nolisten','tcp','-noreset','-auth',str(auth),'-extension','GLX')
    desk=screen=None
    try:
        for _ in range(100):
            if x.returncode is not None:raise RuntimeError('X server stopped')
            if Path('/tmp/.X11-unix/X'+number).exists():break
            await asyncio.sleep(.05)
        else:raise RuntimeError('X server timeout')
        screen=Screen()
        desk=await start('dbus-run-session','--','/usr/bin/python3','-u',str(BASE/'desktop.py'),
                         stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE)
        async with asyncio.timeout(18):
            while True:
                line=await desk.stdout.readline()
                if not line:raise RuntimeError('Desktop failed to start')
                if line.strip()==b'READY':break
        yield screen,desk
    finally:
        if screen:screen.close_display(screen.d)
        if desk and desk.stdin:desk.stdin.close()
        if desk:
            with contextlib.suppress(asyncio.TimeoutError):await asyncio.wait_for(desk.wait(),1)
        await finish(desk)
        await finish(x)

class Session:
    def __init__(self,pipe,work,iface):
        self.pipe,self.work,self.iface=pipe,work,iface
        self.origin=f'https://{iface.ip}:{PORT}'
        self.deadline=time.monotonic()+180
        self.viewer=None
        self.stop=asyncio.Event()
        self.approve=asyncio.Event()
        self.stage='waiting'
        self.code=''

    def tell(self,stage,**extra):
        self.stage=stage
        self.pipe.send(json.dumps(dict(stage=stage,**extra)).encode())

    def command(self):
        try:data=self.pipe.recv(256)
        except BlockingIOError:return
        if data==b'stop' or not data:
            self.stop.set()
        elif self.stage=='pair' and self.code and data==self.code.encode():
            self.approve.set()

    async def request(self,path,headers):
        if headers.get_all('Host')!=[self.origin[8:]]:
            return HTTPStatus.FORBIDDEN,[],b'Bad host'
        if path=='/display' and headers.get_all('Origin')==[self.origin]:
            return None
        if path!='/':return HTTPStatus.NOT_FOUND,[],b'Not found'
        return HTTPStatus.OK,[
            ('Content-Type','text/html; charset=utf-8'),('Cache-Control','no-store'),
            ('X-Frame-Options','DENY'),('Referrer-Policy','no-referrer'),
            ('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src wss://"+self.origin[8:]+"; img-src blob:; frame-ancestors 'none'; base-uri 'none'")],(BASE/'display.html').read_bytes()

    async def serve(self,ws):
        peer=ws.remote_address[0]
        if (ws.path!='/display' or ipaddress.ip_address(peer) not in self.iface.network
                or self.viewer or self.stop.is_set()):
            await ws.close(1008,'Unavailable')
            return
        self.viewer=ws
        try:
            self.code=f'{secrets.randbelow(1000000):06d}'
            self.tell('pair',peer=peer,code=self.code)
            await ws.send('pair '+self.code)
            deadline=time.monotonic()+45
            while not self.approve.is_set():
                if ws.closed or self.stop.is_set() or time.monotonic()>deadline:return
                await asyncio.sleep(.1)
            if ws.closed or self.stop.is_set():return
            self.tell('opening')
            await ws.send('opening')
            async with desktop(self.work) as (screen,desk):
                if ws.closed or self.stop.is_set():return
                self.deadline=time.monotonic()+900
                self.tell('live')
                await ws.send('live')
                await self.stream(ws,screen,desk)
        except Exception as exc:
            if not ws.closed and not self.stop.is_set():
                print('External display:',type(exc).__name__,str(exc)[:96],flush=True)
                self.tell('failed',msg='Desktop stopped. Try again.')
        finally:self.stop.set()

    async def stream(self,ws,screen,desk):
        # One outstanding image per browser. Slow links cannot build a frame backlog.
        ack=True
        sent=0
        prev=None
        next_frame=0
        rate_start=last_input=time.monotonic()
        count=0
        while not ws.closed and not self.stop.is_set() and desk.returncode is None:
            now=time.monotonic()
            if ack and now>=next_frame:
                frame=screen.frame()
                if frame!=prev or now-sent>=4:
                    await ws.send(frame)
                    prev=frame
                    ack=False
                    sent=now
                next_frame=now+(.08 if now-last_input<3 else .34)
            elif not ack and now-sent>18:break
            try:msg=await asyncio.wait_for(ws.recv(),max(.005,next_frame-time.monotonic()) if ack else .2)
            except asyncio.TimeoutError:continue
            if msg=='ack':
                ack=True
                continue
            if not isinstance(msg,str) or msg=='stop':break
            now=time.monotonic()
            if now-rate_start>=1:rate_start=now;count=0
            count+=1
            if count>350:break
            screen.input(json.loads(msg))
            self.deadline=now+900
            if now-last_input>3:next_frame=now+.04
            last_input=now

    async def run(self):
        import websockets
        ctx,fingerprint=certificate(self.work,self.iface.ip)
        loop=asyncio.get_running_loop()
        loop.add_reader(self.pipe,self.command)
        loop.add_signal_handler(signal.SIGTERM,self.stop.set)
        async with websockets.serve(self.serve,str(self.iface.ip),PORT,ssl=ctx,process_request=self.request,
                origins=[self.origin],compression=None,max_size=256,max_queue=24,ping_interval=10,ping_timeout=12,
                close_timeout=1,ssl_handshake_timeout=6):
            self.tell('waiting',url=self.origin,fingerprint=fingerprint)
            last_check=time.monotonic()
            while not self.stop.is_set() and time.monotonic()<self.deadline:
                await asyncio.sleep(.25)
                if time.monotonic()-last_check>=4:
                    last_check=time.monotonic()
                    try:
                        if network()!=self.iface:break
                    except Exception:break
            self.stop.set()
            if self.viewer:await self.viewer.close(1000,'Session ended')
        loop.remove_reader(self.pipe)


def main():
    os.umask(0o077)
    pipe=socket.socket(fileno=int(sys.argv[1]))
    pipe.setblocking(False)
    try:
        iface=network()
        with tempfile.TemporaryDirectory(prefix='external-',dir=os.environ['XDG_RUNTIME_DIR']) as temp:
            asyncio.run(Session(pipe,Path(temp),iface).run())
    except Exception as exc:
        print('External display:',type(exc).__name__,str(exc)[:100],flush=True)
        msg='Connect to Wi-Fi first' if str(exc)=='Connect to Wi-Fi first' else 'Display unavailable. Check Wi-Fi.'
        pipe.send(json.dumps(dict(stage='failed',msg=msg)).encode())


if __name__=='__main__':main()
