"""Use the logged-in Switchroot user's own network permissions. No system bus in the chroot."""
import csv, os, socketserver, subprocess, threading, time, socket, struct
from http.server import BaseHTTPRequestHandler
from pathlib import Path
import dbus

NM='org.freedesktop.NetworkManager'
ROOT='/org/freedesktop/NetworkManager'
W='802-11-wireless'
SEC=W+'-security'
sock=Path('/opt/flopa/home/user/.flopa-run/wifi.sock')
class Problem(Exception): pass

def nm(*args,timeout=18):
    p=subprocess.run(['/usr/bin/nmcli','-c','no',*args],capture_output=True,env={**os.environ,'LC_ALL':'C.UTF-8'},timeout=timeout)
    if p.returncode:
        raise Problem('NetworkManager refused the request. Try scanning again.')
    return p.stdout.decode(errors='replace')

def rows(text):
    return csv.reader(text.splitlines(),delimiter=':',escapechar=chr(92),quoting=csv.QUOTE_NONE)

def networks(refresh=True):
    if refresh:
        if nm('radio','wifi').strip()!='enabled':
            raise Problem('Wi-Fi is off. Turn it on in HOME, then rescan.')
    for retry in range(5 if refresh else 1):
        choices=[f[0] for f in rows(nm('-t','-f','DEVICE,TYPE,STATE','device')) if len(f)==3 and f[1]=='wifi' and f[2] not in ('unavailable','unmanaged')]
        if choices:break
        time.sleep(1)
    else: raise Problem('Wi-Fi adapter unavailable. Wait a few seconds and rescan.')
    iface=sorted(choices)[0]
    def discover(scan):
        return nm('-t','-f','IN-USE,SSID,SIGNAL,SECURITY','device','wifi','list','ifname',iface,'--rescan',scan)
    data=discover('yes' if refresh else 'no')
    if not data.strip() and refresh:
        time.sleep(2)
        data=discover('yes')
    result={}
    for fields in rows(data):
        if len(fields)!=4: continue
        active,name,signal,security=fields
        if not name or not signal.isdigit():continue
        row=(active=='*',int(signal),name,security)
        if name not in result or row>result[name]:result[name]=row
    return sorted(result.values(), reverse=True)

def mode(sec):
    if not sec or sec=='--':return ''
    if '802.1X' in sec or 'WEP' in sec or 'EAP' in sec:raise Problem('This network requires advanced authentication.')
    if 'WPA2' in sec or 'WPA1' in sec:return 'wpa-psk'
    if 'WPA3' in sec:return 'sae'
    if 'OWE' in sec:return 'owe'
    raise Problem('Unsupported Wi-Fi security.')

def profile(ssid,key,password):
    settings={'connection':{'type':W,'id':ssid,'autoconnect':True,'permissions':dbus.Array(['user:flopa:'],signature='s')},
              W:{'ssid':dbus.ByteArray(ssid.encode()),'mode':'infrastructure'}}
    if key:
        settings[SEC]={'key-mgmt':key}
        if key!='owe':settings[SEC]['psk']=password
    return dbus.Dictionary({k:dbus.Dictionary(v,signature='sv') for k,v in settings.items()},signature='sa{sv}')

def join(ssid,password='',reuse=False):
    # Access points and interfaces are looked up afresh, never guessed from a wlan index.
    bus=dbus.SystemBus(private=True)
    def obj(path):return bus.get_object(NM,path,introspect=False)
    def get(path,intf,field):return dbus.Interface(obj(path),dbus.PROPERTIES_IFACE).Get(NM+'.'+intf,field)
    manager=dbus.Interface(obj(ROOT),NM)
    pending=None
    try:
        try:active,_,_,sec=next(n for n in networks(False) if n[2]==ssid)
        except StopIteration:raise Problem('Network out of range. Rescan and try again.')
        if active:return
        key=mode(sec)
        if reuse and not password and key in ('wpa-psk','sae'):
            nm('--wait','35','device','wifi','connect',ssid,timeout=39)
            return
        if key=='wpa-psk' and not (8<=len(password.encode())<=63 or
            len(password)==64 and all(c in '0123456789abcdefABCDEF' for c in password)):
            raise Problem('Enter 8 to 63 characters, or 64 hex digits.')
        if key=='sae' and not password:raise Problem('Enter your password.')
        adapters=[d for d in manager.GetDevices() if get(d,'Device','DeviceType')==2 and get(d,'Device','State')>=30]
        adapters.sort(key=lambda d:str(get(d,'Device','Interface')))
        if not adapters:raise Problem('Wi-Fi adapter not ready.')
        # NetworkManager picks a matching BSSID. Save only after authentication and DHCP.
        path,act,_=manager.AddAndActivateConnection2(profile(ssid,key,password),adapters[0],dbus.ObjectPath('/'),
            dbus.Dictionary({'persist':'memory'},signature='sv'))
        pending=dbus.Interface(obj(path),NM+'.Settings.Connection')
        until=time.monotonic()+42
        while time.monotonic()<until:
            state=get(act,'Connection.Active','State')
            if state==2:
                pending.Save()
                pending=None
                return
            if state>=3:break
            time.sleep(.45)
        raise Problem('Could not connect. Check the password and signal.')
    except dbus.DBusException as exc:
        print('NetworkManager:',exc.get_dbus_name(),flush=True)
        raise Problem('Connection failed. Check the password and try again.') from None
    finally:
        if pending is not None:
            try:pending.Delete()
            except dbus.DBusException:pass
        bus.close()

