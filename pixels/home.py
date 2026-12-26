"""Independent, unprivileged flopaNX HOME overlay on X11."""
import collections, ctypes as C, glob, json, os, socket, struct, sys, threading, time, traceback
from pathlib import Path
import gi
gi.require_version('Gtk','3.0')
gi.require_version('Gdk','3.0')
gi.require_version('GdkX11','3.0')
gi.require_version('Wnck','3.0')
from gi.repository import Gtk,Gdk,GdkX11,GdkPixbuf,GLib,Wnck
import psutil
from controls import PanelControls
import systeminfo as hw
import feed,nx,radios
from homeview import View,percent,temperature,power,switch
now=time.monotonic
KEYS={316:'home',102:'home',172:'home',125:'home',315:'plus',307:'x',308:'y',
      544:'up',545:'down',546:'left',547:'right',103:'up',108:'down',105:'left',106:'right',310:'left',311:'right'}
CHOICES={'guard':['Adaptive','Strict'],'profile':['Eco','Balanced','Fast'],'timeout':['Off','1 min','3 min','5 min','10 min'],
         'theme':['Amber','Mint','Honey'],'stick':['Slow','Normal','Fast'],'idle':['30 sec','1 min','3 min'],
         'tone':['Orange','Mono','Mint'],'ab_layout':['Switch','Alternate'],'xy':['Standard','Swapped']}
MODES={'level':hw.light,'volume':hw.volume,'wifi':lambda:radios.state('wifi'),'bt':lambda:radios.state('bt')}
x=C.CDLL('libX11.so.6')
x.XOpenDisplay.argtypes=[C.c_char_p]
x.XOpenDisplay.restype=C.c_void_p
display=x.XOpenDisplay(None)
x.XSetInputFocus.argtypes=[C.c_void_p,C.c_ulong,C.c_int,C.c_ulong]
x.XSync.argtypes=[C.c_void_p,C.c_int]
x.XResetScreenSaver.argtypes=[C.c_void_p]

def load_settings():
    try:return hw.settings(json.loads(hw.CONFIG.read_text()))
    except (OSError,ValueError):return hw.settings({})

def scaled(pix):
    return pix.scale_simple(370,208,GdkPixbuf.InterpType.BILINEAR) if pix else None

