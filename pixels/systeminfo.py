"""User-session controls and read-only telemetry for flopaNX HOME."""
from pathlib import Path
import fcntl, glob, os, re, shutil, socket, struct, subprocess, time
import dbus
import psutil

CACHE=Path.home()/'.local/share/flopanx-updates'
CONFIG=Path.home()/'.config/flopanx/home.json'
DEFAULTS=dict(theme=0,tone=0,animations=1,profile=1,timeout=0,ab_layout=0,xy=0,stick=1,rumble=0,idle=1,guard=0)
LIMITS=dict(theme=3,tone=3,profile=3,timeout=5,stick=3,idle=3)
def settings(data):
    if not isinstance(data,dict):data={}
    return {k:data[k] if type(data.get(k))==int and 0<=data[k]<LIMITS.get(k,2) else v
            for k,v in DEFAULTS.items()}

def run(*cmd):
    return subprocess.check_output(cmd,text=True,timeout=2.5,stderr=subprocess.DEVNULL,
            env=dict(os.environ,LC_ALL='C')).strip()

def read(p):
    try:return Path(p).read_text().strip()
    except OSError:return ''

def number(p):
    try:return int(read(p))
    except ValueError:return None

def size(n):
    if n is None:return '--'
    for k in ('B','KB','MB','GB','TB'):
        if n<1024:return ('%.1f'%n if n<10 and k!='B' else str(round(n)))+' '+k
        n/=1024
    return '> 1 PB'