readable=[
 ['-t','-f','CONNECTIVITY,WIFI,WWAN','general'],
 ['-t','-f','DEVICE,TYPE,STATE,CONNECTION,IP4-CONNECTIVITY,IP6-CONNECTIVITY','device'],
 ['-t','-f','SSID,SIGNAL,SECURITY','device','wifi','list'],
 ['-t','-f','NAME,TYPE','connection','show'],
 ['device','wifi','rescan']]
def request(a):
    if a in readable:return nm(*a)
    if len(a)==3 and a[0]=='radio' and a[1] in ('wifi','all') and a[2] in ('on','off'):return nm(*a)
    if a[:3]==['device','wifi','connect'] and (len(a)==4 or len(a)==6 and a[4]=='password'):
        join(a[3],a[5] if len(a)==6 else '',True)
        return ''
    # Do not export saved secrets. Limit profile operations to existing wireless connections.
    if a[:1]==['--show-secrets']:a=a[1:]
    names={f[0] for f in rows(nm('-t','-f','NAME,TYPE','connection','show')) if len(f)==2 and f[1]==W}
    if len(a)==4 and a[:3]==['-t','connection','show'] and a[3] in names:
        return nm('-t','connection','show','id',a[3])
    if len(a)==3 and a[0]=='connection' and a[1] in ('down','delete') and a[2] in names:
        return nm('connection',a[1],'id',a[2])
    if len(a)==5 and a[:2]==['connection','modify'] and a[2] in names and a[3]=='connection.autoconnect' and a[4] in ['yes','no']:
        return nm('connection','modify','id',a[2],*a[3:])
    raise Problem('Unsupported request')

engine24=None
def from_flipctl(conn):
    pid,uid,_=struct.unpack('3i',conn.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
    if uid!=os.getuid():return False
    for _ in range(4):
        proc=Path('/proc')/str(pid)
        if (proc/'exe').samefile('/opt/flopa/usr/bin/flipctl'):return True
        if engine24 and (proc/'exe').samefile(engine24):return True
        pid=int((proc/'stat').read_text().rsplit(')',1)[1].split()[1])
    return False

scan_lock=threading.Lock()
last_scan=0.0
def refresh_wifi(iface):
    global last_scan
    if not iface or '/' in iface or iface.startswith(('.', '-')):raise Problem('Interface unavailable')
    match=Path('/sys/class/net')/iface/'device'
    if not match.is_dir() or not any((match.parent/q).exists() for q in ('phy80211','wireless')):
        raise Problem('No board adapter')
    with scan_lock:
        if time.monotonic()-last_scan<5:return ''
        out=nm('dev','wifi','rescan','ifname',iface,timeout=8)
        last_scan=time.monotonic()
        print('NetworkManager rescan requested for',iface,flush=True)
        return out

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def do_POST(self):
        try:
            self.connection.settimeout(4)
            n=int(self.headers.get('Content-Length',0))
            if self.path!='/wifi' or not 0<n<2048 or struct.unpack('3i',self.connection.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))[1]!=os.getuid():
                self.send_error(403)
                return
            args=self.rfile.read(n).decode().split(chr(0))[:-1]
            if len(args)==5 and args[:4]==['dev','wifi','rescan','ifname']:
                refresh_wifi(args[4])
                self.send_response(200)
                self.end_headers()
                return
            if not from_flipctl(self.connection):
                self.send_error(403)
                return
            if args==['monitor']:
                self.send_response(200)
                self.end_headers()
                old=''
                while True:
                    state=nm('-t','-f','CONNECTIVITY,WIFI,WWAN','general')+nm('-t','-f','TYPE,STATE,CONNECTION','device')
                    if old!=state:self.wfile.write(b'changed\n')
                    old=state
                    if __import__('select').select([self.connection],[],[],4)[0]:return
            body=request(args).encode()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError,ConnectionResetError):pass
        except Exception as e:
            print('Wi-Fi bridge:',type(e).__name__,flush=True)
            self.send_error(503)
def serve():
    sock.unlink(missing_ok=True)
    server=socketserver.ThreadingUnixStreamServer(str(sock),Handler)
    sock.chmod(0o600)
    server.serve_forever()