class Home:
    def __init__(self):
        self.prefs=load_settings()
        self.version=os.environ.get('NX_VERSION','0.14')
        self.update_version=None
        self.check_at=0
        self.parent=os.getppid()
        self.pipe=socket.socket(fileno=int(sys.argv[1]))
        self.pipe.setblocking(False)
        self.devices={}
        self.buttons=PanelControls(lambda: bool(self.devices) and bool(self.page))
        self.buttons.strict=bool(self.prefs['guard'])
        self.buttons.alternate=bool(self.prefs['ab_layout'])
        self.hold=None
        self.single=0
        self.page=''
        self.pos=self.category=0
        self.history=[]
        self.hits=[]
        self.status=['FlipCTL',0,0,0,False,'live',True,8899]
        self.message=''
        self.until=self.opened=self.draw_at=self.scan_at=self.sample_at=self.radio_at=0
        self.confirm=None
        self.hardware={}
        self.changes={}
        self.report=[]
        self.metrics={}
        self.last=None
        self.busy=set()
        self.paused=False
        self.cards=[]
        self.thumbs={}
        self.pids={}
        self.usage,self.memory,self.traffic=(collections.deque(maxlen=48) for _ in range(3))
        self.logs=[]
        self.backdrop=None
        self.dim=not bool(hw.backlight())
        self.root=Gdk.get_default_root_window()
        self.win=Gtk.Window(type=Gtk.WindowType.POPUP)
        self.win.set_title('flopaNX HOME')
        self.win.set_default_size(1280,720)
        self.win.set_decorated(False)
        self.win.set_accept_focus(True)
        self.win.add_events(Gdk.EventMask.BUTTON_PRESS_MASK|Gdk.EventMask.BUTTON_RELEASE_MASK)
        self.win.connect('draw',self.draw)
        self.win.connect('button-release-event',self.tap)
        self.win.connect('key-press-event',self.keyboard)
        self.win.connect('key-release-event',self.keyboard)
        self.win.connect('focus-out-event',lambda *_: bool(self.buttons.forget('gtk')))
        self.win.realize()
        self.win.get_window().set_override_redirect(True)
        self.win.get_window().set_cursor(Gdk.Cursor.new_for_display(self.win.get_display(),Gdk.CursorType.BLANK_CURSOR))
        self.send(prefs=self.prefs)
        self.poll()
        GLib.timeout_add(25,self.poll)
        if self.prefs['timeout']:self.apply_timer()
        print('HOME ready',flush=True)

    def send(self,**data):
        try:self.pipe.send(json.dumps(data).encode())
        except OSError:pass

    def async_job(self,key,job,done=None,fail=None):
        if key in self.busy:return
        self.busy.add(key)
        def finish(ok,result):
            self.busy.discard(key)
            if ok:
                if done:done(result)
            elif fail:fail()
            self.draw_at=0
            return False
        def worker():
            try:result=job()
            except Exception:
                GLib.idle_add(finish,False,None)
            else:GLib.idle_add(finish,True,result)
        threading.Thread(target=worker,daemon=True).start()

    def notify(self,msg):
        self.message=msg
        self.until=now()+2
        self.draw_at=0

    def read_hw(self):
        for key,fn in MODES.items():
            if key=='level' and self.dim:fn=hw.gamma
            self.async_job(key,fn,lambda v,k=key:self.hardware.update({k:v}),
                           lambda k=key:self.hardware.pop(k,None))

    def diagnose(self):
        if 'diagnostics' in self.busy:return
        self.report=[]
        results=self.changes.copy()
        self.async_job('diagnostics',lambda:radios.diagnostics(results),
                       lambda rows:setattr(self,'report',rows),
                       lambda:setattr(self,'report',[('Check failed','A to retry')]))

    def change_radio(self,key,value):
        label=radios.LABEL[key]
        self.changes[key]='Switching '+('on' if value else 'off')
        self.notify(label+'   /   '+self.changes[key])
        def job():
            try:return radios.change(key,value)
            except Exception as exc:
                try:actual=radios.state(key)
                except Exception:actual=None
                return actual,radios.reason(exc)
        def done(pair):
            actual,detail=pair
            self.hardware[key]=actual
            self.changes[key]=('On' if value else 'Off')+(' / ' if actual==value else ' failed / ')+detail
            self.notify(label+'   /   '+(switch(actual) if actual==value else detail))
            if self.page=='diagnostics':self.diagnose()
        self.async_job(key,job,done)

    def apply_timer(self):
        v=(0,1,3,5,10)[self.prefs['timeout']]
        self.async_job('timer',lambda:hw.timeout(v),fail=lambda:self.notify('Screen timer unavailable'))

    def save(self):
        self.buttons.strict=bool(self.prefs['guard'])
        self.buttons.alternate=bool(self.prefs['ab_layout'])
        try:
            hw.CONFIG.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            temp=hw.CONFIG.with_suffix('.tmp')
            temp.write_text(json.dumps(self.prefs))
            temp.replace(hw.CONFIG)
        except OSError:self.notify('Could not save preferences')
        self.send(prefs=self.prefs)

    def update_hw(self,k,value):
        if k in self.busy:
            self.notify('Waiting for the device')
            return
        if k=='bt' and not value and self.hardware.get(k) and not self.confirm:
            self.ask('Switch off Bluetooth?','Wireless controllers may disconnect.',lambda:self.write_hw(k,value))
        else:self.write_hw(k,value)

    def write_hw(self,k,value):
        if k in radios.LABEL:
            return self.change_radio(k,value)
        def job():
            if k!='level':return MODES[k](value),False
            if not self.dim:
                try:return hw.light(value),not hw.backlight()
                except Exception:pass
            return hw.gamma(value),True
        def done(pair):
            val,dim=pair
            if k=='level':
                self.dim=dim
                if dim:self.notify('Software dimming')
            self.hardware[k]=val
            if val is None:self.notify('Control unavailable on this device')
        self.async_job(k,job,done,lambda:self.notify('Hardware unavailable or permission denied'))

    def average(self):
        values=self.metrics.get('cpu',[])
        return sum(values)/len(values) if values else 0

    def sample(self):
        if self.page=='monitor' and self.paused:return
        self.metrics,self.last=hw.sample(self.last)
        self.usage.append(self.average())
        self.memory.append(self.metrics['ram'])
        self.traffic.append(self.metrics['rx']+self.metrics['tx'])
        if self.page=='tasks':self.refresh_cards()
        if self.page=='settings' and self.category==8:self.cache=hw.cache_size()

    def value(self,k):
        if k in CHOICES:return CHOICES[k][self.prefs[k]]
        if k in ('wifi','bt'):return switch(self.hardware.get(k))
        if k in ('level','volume'):return percent(self.hardware.get(k))
        return switch(self.prefs.get(k))

    def summaries(self):
        return [self.value('wifi'),self.value('bt'),percent(self.metrics.get('charge')),self.value('level'),
                self.value('volume'),self.value('profile'),self.value('stick'),self.value('theme'),'New  '+self.update_version if self.update_version else 'v'+self.version]

    def rows(self):
        m=self.metrics
        return [
            [('wifi','Wi-Fi radio',self.value('wifi')),('net','Choose a network','Open >'),('','Interface',m.get('iface')),
             ('','IP address',m.get('ip')),('','Signal',m.get('signal'))],
            [('bt','Bluetooth radio',self.value('bt')),('','Adapter','Available' if self.hardware.get('bt') is not None else 'Not detected')],
            [('','Battery',percent(m.get('charge'))),('','State',m.get('status')),('','Time left',m.get('remaining')),
             ('','Power draw',power(m.get('watts'))),('timeout','Turn screen off',self.value('timeout')),('profile','Profile',self.value('profile'))],
            [('level','Brightness',self.value('level')),('tone','LCD tone',self.value('tone')),
             ('timeout','Turn screen off',self.value('timeout')),('','Output','Software dim' if self.dim else 'Panel')],
            [('volume','Volume',self.value('volume')),('silence','Mute volume','Set to 0%')],
            [('profile','Panel profile',self.value('profile')),('','LCD frame limit',('15','30','60')[self.prefs['profile']]+' fps'),
             ('','CPU temperature',temperature(m.get('temp'))),('','CPU load',percent(self.average())),('monitor','System monitor','Open >')],
            [('guard','D-pad filter',self.value('guard')),('ab_layout','A / B in all menus',self.value('ab_layout')),('xy','X / Y in FlipCTL',self.value('xy')),
             ('stick','Desktop pointer speed',self.value('stick')),('rumble','Haptic feedback',self.value('rumble')),('pulse','Test vibration','Pulse')],
            [('theme','HOME palette',self.value('theme')),('tone','LCD tone',self.value('tone')),('animations','Animations',self.value('animations')),
             ('aquarium','Aquarium screensaver',switch(self.status[6])),('idle','Start aquarium after',self.value('idle'))],
            [('updates','Software updates',('New  '+self.update_version if self.update_version else 'v'+self.version)+' >'),('storage','Storage & cache',m.get('free','--')+' free'),
             ('diagnostics','Device diagnostics','Open >'),('logs','Panel log','Open >'),('restart','Restart FlipCTL','Restart >'),('reset','Restart session','Recovery >')],
            [('', 'Storage free',m.get('free')),('','Total space',m.get('total')),('clean','Delete old OTA packages',hw.size(getattr(self,'cache',0)))]
        ][self.category]

    def collect(self,root):
        if not root:return 0,0
        cpu=ram=0
        try:
            group=psutil.Process(root)
            for p in [group]+group.children(recursive=True):
                try:
                    ref=self.pids.setdefault(p.pid,p)
                    if ref!=p:self.pids[p.pid]=ref=p
                    cpu+=ref.cpu_percent()
                    ram+=ref.memory_info().rss
                except psutil.Error:pass
        except psutil.Error:pass
        return cpu,ram

    def refresh_cards(self):
        cards=[]
        for i,k in enumerate(['FlipCTL','Terminal','Desktop']):
            pid=self.status[i+1]
            cpu,ram=self.collect(pid)
            stats=('%d%% CPU   /   '%cpu+hw.size(ram)) if pid else ('Build '+str(24 if self.status[7]==8898 else 862) if not i else 'Ready to start')
            cards.append((k,k,pid,self.thumbs.get(k) if pid or not i else None,stats))
        # Native applications run under the verified FlipCTL service.
        # Let its own switcher select the foreground app.
        if self.status[1]:
            try:
                root=psutil.Process(self.status[1])
                for owner in root.children(recursive=True):
                    if owner.name()!='flipctl':continue
                    for app in owner.children():
                        if app.uids().real!=os.getuid() or app.status()==psutil.STATUS_ZOMBIE:continue
                        cpu,ram=self.collect(app.pid)
                        cards.append((app.name(),'apps',app.pid,None,'%d%% CPU   /   '%cpu+hw.size(ram)))
            except psutil.Error:pass
        if self.status[3]:
            screen=Wnck.Screen.get_default()
            screen.force_update()
            for win in screen.get_windows():
                if win.is_skip_tasklist() or win.get_window_type()!=Wnck.WindowType.NORMAL:continue
                pid=win.get_pid()
                if not pid or pid in (self.parent,self.status[2],self.status[3],os.getpid()):continue
                try:
                    p=psutil.Process(pid)
                    if p.uids().real!=os.getuid():continue
                    title=win.get_name() or p.name()
                    cpu,ram=self.collect(pid)
                    cards.append((title,'Desktop '+str(win.get_xid()),pid,None,'%d%% CPU   /   '%cpu+hw.size(ram)))
                except psutil.Error:pass
        self.cards=cards
        self.pos=min(self.pos,len(cards)-1)
        if len(self.pids)>128:self.pids={i:p for i,p in self.pids.items() if p.is_running()}

    def end_task(self):
        title,key,pid,_,_=self.cards[self.pos]
        if key=='FlipCTL':self.action('restart');return
        if self.status[4]:self.notify('Close the software updater first');return
        if not pid:self.notify('This task is not running');return
        try:
            proc=psutil.Process(pid)
            parents=[p.pid for p in proc.parents()]
            allowed=(key=='Desktop' and pid==self.status[3] or key=='Terminal' and pid==self.status[2]
                     or key.startswith('Desktop ') and self.status[3] in parents or key=='apps' and self.status[1] in parents)
            if not allowed or self.parent not in parents or proc.uids().real!=os.getuid():
                self.notify('Use the desktop to close this app')
                return
        except psutil.Error:return
        def finish():
            try:
                if proc.is_running():
                    if key=='Desktop':
                        for p in proc.children(recursive=True):
                            if p.name()!='openbox':p.kill()
                    proc.kill()
            except psutil.Error:self.notify('Task already closed')
        self.ask('End '+title+'?','Unsaved work in this task will be lost.',finish)

    def ask(self,title,body,callback):
        self.confirm=(title,body,callback)
    def task(self,dest):
        if self.status[4]:
            self.notify('Close the software updater first')
            return
        self.close(dest)

    def action(self,k,d=1):
        if not k:return
        if k in MODES:
            n=self.hardware.get(k)
            if k in radios.LABEL:
                if n is None:return self.goto('diagnostics')
                return self.update_hw(k,not n)
            self.update_hw(k,max(10 if k=='level' else 0,min(100,(n if n is not None else 50)+5*d)))
        elif k in self.prefs:
            self.prefs[k]=(self.prefs[k]+d)%hw.LIMITS.get(k,2)
            if k=='timeout':self.apply_timer()
            if k=='rumble' and self.prefs[k]:self.pulse()
            self.save()
        elif k=='pulse':self.pulse()
        elif k=='silence':self.update_hw('volume',0)
        elif k=='net':self.task('wifi')
        elif k=='updates':self.task('updates')
        elif k=='aquarium':
            p=Path.home()/'.flopanx-no-idle'
            if p.exists():p.unlink()
            else:p.touch()
            self.status[6]=not p.exists()
            self.save()
        elif k=='storage':
            self.cache=hw.cache_size()
            self.goto('settings',9)
        elif k=='clean':
            if self.status[4]:self.notify('Close the software updater first');return
            self.ask('Clear old downloads?','Keeps the current release and the bundled versions.',lambda:self.async_job('clean',hw.clean,lambda _:self.notify('Old packages removed'),lambda:self.notify('Could not clear cache')))
        elif k=='restart':self.ask('Restart FlipCTL?','Closes running FlipCTL apps.',lambda:self.task('restart'))
        elif k=='reset':
            if self.status[4]:self.notify('Close the software updater first');return
            self.ask('Restart the session?','Closes the panel, apps, terminal and desktop.',self.reset)
        elif k=='logs':
            self.logs=hw.log_lines() or ['No log entries yet.']
            self.goto('logs')
        elif k in ('center','tasks','monitor','diagnostics'):self.goto(k)

    def reset(self):
        if os.getppid()==self.parent and self.parent>1 and not self.status[4]:
            os.kill(self.parent,9)  # Only our own supervised session leader.

    def pulse(self):
        paths=tuple(self.devices)
        self.async_job('pulse',lambda:hw.rumble(paths),lambda ok:None if ok else self.notify('Rumble unavailable on this controller'))

    def goto(self,page,category=0):
        if self.page:
            self.history.append((self.page,self.pos,self.category))
            self.history=self.history[-12:]
        self.page=page
        self.pos=0
        self.category=category
        self.opened=now()
        self.paused=False
        if page=='tasks':self.refresh_cards()
        if page=='diagnostics':self.diagnose()
        self.draw_at=0

    def press(self,k):
        self.draw_at=0
        if self.confirm:
            cb=self.confirm[2]
            self.confirm=None
            if k=='ok':cb()
            return
        if k=='updates':self.task('updates');return
        if k=='close':self.close();return
        if k=='back':
            if self.history:
                self.page,self.pos,self.category=self.history.pop()
                self.opened=now()
                if self.page=='tasks':self.refresh_cards()
            else:self.close()
            return
        if not self.page:return
        if k=='ok' and self.prefs['rumble']:self.pulse()
        direction=1 if k in ('right','down') else -1
        if self.page=='quick':
            keys=['level','volume','wifi','bt','profile','center','tasks','monitor']
            if k in ('up','down'):
                self.pos=([0,0,1,1,2,4,4,4] if k=='up' else [1,2,4,4,5,5,6,7])[self.pos]
            elif k in ('left','right'):
                if self.pos in (2,3):self.pos=2+int(k=='right')
                elif self.pos>=5:self.pos=max(5,min(7,self.pos+direction))
                else:self.action(keys[self.pos],direction)
            elif k=='ok':self.action(keys[self.pos])
            elif k=='x':self.goto('tasks')
            elif k=='y':self.goto('monitor')
        elif self.page=='center':
            if k in ('left','right'):self.pos=self.pos//3*3+max(0,min(2,self.pos%3+direction))
            elif k in ('up','down') and 0<=self.pos+direction*3<9:self.pos+=direction*3
            elif k=='ok':self.goto('settings',self.pos)
            elif k=='x':self.goto('tasks')
            elif k=='y':self.goto('monitor')
        elif self.page=='settings':
            rows=self.rows()
            if k in ('up','down'):self.pos=max(0,min(len(rows)-1,self.pos+direction))
            elif k in ('ok','left','right'):
                key=rows[self.pos][0]
                if k=='ok' or key in self.prefs or key in MODES:self.action(key,-1 if k=='left' else 1)
        elif self.page=='tasks':
            if k=='ok':
                self.task(self.cards[self.pos][1])
            elif k=='x':self.end_task()
            elif k=='y':self.task('apps')
            elif k in ('left','right','up','down'):self.pos=max(0,min(len(self.cards)-1,self.pos+direction))
        elif self.page=='diagnostics':
            if k=='ok':self.diagnose()
            elif k=='x':self.close('gpt')
        elif self.page=='logs':
            if k in ('left','right','up','down'):self.pos=min(max(0,len(self.logs)-13),max(0,self.pos-direction*10))
        elif self.page=='monitor':
            if k=='ok':self.paused=not self.paused
            elif k=='x':self.goto('tasks')
            elif k=='y':self.goto('center')

    def draw(self,win,ctx):
        if self.page:View(self,ctx).paint()
        return True
    def tap(self,win,event):
        for key,x0,y0,w,h in self.hits:
            if x0<=event.x<x0+w and y0<=event.y<y0+h:
                if isinstance(key,tuple):
                    index=0 if key[1]=='level' else 1
                    self.pos=index
                    val=round((event.x-841)/290*20)*5
                    self.update_hw(key[1],max(10 if index==0 else 0,min(100,val)))
                else:
                    if isinstance(key,int):self.pos=key;key='ok'
                    self.press(key)
                break
        return True
    def keyboard(self,win,event):
        key={'Escape':'back','Return':'ok','Up':'up','Down':'down','Left':'left','Right':'right','F10':'close','x':'x','y':'y'}.get(Gdk.keyval_name(event.keyval))
        down=event.type==Gdk.EventType.KEY_PRESS
        for edge in self.buttons.change(('gtk',event.hardware_keycode),key if down else None):
            self.edge(*edge)
        return True

    def check_updates(self):
        if self.status[4] or 'catalog' in self.busy:return
        def check():
            if now()>=self.check_at and time.time()-feed.last_ok()>600:
                try:return feed.refresh()
                except Exception:pass
            return nx.index()
        def checked(entries):
            self.update_version=feed.newer(entries,self.version)
            self.check_at=now()+90
        self.async_job('catalog',check,checked)

    def show(self,page):
        self.single=0
        if self.page:
            self.close()
            return
        self.history=[]
        self.message=''
        self.confirm=None
        self.backdrop=Gdk.pixbuf_get_from_window(self.root,0,0,1280,720)
        if self.status[5]=='live' and not self.status[4]:
            self.thumbs[self.status[0]]=scaled(self.backdrop)
        self.sample()
        self.goto(page)
        self.check_updates()
        self.read_hw()
        self.radio_at=now()+5
        self.prev_window=None
        if self.status[0]=='Desktop':
            self.prev_window=Wnck.Screen.get_default().get_active_window()
        self.win.move(0,0)
        self.win.show_all()
        win=self.win.get_window()
        win.raise_()
        self.win.get_display().sync()
        if display:
            x.XSetInputFocus(display,GdkX11.X11Window.get_xid(win),2,0)
            x.XSync(display,0)
        self.send(visible=True)

    def close(self,task=''):
        if self.prev_window and not task:
            try:self.prev_window.activate(GdkX11.x11_get_server_time(self.win.get_window()))
            except Exception:pass
        self.buttons.forget('gtk')
        self.win.hide()
        self.win.get_display().sync()
        self.page=''
        self.hits=[]
        self.backdrop=None
        self.confirm=None
        self.send(visible=False,task=task)

    def edge(self,k,d):
        t=now()
        if d and display:
            x.XResetScreenSaver(display)
            x.XSync(display,0)
        if k=='home':
            if d:
                if self.page:self.close();self.hold=None
                elif self.single:
                    self.hold=None
                    self.show('tasks')
                else:self.hold=t
            elif self.hold is not None:
                if t-self.hold>=.58:self.show('center')
                else:self.single=t+.27
                self.hold=None
        elif self.page and d:
            if k=='plus':self.close()
            else:self.press(k)

    def pad(self,fd,cond,path):
        try:
            data=os.read(fd,24*128)
            if not data:raise OSError()
            for sec,usec,kind,c,v in struct.iter_unpack('llHHi',data):
                if kind==0 and c==3:self.buttons.forget(fd);self.hold=None
                for edge in self.buttons.pad(fd,kind,c,v,KEYS,sec+usec/1e6):self.edge(*edge)
        except BlockingIOError:pass
        except OSError:
            self.devices.pop(path,None)
            self.buttons.forget(fd)
            self.hold=None
            os.close(fd)
            return False
        except Exception:traceback.print_exc()
        return True

    def scan(self):
        for path in glob.glob('/dev/input/event*'):
            if path in self.devices:continue
            label=hw.read(Path('/sys/class/input',Path(path).name,'device/name')).lower()
            if not any(x in label for x in ('joy','nintendo','gamepad','switch lite','sio','pro controller')):continue
            if 'imu' in label:continue
            try:
                fd=os.open(path,os.O_RDONLY|os.O_NONBLOCK)
                self.devices[path]=fd
                self.buttons.register(fd,Path("/sys/class/input",Path(path).name,"device"))
                GLib.io_add_watch(fd,GLib.IO_IN|GLib.IO_ERR|GLib.IO_HUP,self.pad,path)
            except OSError:pass

    def poll(self):
        if os.getppid()!=self.parent:Gtk.main_quit();return False
        try:
            t=now()
            while True:
                try:msg=json.loads(self.pipe.recv(4096))
                except BlockingIOError:break
                if 'status' in msg:
                    self.status=msg['status']
                    if not self.status[2]:self.thumbs.pop('Terminal',None)
                    if not self.status[3]:self.thumbs.pop('Desktop',None)
                if 'tone' in msg:
                    self.prefs['tone']=msg['tone']
                    self.save()
                if 'open' in msg:self.show(msg['open'])
            for edge in self.buttons.flush():self.edge(*edge)
            if t>=self.scan_at:self.scan();self.scan_at=t+2
            if self.hold is not None and t-self.hold>=.58:
                self.hold=None
                self.show('center')
            if self.single and t>=self.single:self.show('quick')
            if self.page:
                if t>=self.sample_at:self.sample();self.sample_at=t+1
                if t>=self.radio_at:self.read_hw();self.radio_at=t+6
                if t>=self.draw_at:
                    self.win.queue_draw()
                    self.draw_at=t+(.025 if t-self.opened<.2 else (.17,.10,.065)[self.prefs['profile']])
        except Exception:traceback.print_exc()
        return True

if __name__=='__main__':
    app=Home()
    Gtk.main()
