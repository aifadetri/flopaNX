#!/usr/bin/python3
"""flopaNX, SDL2 frontend for the original FlipCTL panel protocol."""
import ctypes as C, threading, time, struct, queue, os, sys, json, glob, subprocess
from http.client import HTTPConnection, HTTPException
import select
import wifi
from pathlib import Path
now=time.monotonic
test='--test' in sys.argv
if test: os.environ['SDL_VIDEODRIVER']='dummy'
s=C.CDLL('libSDL2-2.0.so.0')
P,I,S=C.c_void_p,C.c_int,C.c_char_p
def op(name,result,*args):
    f=getattr(s,'SDL_'+name)
    f.restype=result
    f.argtypes=args
    return f
err=op('GetError',S)
def check(x):
    if not x or x==-1: raise RuntimeError(err().decode())
    return x
os.environ['SDL_MOUSE_FOCUS_CLICKTHROUGH']='1'
if s.SDL_Init(0x20|0x4000)!=0: raise RuntimeError(err().decode())
win=check(op('CreateWindow',P,S,I,I,I,I,I)(b'flopaNX',0,0,1280,720,4 if test else 0x14))
ren=check(op('CreateRenderer',P,P,I,I)(win,-1,1))
op('RenderSetLogicalSize',I,P,I,I)(ren,1280,720)
tex=check(op('CreateTexture',P,P,I,I,I,I)(ren,0x16362004,1,256,144))
update=op('UpdateTexture',I,P,P,P,I)
copy=op('RenderCopy',I,P,P,P,P)
present=op('RenderPresent',None,P)
poll=op('PollEvent',I,P)
s.SDL_ShowCursor(0)
frame=bytearray(256*144)
ready=False
frames=0
sent=0
keys=queue.SimpleQueue()
wake_r,wake_w=os.pipe2(os.O_NONBLOCK|os.O_CLOEXEC)
def wake():
    try:os.write(wake_w,b'1')
    except BlockingIOError:pass
def wait_input(timeout):
    inputs=[wake_r]+[v[0] for v in devices.values()]
    if wake_r in select.select(inputs,[],[],timeout)[0]:
        try:os.read(wake_r,4096)
        except BlockingIOError:pass
# The signed .nx packer inlines both adapters and the scene data here.
# @motion
def conn(timeout=2):return HTTPConnection('127.0.0.1',port,timeout=timeout)
def stream():
    global ready,frames,port,engine_issue
    prepare24()
    while True:
        if port==8898 and backend.poll() is not None:
            print('FlipCTL 24 stopped, switching back to 862',flush=True)
            engine_issue=True
            port=8899
            os.environ.pop('FLOPANX_CTL',None)
        c=conn(12)
        try:
            c.request('GET','/stream')
            res=c.getresponse()
            if res.status!=200:raise ValueError(res.status)
            while True:
                x,y,w,h=struct.unpack('<HHHH',res.read(8))
                if not w or not h:continue
                if x+w>256 or y+h>144: raise ValueError('bad rectangle')
                data=res.read(w*h)
                if len(data)!=w*h:raise EOFError()
                if w==256:frame[y*256:(y+h)*256]=data
                else:
                    for j in range(h):
                        n=256*(y+j)+x
                        frame[n:n+w]=data[j*w:(j+1)*w]
                frames+=1
                ready=True
                wake()
        except Exception as e:
            ready=False
            wake()
            print('waiting for FlipCTL',e,flush=True)
            time.sleep(1)
        finally:c.close()
def send():
    global sent
    while True:
        key,down=keys.get()
        c=conn(1)
        try:
            c.request('POST','/input',json.dumps(dict(key=key,down=down)),{'Content-Type':'application/json'})
            res=c.getresponse()
            if res.status==200 and res.read().strip()==b'ok':sent+=1
        except (OSError,HTTPException):pass
        finally:c.close()

def battery():
    for path in glob.glob('/sys/class/power_supply/*/capacity'):
        try:
            if Path(path).with_name('type').read_text().strip()=='Battery':
                return str(int(Path(path).read_text()))+'%'
        except Exception:pass
    return ''
