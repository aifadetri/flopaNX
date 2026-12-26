# The HOME process owns its own X11 window and reads HOME directly. Use
# private datagrams so a busy renderer never blocks the other process.
import socket
import systeminfo
prefs=systeminfo.settings({})
home_proc=home_pipe=None
home_active=home_locked=False
home_plus=None
home_next=home_guard=0
home_target=''
home_wait=0
home_status=None
home_restart=threading.Event()
base_mapping=mapping.copy()

def apply_prefs(data):
    global prefs,tint,lut,dirty,ambient
    prefs=systeminfo.settings(data)
    controls_state.strict=bool(prefs['guard'])
    mapping.update(base_mapping)
    controls_state.alternate=bool(prefs['ab_layout'])
    if prefs['xy']:mapping[307],mapping[308]='view','run'
    if mouse:mouse.speed=(.6,1,1.55)[prefs['stick']]
    tint=prefs['tone']==0
    lut=palette(tint)
    if prefs['tone']==2:lut=(bytes(g*3//5 for g in range(256)),bytes(range(256)))
    ambient=not no_idle.exists()
    dirty=True

def home_send(**data):
    if not home_pipe:return False
    try:
        home_pipe.send(json.dumps(data).encode())
        return True
    except OSError:return False

def home_boot():
    global home_proc,home_pipe,home_active,home_next,home_status
    if home_pipe:home_pipe.close()
    home_active=False
    home_status=None
    home_next=now()+5
    home_pipe,other=socket.socketpair(socket.AF_UNIX,socket.SOCK_DGRAM)
    home_pipe.setblocking(False)
    try:
        home_proc=subprocess.Popen(['/usr/bin/python3','-u',str(base/'home.py'),str(other.fileno())],
                                    pass_fds=(other.fileno(),))
    except OSError as exc:print('HOME launch',exc,flush=True)
    finally:other.close()

def home_request(target):
    global home_target,home_wait
    if home_locked:return
    home_target=target
    home_wait=now()+5

def switch_task():
    global home_target,page,aquarium,startup,dirty,more,cursor,home_locked
    dest=home_target
    if not dest:return
    if home_locked or now()>home_wait:
        home_target=''
        return
    if term_visible:
        if dest=='Terminal':home_target=''
        elif not term_deadline:term_command('hide')
        return
    if on_desk:
        if dest.startswith('Desktop'):
            if dest.startswith('Desktop '):
                if pending:return
                desktop_command('window '+dest.split()[1])
            home_target=''
        elif not pending:desktop_command('hide')
        return
    if page=='term-opening':return
    home_target=''
    aquarium=startup=False
    page='live'
    dirty=True
    if dest.startswith('Desktop'):
        desktop_command('show')
        if dest.startswith('Desktop '):home_request(dest)
    elif dest=='Terminal':term_command('show')
    elif dest=='wifi':listing_open('wifi')
    elif dest=='gpt':
        wizard.open()
        page='setup'
        home_locked=True
        wizard.action('gpt-report')
    elif dest=='updates':event('ota',True)
    elif dest=='apps':
        keys.put(('appsw',True))
        keys.put(('appsw',False))
    elif dest=='menu':
        more=False
        cursor=0
        page='menu'
    elif dest=='restart' and engine_done:
        home_restart.set()
        if backend and backend.poll() is None:backend.terminate()

def home_tick():
    global home_active,home_plus,home_status,home_guard,last_action,dirty
    if not home_proc or home_proc.poll() is not None:
        if home_active:home_active=False
        if now()>=home_next:home_boot()
    if not home_pipe:return
    while True:
        try:raw=home_pipe.recv(4096)
        except OSError:break
        if not raw:break
        try:msg=json.loads(raw)
        except ValueError:continue
        if 'prefs' in msg:apply_prefs(msg['prefs'])
        if 'visible' in msg:
            home_active=msg['visible']
            last_action=now()
            home_plus=None
            if home_active:
                controls_state.forget('sdl')
                for k in list(held):original_event(k,False)
                if mouse:mouse.reset()
            else:
                home_guard=now()+.085
                dirty=True
                if term_visible:term_command('focus')
                elif not on_desk:unmanaged(True)
        if msg.get('task')=='gpt' and page=='setup':event('gpt-report',True)
        elif 'task' in msg:home_request(msg['task'])
    if home_plus is not None and now()-home_plus>=.60:
        home_plus=None
        home_send(open='monitor')
    if not home_active:switch_task()
    def pid(p):return p.pid if p and p.poll() is None else 0
    view='Desktop' if on_desk else 'Terminal' if term_visible else 'FlipCTL'
    status=(view,pid(backend),pid(terminal),pid(desk),home_locked,page,ambient,port)
    if status!=home_status and home_send(status=status):home_status=status

def plus_button(value):
    global home_plus
    if value==1 and home_plus is None:home_plus=now()
    elif value==0 and home_plus is not None:
        elapsed=now()-home_plus
        home_plus=None
        if elapsed>=.6:home_send(open='monitor')
        elif on_desk:desktop_command('hide')
        else:
            event('menu',True)
            event('menu',False)