def battery():
    info={'charge':None,'status':'No battery data','watts':None,'remaining':'--'}
    for d in Path('/sys/class/power_supply').glob('*'):
        if read(d/'type')!='Battery' or 'joy' in d.name.lower():continue
        n=number(d/'capacity')
        if n is None or not 0<=n<=100:continue
        state=read(d/'status')
        v=number(d/'voltage_now')
        a=number(d/'current_now')
        pw=number(d/'power_now')
        if pw is None and v and a is not None:pw=v*a/1e6
        info.update(charge=n,status=state or 'Battery',watts=abs(pw)/1e6 if pw is not None else None)
        left=number(d/'time_to_empty_now')
        if state=='Discharging':
            if not left:
                for unit,rate in [('charge_now',a),('energy_now',pw)]:
                    capacity=number(d/unit)
                    if capacity and rate:
                        left=3600*capacity/abs(rate)
                        break
            if left and 0<left<360000:info['remaining']='~%dh %02dm'%(left//3600,left%3600//60)
        break
    return info

def sensors():
    temps=[]
    for d in Path('/sys/class/thermal').glob('thermal_zone*'):
        tag=read(d/'type').lower()
        if 'cpu' not in tag and 'soc' not in tag and 'tegra' not in tag:continue
        t=number(d/'temp')
        if t and 0<t<150000:temps.append((int('cpu' in tag),t/1000))
    rpm=None
    for p in glob.glob('/sys/class/hwmon/*/fan*_input')+glob.glob('/sys/devices/*fan*/rpm_measured'):
        rpm=number(p)
        if rpm is not None:break
    return max(temps)[1] if temps else None,rpm

def network():
    iface=next((x.split()[0] for x in read('/proc/net/route').splitlines()[1:]
                if len(x.split())>3 and x.split()[1]=='00000000'),None)
    addresses=psutil.net_if_addrs()
    iface=iface or next((i for i in addresses if i!='lo' and any(a.family==socket.AF_INET for a in addresses[i])),None)
    ip=next((a.address for a in addresses.get(iface,[]) if a.family==socket.AF_INET),'Offline')
    signal='--'
    for line in read('/proc/net/wireless').splitlines()[2:]:
        fields=line.split()
        if len(fields)>3 and fields[0].rstrip(':')==iface:signal=fields[3].rstrip('.')+' dBm'
    io=psutil.net_io_counters(pernic=True).get(iface)
    return iface,ip,signal,(io.bytes_recv,io.bytes_sent) if io else (0,0)

def sample(last):
    tick=time.monotonic()
    iface,ip,signal,counts=network()
    prev,before,old=last or (iface,tick,counts)
    rates=[max(0,(a-b)/max(.01,tick-before)) if prev==iface else 0 for a,b in zip(counts,old)]
    mem=psutil.virtual_memory()
    swap=psutil.swap_memory()
    temp,rpm=sensors()
    disk=shutil.disk_usage(str(Path.home()))
    data=dict(cpu=psutil.cpu_percent(percpu=True),ram=mem.percent,mem=size(mem.total-mem.available)+' / '+size(mem.total),
              swap=size(swap.used)+' / '+size(swap.total),temp=temp,rpm=rpm,iface=iface or '--',ip=ip,
              signal=signal,rx=rates[0],tx=rates[1],free=size(disk.free),total=size(disk.total),**battery())
    return data,(iface,tick,counts)

def backlight():
    for d in Path('/sys/class/backlight').glob('*'):
        m=number(d/'max_brightness')
        n=number(d/'brightness')
        if m and n is not None:return d,m,n

def light(value=None):
    dev=backlight()
    if dev:
        d,m,n=dev
        if value is not None:
            v=max(1,round(value*m/100))
            try:(d/'brightness').write_text(str(v))
            except OSError:
                bus=dbus.SystemBus(private=True)
                try:
                    obj=bus.get_object('org.freedesktop.login1','/org/freedesktop/login1/session/auto',introspect=False)
                    dbus.Interface(obj,'org.freedesktop.login1.Session').SetBrightness('backlight',d.name,dbus.UInt32(v),timeout=2)
                finally:bus.close()
            n=number(d/'brightness')
        return round(n*100/m)
    return gamma(value)

def gamma(value=None):
    raw=run('xrandr','--verbose')
    out=re.search(r'^(\S+) connected (?:primary )?\d+x\d+\+',raw,re.M)
    if not out:raise RuntimeError('No output')
    if value is not None:run('xrandr','--output',out[1],'--brightness',str(value/100))
    else:
        f=re.search(r'Brightness:\s+([0-9.]+)',raw[out.end():])
        return round(float(f[1])*100) if f else None
    return value

def volume(value=None):
    try:
        if value is not None:
            run('pactl','set-sink-volume','@DEFAULT_SINK@',str(value)+'%')
            run('pactl','set-sink-mute','@DEFAULT_SINK@','0')
        return int(re.search(r'(\d+)%',run('pactl','get-sink-volume','@DEFAULT_SINK@'))[1])
    except Exception:
        cmd=['amixer','sset','Master',str(value)+'%'] if value is not None else ['amixer','sget','Master']
        return int(re.search(r'(\d+)%',run(*cmd))[1])

def bluetooth(value=None):
    bus=dbus.SystemBus(private=True)
    try:
        name='org.bluez'
        obj=bus.get_object(name,'/',introspect=False)
        items=dbus.Interface(obj,'org.freedesktop.DBus.ObjectManager').GetManagedObjects(timeout=2)
        for path,fields in items.items():
            if 'org.bluez.Adapter1' not in fields:continue
            props=dbus.Interface(bus.get_object(name,path,introspect=False),dbus.PROPERTIES_IFACE)
            if value is not None:props.Set('org.bluez.Adapter1','Powered',dbus.Boolean(value),timeout=2)
            return bool(props.Get('org.bluez.Adapter1','Powered',timeout=2))
    finally:bus.close()

def wifi_radio(value=None):
    if value is not None:run('nmcli','radio','wifi','on' if value else 'off')
    return run('nmcli','radio','wifi')=='enabled'

def inactive_packages():
    names={read(CACHE/k) for k in ('active','pending')}
    names.add(os.environ.get('NX_VERSION'))
    for p in CACHE.glob('flopanx-*.nx'):
        match=re.fullmatch(r'flopanx-(\d+\.\d+(?:\.\d+)?)\.nx',p.name)
        if match and match[1] not in names and not p.is_symlink() and p.is_file():yield p

def cache_size():
    return sum(p.stat().st_size for p in inactive_packages())

def clean():
    for p in inactive_packages():p.unlink(missing_ok=True)

def timeout(minutes):
    if minutes:
        run('xset','s',str(minutes*60))
        try:run('xset','dpms','0','0',str(minutes*60))
        except Exception:pass
    else:run('xset','s','off','-dpms')

def rumble(paths):
    # Linux FF_RUMBLE on the active controller, one short pulse.
    for path in paths:
        try:
            with open(path,'r+b',buffering=0) as f:
                e=bytearray(48)
                struct.pack_into('Hh',e,0,0x50,-1)
                struct.pack_into('H',e,10,55)
                struct.pack_into('HH',e,16,21500,16000)
                fcntl.ioctl(f,0x40304580,e,True)
                f.write(struct.pack('llHHi',0,0,21,struct.unpack_from('h',e,2)[0],1))
                time.sleep(.075)
                return True
        except OSError:pass
    return False

def log_lines():
    try:
        with (Path.home()/'flopa-panel.log').open('rb') as f:
            f.seek(max(0,os.fstat(f.fileno()).st_size-16384))
            logs=f.read().decode(errors='replace').splitlines()
        return [s[:154] for s in logs if s.strip() and 'password' not in s.lower() and 'token' not in s.lower()][-120:]
    except OSError:return []