def palette(tint):
    return (bytes(g*19//255 if tint else g for g in range(256)),
            bytes(g*142//255 if tint else g for g in range(256)))
pixels=bytearray(b'\x00\x00\x00\xff'*(256*144))
pixel_ptr=C.addressof(C.c_char.from_buffer(pixels))
lut=palette(True)
tint=True
mapping={103:'up',108:'down',105:'left',106:'right',28:'ok',1:'back',14:'back',15:'appsw',
         304:'back',305:'ok',307:'run',308:'view',310:'esc',311:'edit',312:'ptt',313:'power',314:'appsw',315:'menu',
         544:'up',545:'down',546:'left',547:'right'}
keyboard={67:'ota',82:'up',81:'down',80:'left',79:'right',40:'ok',41:'back',42:'back',43:'appsw',44:'menu',58:'esc',59:'view',60:'power',61:'edit',62:'run'}
areas=[('esc', 0.3411, 0.6301, 0.053, 0.053), ('view', 0.3987, 0.6301, 0.053, 0.053), ('power', 0.4564, 0.6301, 0.053, 0.053), ('edit', 0.514, 0.6301, 0.053, 0.053), ('run', 0.5716, 0.6301, 0.053, 0.053), ('up', 0.7106, 0.3105, 0.045, 0.085), ('left', 0.6636, 0.399, 0.045, 0.086), ('ok', 0.7106, 0.399, 0.045, 0.086), ('right', 0.7576, 0.399, 0.045, 0.086), ('down', 0.7106, 0.4885, 0.045, 0.085), ('appsw', 0.6596, 0.5535, 0.0615, 0.0811), ('back', 0.778, 0.5655, 0.0515, 0.0969), ('ptt', 0.2255, 0.1536, 0.071, 0.034)]
import cairo, math
threading.Thread(target=wifi.serve, daemon=True).start()
base=Path(__file__).parent
pref=Path.home()/'.flopa-device'
case=pref.exists()
page='live'
dirty=True
confirm=0
held=set()
targets=[]
jobs=queue.Queue()
busy=False
net=[]
catalog=[]
installed=[]
index=0
note=''
ssid=''
password=''
visible=shift=symbols=False
orange=0xff881c
paper=0xfff8e9
mute=0xbaa995
slate=0x312c29
ink=0x171513
bg=cairo.ImageSurface(cairo.FORMAT_ARGB32,1280,720)
ctx=cairo.Context(bg)
layer=check(op('CreateTexture',P,P,I,I,I,I)(ren,0x16362004,1,1280,720))
op('SetTextureBlendMode',I,P,I)(layer,1)
photo=cairo.ImageSurface.create_from_png(str(base/'device.png'))
screen=(I*4)(432,215,373,212)
def color(v):
    ctx.set_source_rgb((v>>16)/255,(v>>8&255)/255,(v&255)/255)
def box(x,y,w,h,fill,r=16):
    color(fill)
    ctx.new_path()
    for i,(cx,cy) in enumerate(((x+w-r,y+r),(x+w-r,y+h-r),(x+r,y+h-r),(x+r,y+r))):
        ctx.arc(cx,cy,r,(i-1)*math.pi/2,i*math.pi/2)
    ctx.close_path()
    ctx.fill()
def text(x,y,value,size=26,fill=paper,maxw=1180,center=False,bold=True):
    ctx.select_font_face('DejaVu Sans',0,int(bold))
    ctx.set_font_size(size)
    color(fill)
    value=str(value).replace(chr(0),'')
    if ctx.text_extents(value)[4]>maxw:
        while value and ctx.text_extents(value+'…')[4]>maxw:value=value[:-1]
        value+='…'
    ctx.move_to(x-(ctx.text_extents(value)[4]/2 if center else 0),y+size*.35)
    ctx.show_text(value)
def hit(key,x,y,w,h):targets.append((key,x,y,w,h))
def btn(key,title,x,y,w,h,hot=False,size=25):
    box(x,y,w,h,orange if hot else slate)
    text(x+w/2,y+h/2,title,size,ink if hot else paper,w-12,True)
    hit(key,x,y,w,h)
def top(title):
    text(42,54,title,36,orange,748)
    text(1050,54,battery(),24,mute,100,True)
    btn('close','CLOSE',1116,21,130,65,False,21)
def drawcase():
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_CLEAR)
    ctx.rectangle(*screen)
    ctx.fill()
    ctx.restore()
    ctx.save()
    ctx.translate(0,22)
    ctx.scale(.625,.625)
    ctx.set_source_surface(photo,0,0)
    ctx.paint()
    ctx.restore()
    text(42,47,'flopaNX  /  0.8',21,orange)
    text(1150,47,battery(),23,paper,105,True)
    btn('wifi','WI-FI',36,626,180,69,False,24)
    btn('apps','CATALOG',232,626,215,69,False,24)
    btn('menu','+   CONTROLS',792,626,240,69,False,23)
    btn('case','FULL LCD',1048,626,196,69,True,23)
    hit('case',*screen)
    for k,x,y,w,h in areas:
        hit(k,x*1280-2,22+y*675-4,w*1280+4,h*675+8)
def controls():
    top('flopaNX   /   0.8     ·     FlipCTL '+('24' if port==8898 else '862  (fallback)'))
    for k,title,x,y in [('up','▲',166,127),('left','◀',36,241),('ok','OK',166,241),('right','▶',296,241),('down','▼',166,355)]:
        btn(k,title,x,y,120,104,k=='ok',31)
    for i,(k,title) in enumerate([('wifi','WI-FI'),('apps','CATALOG'),('case','FULL LCD' if case else 'FLIPPER VIEW'),('tone','LCD TONE'),('back','BACK'),('appsw','SWITCH APP')]):
        btn(k,title,462+(i%3)*264,127+i//3*114,250,101,i<3,24)
    btn('shell','>_  TERMINAL',462,355,250,104,True,23)
    btn('desktop','DESKTOP',726,355,250,104,True,23)
    btn('off','TAP AGAIN' if confirm else 'SHUT DOWN',990,355,250,104,bool(confirm),23)
    btn('ocean','AQUARIUM',462,470,250,67,False,22)
    btn('ambient','IDLE   '+('ON' if ambient else 'OFF'),726,470,250,67,ambient,22)
    btn('ota','UPDATES',990,470,250,67,False,22)
    text(39,516,'FLIPPER BUTTONS',19,mute)
    for i,k in enumerate(['esc','view','power','edit','run']):
        btn(k,k.upper(),36+244*i,550,231,124)
def listing():
    wireless=page=='wifi'
    data=net if wireless else (installed if page=='installed' else catalog)
    top('WI-FI' if wireless else 'APPS   /   '+('INSTALLED' if page=='installed' else 'CATALOG'))
    btn('refresh','RESCAN' if wireless else 'REFRESH',802,21,165,65,False,21)
    text(42,124,note or ('Choose a network' if wireless else 'Official FlipCTL catalog'),25,orange if busy else mute,1190,False,False)
    if busy:
        box(36,147,1208,5,slate,2)
        box(36+int(1030*(1-math.cos(now()*3))*.5),147,178,5,orange,2)
    for j,item in enumerate(data[index:index+5]):
        y=168+j*86
        if wireless:
            active,signal,name,sec=item
            detail=str(signal)+'%     '+(sec or 'OPEN')
            action='ONLINE' if active else 'JOIN'
        else:
            name=item['name']
            detail=(item.get('folder') or item.get('location') or '')+'    '+item.get('size','')
            action='RUN' if page=='installed' else ('INSTALLED' if item.get('installed') else 'INSTALL')
        box(36,y,1208,76,slate)
        text(60,y+38,name,26,paper,560)
        text(652,y+38,detail,21,mute,364,False,False)
        text(1130,y+38,action,23,orange,208,True)
        hit('row'+str(index+j),36,y,1208,76)
    btn('prev','◀',36,618,104,75)
    text(220,656,str(index//5+1)+' / '+str(max(1,(len(data)+4)//5)),24,paper,150,True)
    btn('next','▶',302,618,104,75)
    if not wireless:btn('installed' if page=='apps' else 'apps','INSTALLED' if page=='apps' else 'CATALOG',687,618,254,75)
    btn('apps' if wireless else 'wifi','CATALOG' if wireless else 'WI-FI',960,618,284,75,True)
def passkeys():
    top('JOIN   /   '+ssid)
    box(36,103,986,80,slate)
    masked=password if visible else '•'*len(password)
    text(58,143,(masked[-40:] or 'Password'),30,paper if password else mute,935)
    btn('show','HIDE' if visible else 'SHOW',1036,103,208,80)
    text(40,219,note or 'Tap the keys below to enter your Wi-Fi password.',23,mute,1070,False,False)
    text(1186,219,str(len(password)),22,orange,92,True)
    layout=['1234567890','qwertyuiop','asdfghjkl','zxcvbnm,.']
    if symbols:layout=['!@#$%^&*()','-_=+[]{}<>',';:/?'+chr(92)+'|~'+chr(96)+chr(34)+chr(39),',.12345678']
    for j,line in enumerate(layout):
        for i,k in enumerate(line.upper() if shift else line):
            btn('char'+k,k,36+122*i+(10-len(line))*61,252+89*j,110,79,False,34)
    for k,t,x,w,on in [('cancel','BACK',36,151,False),('shift','SHIFT',199,165,shift),('symbols','ABC' if symbols else '#+=',376,145,symbols),('char ','SPACE',533,218,False),('erase','DELETE',763,196,False),('join','CONNECT',971,273,True)]:
        btn(k,t,x,612,w,84,on,24)
def refresh_layer():
    targets.clear()
    color(ink)
    ctx.paint()
    if page=='menu':controls()
    elif page=='pass':passkeys()
    elif page!='live':listing()
    elif case:drawcase()
    elif not ready:
        text(640,306,'flopaNX',58,orange,1170,True)
        text(640,387,'Waiting for FlipCTL…',29,paper,1180,True)
        hit('menu',0,0,1280,245)
    bg.flush()
    if update(layer,None,C.addressof(C.c_char.from_buffer(bg.get_data())),5120)<0:raise RuntimeError(err())
def paint_lcd(buf,dst):
    pixels[0::4]=buf.translate(lut[0])
    pixels[1::4]=buf.translate(lut[1])
    pixels[2::4]=buf
    if update(tex,None,pixel_ptr,1024)<0:raise RuntimeError(err())
    copy(ren,tex,None,dst)

def draw(redraw):
    if aquarium:
        buf=ocean.render(startup)
        paint_lcd(buf,screen if case else None)
        if case:
            if redraw:refresh_layer()
            copy(ren,layer,None,None)
    elif redraw:
        if page!='live' or case or not ready:refresh_layer()
        else:targets.clear()
    if not aquarium:
        if page=='live' and ready:
            paint_lcd(frame[:],screen if case else None)
        if page!='live' and now()<slide_end:
            # Move the cached surface, keeping text sharp and the event loop live.
            delta=int(42*((slide_end-now())/.14)**3)
            op('SetRenderDrawColor',I,P,I,I,I,I)(ren,23,21,19,255)
            op('RenderClear',I,P)(ren)
            copy(ren,layer,None,(I*4)(0,delta,1280,720))
        elif page!='live' or case or not ready:copy(ren,layer,None,None)
    present(ren)
    if (ready or (startup and not engine_done and now()-ocean.start>15)) and 'NX_READY' in os.environ:Path(os.environ.pop('NX_READY')).touch()
def tap(x,y):
    if aquarium:return 'ok'
    for k,l,u,w,h in targets:
        if l<=x<l+w and u<=y<u+h:return k
    if page=='live' and not case:
        if 110<y<235 and desktop_target('ok'):return 'desktop'
        if y>=580:return ['esc','view','power','edit','run'][min(4,x//256)]
        return 'menu' if y<175 else ('back' if x<350 else 'ok')
    if page=='live' and y<120:return 'menu'
def remote(url,body=None):
    c=conn(150 if body else 26)
    try:
        if body:c.request('POST','/apps/'+url,json.dumps(body),{'Content-Type':'application/json'})
        else:c.request('GET','/apps.json')
        res=c.getresponse()
        return json.loads(res.read())
    finally:c.close()
def worker(kind,param):
    try:
        if kind=='scan':result=wifi.networks()
        elif kind=='connect':
            wifi.join(*param)
            result=wifi.networks(False)
        elif kind in ('install','run'):
            result=remote(kind,param)
            if not result.get('ok'):raise wifi.Problem(result.get('said','Request failed.'))
        else:result=remote('list')
        jobs.put((kind,result,None))
    except wifi.Problem as e:jobs.put((kind,None,str(e)))
    except Exception as e:
        print(kind,type(e).__name__,flush=True)
        jobs.put((kind,None,'Request timed out. Check Wi-Fi and try again.'))
    finally:wake()
last_list=-100
def start(kind,status,param=None):
    global note,busy,work_page
    if busy:return
    work_page=page;busy=True
    note=status
    threading.Thread(target=worker,args=(kind,param),daemon=True).start()
def results():
    global dirty,busy,note,net,installed,catalog,page,index,last_list
    try:kind,data,failure=jobs.get_nowait()
    except queue.Empty:return
    dirty=True
    busy=False
    if failure:note=failure;return
    if kind in ('scan','connect'):
        net=data
        index=0
        name=next((r[2] for r in net if r[0]),None)
        note=('Connected to '+name) if name else ('Choose a network' if net else 'No networks found. Tap RESCAN.')
    elif kind=='run':
        if page=='installed':page='live'
    elif kind=='install':
        last_list=-100
        for item in catalog:
            if item['path']==install_path:item['installed']=True
        note=data.get('said','Installed. Open INSTALLED to run.')
    else:
        catalog=data.get('offered',[])
        installed=data.get('installed',[])
        if not data.get('error'):last_list=now()
        note='Catalog unavailable. Check Wi-Fi and the system clock.' if data.get('error') else ''
def listing_open(name,force=False):
    global page,index,net,note
    page=name
    index=0
    if busy:return
    if name=='wifi':
        net=[]
        start('scan','Looking for Wi-Fi networks…')
    elif not force and now()-last_list<45:note=''
    else:start('list','Loading apps from FlipCTL…')
def select_row(i):
    global page,note,ssid,shift,visible,symbols,password,install_path
    if page=='wifi':
        active,_,ssid,sec=net[i]
        if active:note='Connected to '+ssid;return
        try:key=wifi.mode(sec)
        except wifi.Problem as e:note=str(e);return
        if key in ('','owe'):start('connect','Connecting to '+ssid+'…',(ssid,''))
        else:
            page='pass'
            shift=visible=symbols=False
            password=note=''
    elif page=='installed':start('run','Starting '+installed[i]['name']+'…',{'key':installed[i]['key']})
    else:
        item=catalog[i]
        if item.get('installed'):listing_open('installed');return
        install_path=item['path']
        start('install','Installing '+item['name']+'…',{'path':install_path})
terminal=None
term_visible=False
def term_command(cmd):
    global terminal,term_visible
    if terminal is None or terminal.poll() is not None:
        if cmd!='show':return
        terminal=subprocess.Popen(['/usr/bin/python3','-u',str(base/'terminal.py')],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        os.set_blocking(terminal.stdout.fileno(),False)
    else:
        try:
            terminal.stdin.write((cmd+'\n').encode())
            terminal.stdin.flush()
        except BrokenPipeError:
            term_visible=False
            return
    if cmd=='show':term_visible=True
def term_state():
    global term_visible,dirty
    if term_visible and terminal is not None:
        if terminal.poll() is not None or terminal.stdout.read():
            term_visible=False
            op('RaiseWindow',None,P)(win)
            dirty=True
# The remote stream has no screen identifier. Match only the labels on the
# 862 home page or its selected bold first row, never a generic Run button.
import zlib
def desktop_target(key):
    if not ready:return False
    if port==8898:
        if key not in ('ok','run'):return False
        x,y,w,h,crc=25,28,110,14,0xae572ba4
    elif key=='run':x,y,w,h,crc=211,133,40,9,0x62764610
    elif key=='ok':x,y,w,h,crc=25,28,110,14,0x07a6a18b
    else:return False
    label=b''.join(frame[i*256+x:i*256+x+w] for i in range(y,y+h))
    return zlib.crc32(label)==crc
desk=None
on_desk=False
mouse=None
pending=0
def unmanaged(focus=False):
    # Keep the fixed LCD outside Openbox management so focus changes cannot
    # trigger SDL's automatic full-screen unmap/remap during desktop swaps.
    buf=C.create_string_buffer(256)
    op('GetVersion',None,P)(buf)
    if not op('GetWindowWMInfo',I,P,P)(win,buf):return
    if struct.unpack_from('i',buf,4)[0]!=2:return
    display,xid=struct.unpack_from('LL',buf,8)
    x=C.CDLL('libX11.so.6')
    x.XChangeWindowAttributes.argtypes=[P,C.c_ulong,C.c_ulong,P]
    x.XSync.argtypes=[P,I]
    # XSetWindowAttributes.override_redirect is at offset 88 on LP64.
    attrs=C.create_string_buffer(160)
    struct.pack_into('i',attrs,88,1)
    x.XMoveWindow.argtypes=[P,C.c_ulong,I,I]
    x.XRaiseWindow.argtypes=[P,C.c_ulong]
    if focus:
        x.XMoveWindow(display,xid,0,0)
        x.XRaiseWindow(display,xid)
        x.XSetInputFocus.argtypes=[P,C.c_ulong,I,C.c_ulong]
        x.XSetInputFocus(display,xid,2,0)
    else:
        x.XChangeWindowAttributes(display,xid,1<<9,attrs)
        x.XMoveWindow(display,xid,-2000,-2000)
    x.XSync(display,0)
def restore():
    global dirty,on_desk,pending,pointer
    if mouse:mouse.reset()
    on_desk=False
    pending=0
    pointer=None
    unmanaged(True)
    s.SDL_ShowCursor(0)
    dirty=True
def desktop_command(cmd):
    global desk,on_desk,mouse,page,pending
    if cmd=='show':
        for k in list(held):event(k,False)
        page='live'
        try:
            if mouse is None:
                from pointer import Pointer
                mouse=Pointer()
            mouse.reset()
        except Exception as e:print('Desktop pointer',e)
        on_desk=True
        pending=now()+10
        s.SDL_ShowCursor(1)
        unmanaged()
        if desk is None or desk.poll() is not None:
            desk=subprocess.Popen(['/usr/bin/python3','-u',str(base/'desktop.py')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,bufsize=0)
            os.set_blocking(desk.stdout.fileno(),False)
            return
    if cmd=='hide':pending=now()+2
    try:desk.stdin.write((cmd+'\n').encode())
    except (BrokenPipeError,OSError):restore()
def desktop_state():
    global pending
    if desk.poll() is not None or (pending and now()>pending):
        if desk.poll() is None:desk.terminate()
        restore()
        return
    msg=desk.stdout.read() or b''
    if b'HIDE' in msg:restore()
    elif b'READY' in msg:pending=0
    if mouse and on_desk:mouse.tick()
def desktop_input(fd,kind,c,v):
    if kind==1 and v==1 and c in (315,307,308):
        desktop_command({315:'hide',307:'keys',308:'menu'}[c])
        return
    if mouse is None:return
    if kind==3:mouse.axis(fd,c,v)
    if kind==1 and v in (0,1):
        if c in (305,304):mouse.button(1 if c==305 else 3,v)
        if v:mouse.keys.add(c)
        else:mouse.keys.discard(c)

def nx_target():
    import zlib
    def crc(x,y,w,h):
        return zlib.crc32(b''.join(frame[i*256+x:i*256+x+w] for i in range(y,y+h)))
    if port==8898:
        # Settings > System, English, with or without the OS Profiles row.
        return ready and crc(3,14,79,11)==0x0f40a8f4 and any(
            crc(6,y,109,14)==0x29b7f6b7 for y in range(30,124,21))
    # FlipCTL 862: Settings breadcrumb and the bold, selected Update FlipperOS.
    return ready and crc(3,14,46,11)==0x99a50294 and any(
        crc(24,y,106,14)==0xfb43d8b6 for y in range(31,130,21))

def event(k,d):
    global dirty,ambient,aquarium,startup,page,last_action
    if not k:return
    last_action=now()
    if aquarium:
        if startup and not engine_done:
            if d and k=='back':abandon.set()
            return
        if not startup and k in ('left','right'):
            ocean.speed=({'left':78,'right':-78}[k] if d else 0)
            ocean.next=0
            return
        if d:
            aquarium=startup=False
            dirty=True
            if k=='menu':original_event(k,True)
        return
    if d and k=='ambient':
        ambient=not ambient
        try:
            if ambient:no_idle.unlink(missing_ok=True)
            else:no_idle.touch()
        except OSError:pass
        dirty=True
        return
    if d and k=='ocean':
        enter_ocean()
        return
    live=globals().get('page','live')=='live' and not globals().get('overlay')
    if d and not globals().get('on_desk') and not globals().get('term_visible') and (
        k=='ota' or (k=='ok' and live and nx_target())):
        for key in list(held): original_event(key,False)
        try:
            import nxui
            if nxui.show(globals()):os._exit(71)
        except Exception:
            import traceback
            traceback.print_exc()
        dirty=True
        return
    original_event(k,d)

def original_event(k,d):
    global dirty,lut,tint,confirm,case,page,note,password,visible,shift,symbols,index
    if not k or on_desk:return
    if not d:
        if k in held: keys.put((k,False));held.discard(k)
        return
    if not term_visible and (k=='desktop' or (page=='live' and desktop_target(k)) or (page=='menu' and k=='run' and desktop_target(k))):
        desktop_command('show')
        return
    if page=='live' and k in ('left','right','up','down','ok','back','esc','view','appsw','run','power','edit','ptt') and not term_visible:
        if ready and k not in held:
            keys.put((k,True))
            held.add(k)
        return
    dirty=True
    if term_visible:
        term_command({'menu':'hide','view':'keys'}.get(k,k))
        return
    if k=='shell':
        page='live'
        for key in list(held):event(key,False)
        term_command('show')
        return
    if k=='off':
        if confirm>now() and not test:
            subprocess.Popen(['systemctl','poweroff'])
        else:confirm=now()+4
        return
    confirm=0
    if k in ('menu','close'):
        page='menu' if page=='live' else 'live'
        password=''
        visible=False
        return
    if page=='pass':
        if k.startswith('char') and len(password)<64:password+=k[4:];note=''
        elif k in ('cancel','back'):password='';page='wifi';note=''
        elif k=='show':visible=not visible
        elif k=='shift':shift=not shift
        elif k=='symbols':symbols=not symbols
        elif k=='erase':password=password[:-1];note=''
        elif k in ('join','ok'):
            if not password:note='Enter the network password.';return
            page='wifi'
            visible=False
            start('connect','Connecting to '+ssid+'…',(ssid,password))
            password=''
        return
    if page in ('wifi','apps','installed'):
        if k=='back':page='menu';return
        if busy:return
        if k=='refresh':listing_open(page,True);return
        if k.startswith('row'):select_row(int(k[3:]));return
        if k in ('left','prev'):index=max(0,index-5);return
        if k in ('right','next'):
            if index+5<len(net if page=='wifi' else installed if page=='installed' else catalog):index+=5
            return
        if k not in ('wifi','apps','installed'):return
    if k in ('wifi','apps','installed'):
        if not busy:listing_open(k)
        else:page=work_page
        return
    if k=='case':
        case=not case
        try:
            if case:pref.touch()
            else:pref.unlink(missing_ok=True)
        except OSError:pass
        page='live'
        return
    if k=='tone':
        tint=not tint;lut=palette(tint);return
    if not ready:return
    page='live'
    if k not in held:keys.put((k,True));held.add(k)
devices={}
def scan():
    for file in glob.glob('/dev/input/event*'):
        if file in devices:continue
        try:
            name=Path('/sys/class/input',Path(file).name,'device/name').read_text().strip()
            if not any(t in name.lower() for t in ('joy','nintendo','gamepad','switch lite','sio','pro controller')):continue
            f=os.open(file,os.O_RDONLY|os.O_NONBLOCK)
            devices[file]=(f,{})
            print('input',name,file,flush=True)
        except OSError:pass
def readpads():
    for file,(fd,axes) in list(devices.items()):
        try:
            data=os.read(fd,24*128)
            if not data:raise OSError()
            for _,_,kind,c,v in struct.iter_unpack('llHHi',data):
                if on_desk:
                    desktop_input(fd,kind,c,v)
                    continue
                if kind==1 and v in (0,1):event(mapping.get(c),bool(v))
                if kind==3 and c in (16,17):
                    last=axes.get(c)
                    n=('left' if c==16 else 'up') if v<0 else ('right' if c==16 else 'down') if v>0 else None
                    if n!=last:event(last,False);event(n,True);axes[c]=n
        except BlockingIOError:pass
        except OSError:
            if on_desk and mouse:mouse.reset()
            os.close(fd);del devices[file]
            for k in list(held):event(k,False)
def enter_ocean():
    global dirty,page,aquarium
    for k in list(held):original_event(k,False)
    page='live'
    ocean.reset()
    aquarium=dirty=True

def at_home():
    # Static CPU widget on the native animated Desktop idle screen only.
    return port==8898 and zlib.crc32(b''.join(frame[i*256+167:i*256+234] for i in range(42,52)))==0xda7510b9

no_idle=Path.home()/'.flopanx-no-idle'
ambient=not no_idle.exists()
ocean=Ocean()
startup=aquarium=True
last_action=now()
pulse=0
last_page='live'
slide_end=0
slide_frame=0
# Terminals opened by this session must send Python scripts to the same
# runtime as the editor. The system-wide 0.7 command remains unchanged.
cli=runtime/'flopa-run'
cli.write_text(Path('/usr/local/bin/flopa-run').read_text().replace(
    "sys.path.insert(0,'/usr/local/share/flopa')","sys.path.insert(0,"+repr(str(runtime))+")"))
cli.chmod(0o700)
os.environ['PATH']=str(runtime)+os.pathsep+os.environ.get('PATH','/usr/bin:/bin')
for fun in (stream,send):threading.Thread(target=fun,daemon=True).start()
ev=C.create_string_buffer(64)
nextscan=0
prev=-1
was_ready=False
next_battery=0
pointer=None
while True:
    if now()>nextscan:scan();nextscan=now()+3
    if now()>next_battery:
        next_battery=now()+20
        if page!='live' or case:dirty=True
    if ready!=was_ready:
        was_ready=ready
        dirty=True
    term_state()
    readpads()
    if on_desk:
        desktop_state()
        if on_desk:
            while poll(ev):pass
            wait_input(.012 if devices else .045)
            continue
    while poll(ev):
        typ=struct.unpack_from('I',ev)[0]
        if typ==0x100:sys.exit(0)
        if typ==0x200:dirty=True
        if typ in (0x300,0x301) and ev.raw[13]==0:
            event(keyboard.get(struct.unpack_from('i',ev,16)[0]),typ==0x300)
        if typ==0x401:
            x,y=struct.unpack_from('ii',ev,20)
            pointer=tap(max(0,min(1279,x)),max(0,min(719,y)))
            # The LCD must receive the matching release before switching X11
            # windows. Otherwise SDL retains a pressed mouse button and eats
            # the first tap on returning from the desktop.
            if pointer=='desktop' or (pointer=='run' and page in ('menu','live') and not term_visible and desktop_target('run')):
                pointer='desktop'
            else:event(pointer,True)
        if typ==0x402:
            if pointer=='desktop':event('desktop',True)
            else:event(pointer,False)
            pointer=None
    if on_desk:continue
    results()
    if confirm and now()>confirm:confirm=0;dirty=True
    if term_visible:
        wait_input(.018)
        continue
    if startup and ready and now()-ocean.start>(3.6 if engine_issue else 1.8):
        startup=aquarium=False
        last_action=now()
        dirty=True
    if not aquarium and ambient and ready and page=='live' and not held and now()-last_action>60:
        if at_home():enter_ocean()
        else:last_action=now()
    if busy and page in ('wifi','apps','installed') and now()>pulse:
        pulse=now()+.07
        dirty=True
    if page!=last_page:
        last_page=page
        slide_end=now()+.14 if page!='live' else 0
        dirty=True
    slide=bool(slide_end and now()>=slide_frame)
    if slide:
        slide_frame=now()+.02
        if now()>=slide_end:slide_end=0
    if dirty or slide or (aquarium and now()>=ocean.next) or (not aquarium and page=='live' and prev!=frames):
        # Remember the frame we actually painted. A frame received during
        # SDL_RenderPresent must not be discarded.
        shown=frames
        draw(dirty or prev==-1)
        dirty=False;prev=shown
    wait_input(.018 if aquarium else (.004 if not devices else .008))
