#!/usr/bin/python3
"""flopaNX, SDL2 frontend for the original FlipCTL panel protocol."""
import ctypes as C, threading, time, struct, queue, os, sys, json, glob, subprocess
from http.client import HTTPConnection, HTTPException
import select
from collections import deque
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
        if home_restart.is_set():
            home_restart.clear()
            if backend:
                try:backend.wait(timeout=2)
                except subprocess.TimeoutExpired:backend.kill()
            os.environ.pop('FLOPANX_CTL',None)
            port=8899
            ready=False
            prepare24()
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
                if home_restart.is_set():break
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
         307:'run',308:'view',310:'esc',311:'edit',312:'ptt',313:'power',314:'appsw',315:'menu',
         544:'up',545:'down',546:'left',547:'right'}
keyboard={69:'ota',82:'up',81:'down',80:'left',79:'right',40:'ok',41:'back',42:'back',43:'appsw',44:'menu',58:'esc',59:'view',60:'power',61:'edit',62:'run'}
areas=[('esc', 0.3411, 0.6301, 0.053, 0.053), ('view', 0.3987, 0.6301, 0.053, 0.053), ('power', 0.4564, 0.6301, 0.053, 0.053), ('edit', 0.514, 0.6301, 0.053, 0.053), ('run', 0.5716, 0.6301, 0.053, 0.053), ('up', 0.7106, 0.3105, 0.045, 0.085), ('left', 0.6636, 0.399, 0.045, 0.086), ('ok', 0.7106, 0.399, 0.045, 0.086), ('right', 0.7576, 0.399, 0.045, 0.086), ('down', 0.7106, 0.4885, 0.045, 0.085), ('appsw', 0.6596, 0.5535, 0.0615, 0.0811), ('back', 0.778, 0.5655, 0.0515, 0.0969), ('ptt', 0.2255, 0.1536, 0.071, 0.034)]
# @pixels
import cairo, math, skin, filemanager, pyapps, display
external=display.Display()
import sshpanel, monitor, setup_view
wizard=setup_view.Setup()
radio_panel=monitor.Monitor()
term_monitor=False
term_authorize=False
ssh=sshpanel.Manager()
ssh_previous=''
# Seed independently so one unavailable folder cannot prevent panel startup.
for install in (pyapps.install_drop, pyapps.install_store, pyapps.install_usb):
    try:
        install()
    except (OSError,ValueError) as exc:
        print(install.__name__,exc,flush=True)
drop_status=''
files=filemanager.Files(wake)
files_return='live'
threading.Thread(target=wifi.serve, daemon=True).start()
base=Path(__file__).parent
version_label=os.environ.get('NX_VERSION','0.18.4')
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
orange=skin.amber
paper=skin.paper
mute=0xbaa995
slate=0x312c29
ink=skin.ink
bg=cairo.ImageSurface(cairo.FORMAT_ARGB32,1280,720)
ctx=cairo.Context(bg)
layer=check(op('CreateTexture',P,P,I,I,I,I)(ren,0x16362004,1,1280,720))
op('SetTextureBlendMode',I,P,I)(layer,1)
photo=cairo.ImageSurface.create_from_png(str(base/'device.png'))
screen=(I*4)(432,215,373,212)
def color(v):
    ctx.set_source_rgb((v>>16)/255,(v>>8&255)/255,(v&255)/255)
def box(x,y,w,h,fill,r=16):
    skin.rect(ctx,x,y,w,h,fill,min(12,r))
def text(x,y,value,size=26,fill=paper,maxw=1180,center=False,bold=True):
    skin.label(ctx,x,y,value,round(size*1.41),fill,maxw,center,bold)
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
    text(42,47,'flopaNX  /  '+version_label,21,orange)
    text(1150,47,battery(),23,paper,105,True)
    btn('wifi','WI-FI',36,626,180,69,False,24)
    btn('apps','CATALOG',232,626,215,69,False,24)
    btn('menu','+   CONTROLS',792,626,240,69,False,23)
    btn('case','FULL LCD',1048,626,196,69,True,23)
    hit('case',*screen)
    for k,x,y,w,h in areas:
        hit(k,x*1280-2,22+y*675-4,w*1280+4,h*675+8)
quick=[('wifi','Wi-Fi'),('apps','Catalog'),('shell','Terminal'),('ota','Updates'),('ocean','Aquarium'),('off','Power')]
extra=[('desktop','Desktop'),('case','Flipper view'),('tone','LCD tone'),('ambient','Idle'),('pad:appsw','Switch app'),('remote','Controls')]
# Draw one pictogram per action. The button foreground inverts with focus.
icons=[
 ('00011111000','01111111110','11000000011','00011111000','01111111110','01000000010','00001110000','00010001000','00000000000','00000100000'),
 ('00011111000','01100100110','10001000001','11100100111','10011111001','10000100001','10000100001','10000100001','01100100110','00011111000'),
 ('10000000000','11000000000','01100000000','00110000000','00011000000','00110000000','01100000000','11000000000','10000000000','00000111111'),
 ('00000100000','00000100000','00000100000','00100100100','00010101000','00001110000','00000100000','10000000001','10000000001','01111111110'),
 ('00001000000','00011110000','00100001001','01000000101','10010000011','10000000011','01000000101','00100001001','00011110000','00001000000'),
 ('00000100000','00100100100','01000100010','10000100001','10000100001','10000000001','10000000001','01000000010','00100000100','00011111000')]
cursor=0
more=False
chosen=0
def px(*args):skin.label(ctx,*args)
def block(*args):skin.rect(ctx,*args)
def footer(items,light=False):
    bg,fg=(orange,ink) if light else (ink,paper)
    block(0,612,1280,108,bg)
    block(25,615,1230,4,ink if light else orange)
    for k,x,w,key,title in items:
        block(x,644,50,48,ink if light else orange,10)
        px(x+25,667,key,38,orange if light else ink,48,True)
        px(x+64,667,title,37,fg,w-68)
        hit(k,x-8,625,w,91)

def controls():
    block(0,0,1280,720,0xff9003)
    block(0,0,1280,77,0)
    skin.art(ctx,'quick',(26,7,125,80),20,6,102,65)
    px(133,37,'flopaNX',54,orange)
    px(390,38,version_label+'   /   FlipCTL '+('24' if port==8898 else '862 fallback'),33,orange)
    skin.battery(ctx,battery())
    if ssh.state['state']=='on':
        block(856,10,205,56,orange,10)
        px(958,38,'SSH  ON  >',35,ink,190,True)
        hit('ssh-card',850,0,222,77)
    skin.art(ctx,'quick',(0,99,557,720),0,78,423,532)
    for i,(k,title) in enumerate(extra if more else quick):
        x,y=472+(i%2)*396,115+(i//2)*162
        on=i==cursor
        fg=orange if on else ink
        block(x,y,367,139,ink,18)
        if not on:block(x+5,y+5,357,129,orange,14)
        if on:
            for j in range(7):
                block(x-27,y+45+j*7,(4-abs(j-3))*5,7,ink)
        if not more:
            for r,line in enumerate(icons[i]):
                for col,v in enumerate(line):
                    if v=='1':block(x+26+col*6,y+40+6*r,6,6,fg)
        if k=='off' and confirm:title='Confirm?'
        if k=='ambient':title+='  '+('ON' if ambient else 'OFF')
        if k=='case' and case:title='Full LCD'
        px(x+(184 if more else 222),y+68,title,51,fg,320 if more else 246,True)
        hit(k,x,y,367,139)
    block(810,12,249,53,orange,10)
    px(935,38,'HOME  /  Settings',31,ink,224,True)
    hit('home',803,1,263,74)
    if wizard.show_shortcut and not (more and drop_status):
        block(24,527,384,68,ink,12)
        px(216,561,'R   /   Device setup',38,orange,350,True)
        hit('setup',24,527,384,68)
    if more and drop_status:
        block(12,512,439,77,ink,12)
        px(231,551,drop_status,32,orange,415,True)
    footer([('more',34,376,'X','Quick controls' if more else 'More controls'),
            ('files',425,284,'Y','flopaDrop' if more else 'Files'),
            ('ok',720,264,'A','Select'),('close',1000,244,'B','Close')],True)

def remote_controls():
    top('Flipper buttons')
    for k,x,y in [('up',178,115),('left',41,236),('ok',178,236),('right',315,236),('down',178,357)]:
        btn('pad:'+k,k.upper(),x,y,128,112,k=='ok',26)
    for i,k in enumerate(['esc','view','power','edit','run','ptt','appsw','back']):
        btn('pad:'+k,k.upper(),510+i%3*242,115+i//3*121,226,112,False,26)
    btn('close','BACK TO MENU',41,545,1196,108,True,28)

def list_data():
    return net if page=='wifi' else installed if page=='installed' else catalog

def wheel():
    return 4 if page=='wifi' else 3

def listing():
    global chosen,index
    data=list_data()
    chosen=max(0,min(chosen,len(data)-1))
    count=wheel()
    index=chosen//count*count
    wireless=page=='wifi'
    if wireless:
        skin.art(ctx,'wifi',(954,100,718,698),717,92,563,517)
        px(33,46,'flopaNX   /   Wi-Fi',55,orange)
        skin.battery(ctx,battery())
        for j,(active,signal,name,sec) in enumerate(data[index:index+4]):
            y=107+110*j
            on=index+j==chosen
            fg=ink if on else paper
            if on:block(23,y,684,98,orange,13)
            for i in range(4):
                h=11+10*i
                block(46+i*17,y+69-h,13,h,fg)
                if int(signal)<=i*25:block(49+i*17,y+72-h,7,h-6,orange if on else ink)
            px(137,y+47,name,45,fg,317 if active else 430)
            if active:px(460,y+47,'Connected',30,fg,156)
            if sec and sec not in ('--','OPEN'):
                block(647,y+25,22,22,fg,6)
                block(652,y+30,12,16,orange if on else ink,4)
                block(640,y+41,36,29,fg,4)
                block(655,y+49,6,13,orange if on else ink)
            hit('row'+str(index+j),23,y,684,98)
        if not data:
            px(38,269,'Scanning...' if busy else 'No networks found',47,paper,620)
            px(38,333,'Searching nearby Wi-Fi networks' if busy else 'Press Y to scan again',31,mute,620)
        px(35,573,note or 'Select a network',29,orange,535)
        px(588,573,str(chosen+1 if data else 0)+' / '+str(len(data)),29,mute,124)
        # Both left/right and the two touch areas step through lists.
        hit('prev',716,100,273,410)
        hit('next',990,100,290,410)
        if len(data)>4:
            btn('prev','<',737,516,76,71)
            btn('next','>',1184,516,76,71)
        footer([('ok',33,295,'A','Connect'),('monitor',352,301,'X','Monitor'),
                ('refresh',677,285,'Y','Rescan'),('back',1024,236,'B','Back')])
    else:
        block(0,0,1280,78,orange)
        px(33,39,'flopaNX   /   App catalog',54,ink)
        skin.battery(ctx,battery(),fg=ink)
        for i,(k,title) in enumerate([('apps','Browse'),('installed','Installed')]):
            x=36+i*216
            px(x,125,title,40,orange if page==k else paper)
            if page==k:block(x,159,165,6,orange)
            hit(k,x,85,200,90)
        btn('refresh','Refresh',1017,92,218,72,False,24)
        for j,item in enumerate(data[index:index+3]):
            cartridge(j,item,index+j==chosen)
            hit('card'+str(index+j),30+j*412,173,388,371)
        if not data:
            px(640,342,'Loading catalog...' if busy else ('No installed apps' if page=='installed' else 'Catalog unavailable'),52,orange,1140,True)
        if note:px(38,574,note,29,paper,1180)
        elif data:
            item=data[chosen]
            px(38,574,item['name']+'   /   '+str(item.get('size',''))+'    '+str(item.get('folder') or item.get('location') or ''),31,paper,1010)
        px(1115,574,str(chosen+1 if data else 0)+' / '+str(len(data)),29,mute,138)
        action='Run' if page=='installed' else ('Installed' if data and data[chosen].get('installed') else 'Install')
        footer([('ok',30,264,'A',action),('run',319,318,'X','Browse' if page=='installed' else 'Installed'),('prev',654,148,'<','Prev'),('next',813,157,'>','Next'),('back',1030,210,'B','Back')])
    if busy:
        block(28,597,1214,6,skin.brown)
        block(28+int(1036*(1-math.cos(now()*3))*.5),597,178,6,orange)

def cartridge(j,item,selected):
    x=49+412*j
    fg=ink if selected else paper
    shell=orange if selected else 0x463930
    block(x,194,351,329,shell,26)
    block(x+68,200,215,10,ink,6)
    for i in range(3):
        for dx in (0,335):block(x+dx,242+i*23,16,10,ink)
    block(x+27,222,297,179,ink,10)
    name=item['name']
    key=name.lower().replace('-','')
    src=None
    if 'wifi' in key:src=(106,352,390,248)
    elif 'ping' in key:src=(649,351,369,247)
    elif 'browser' in key:src=(1161,351,388,247)
    if src:skin.art(ctx,'apps',src,x+33,228,285,167)
    else:
        # A deterministic monogram for apps without a custom cover.
        for u,v in [(69,274),(260,330),(93,353),(244,261)]:
            block(x+u,v-7,5,19,shell)
            block(x+u-7,v,19,5,shell)
        px(x+175,305,''.join(a[:1].upper() for a in name.split()[:2]) or '?',110,orange,145,True)
    px(x+175,444,name,43,fg,320,True)
    block(x+66,489,219,35,ink,6)
    for n in range(10):block(x+77+20*n,496,13,25,paper)
    if selected:
        for xx,dx in [(x-14,1),(x+357,-1)]:
            for yy,dy in [(180,1),(529,-1)]:
                block(xx if dx>0 else xx-26,yy,34,8,paper)
                block(xx,yy if dy>0 else yy-26,8,34,paper)

def passkeys(owner=None):
    value=owner.value if owner else password
    upper=owner.shift if owner else shift
    special=owner.symbols if owner else symbols
    report=owner and owner.screen=='gpt-pass'
    if report:top('GPT   /   Sudo password')
    elif owner:top('SUDO   /   '+('New password' if owner.screen=='password' else 'Repeat password'))
    else:top('JOIN   /   '+ssid)
    box(36,103,986,80,slate)
    masked=value if not owner and visible else '*'*len(value)
    text(58,143,(masked[-40:] or 'Password'),30,paper if value else mute,935)
    if owner:text(1140,144,'HIDDEN',26,orange,210,True)
    else:btn('show','HIDE' if visible else 'SHOW',1036,103,208,80)
    hint=(owner.message or 'Tap the keys below. Use 12 to 64 characters.') if owner else (note or 'Tap the keys below to enter your Wi-Fi password.')
    if report:hint=owner.message or 'Read SD metadata only. Enter your existing sudo password.'
    text(40,219,hint,23,mute,1070,False,False)
    text(1186,219,str(len(value)),22,orange,92,True)
    layout=['1234567890','qwertyuiop','asdfghjkl','zxcvbnm,.']
    if special:layout=['!@#$%^&*()','-_=+[]{}<>',';:/?'+chr(92)+'|~'+chr(96)+chr(34)+chr(39),',.12345678']
    for j,line in enumerate(layout):
        for i,k in enumerate(line.upper() if upper else line):
            btn('char'+k,k,36+122*i+(10-len(line))*61,252+89*j,110,79,False,34)
    for k,t,x,w,on in [('cancel','BACK',36,151,False),('shift','SHIFT',199,165,upper),('symbols','ABC' if special else '#+=',376,145,special),('char ','SPACE',533,218,False),('erase','DELETE',763,196,False),('join','NEXT' if owner else 'CONNECT',971,273,True)]:
        btn(k,'READ' if report and k=='join' else t,x,612,w,84,on,24)
def refresh_layer():
    targets.clear()
    color(ink)
    ctx.paint()
    if page=='setup':wizard.draw(globals())
    elif page=='monitor':radio_panel.draw(ctx,footer,battery())
    elif page=='ssh':ssh.draw(ctx,footer)
    elif page=='files':files.draw(ctx,hit,footer)
    elif page=='display':external.draw(ctx,hit,footer)
    elif page=='menu':controls()
    elif page=='remote':remote_controls()
    elif page in ('term-opening','term-error'):term_status()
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
def worker(kind,param,ticket):
    try:
        if kind=='drop':
            try:result=pyapps.run(pyapps.install_drop())
            except (OSError,ValueError) as exc:
                print('flopaDrop launch:',exc,flush=True)
                raise wifi.Problem('Check Apps / Local')
        elif kind=='scan':result=wifi.networks()
        elif kind=='connect':
            wifi.join(*param)
            result=wifi.networks(False)
        elif kind in ('install','run'):
            result=remote(kind,param)
            if not result.get('ok'):raise wifi.Problem(result.get('said','Request failed.'))
        else:result=remote('list')
        jobs.put((ticket,kind,result,None))
    except wifi.Problem as e:jobs.put((ticket,kind,None,str(e)))
    except Exception as e:
        print(kind,type(e).__name__,flush=True)
        jobs.put((ticket,kind,None,'Request timed out. Check Wi-Fi and try again.'))
    finally:wake()
last_list=-100
request_id=0
working=''
def start(kind,status,param=None):
    global note,busy,work_page,request_id,working
    if busy:return
    request_id+=1
    working=kind
    work_page=page;busy=True
    note=status
    threading.Thread(target=worker,args=(kind,param,request_id),daemon=True).start()
def results():
    global dirty,busy,note,net,installed,catalog,page,index,last_list,drop_status
    try:ticket,kind,data,failure=jobs.get_nowait()
    except queue.Empty:return
    if ticket!=request_id:return
    dirty=True
    busy=False
    if kind=='drop':
        drop_status=failure or ''
        if not failure:
            last_list=-100
            if page=='menu' and more:page='live'
        return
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
        # Keep the three illustrated tools together if they are available.
        first={'wi-fi scanner':0,'ping':1,'ping test':1,'browser':2}
        catalog=sorted(data.get('offered',[]),key=lambda obj:first.get(obj['name'].lower(),3))
        installed=data.get('installed',[])
        if not data.get('error'):last_list=now()
        note='Catalog unavailable. Check Wi-Fi and the system clock.' if data.get('error') else ''
def listing_open(name,force=False):
    global page,index,net,note,chosen
    chosen=0
    page=name
    index=0
    if busy:return
    if name=='wifi':
        if monitor.state()[0] in monitor.BUSY:
            page='monitor'
            radio_panel.poll(True)
            return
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
term_deadline=0
term_rx=b''
term_started=False
def term_status():
    opening=page=='term-opening'
    top('Terminal')
    px(640,245,'Opening terminal...' if opening else 'Terminal could not start',59,orange,1140,True)
    if opening:
        block(398,336,484,12,slate,4)
        block(398+int((now()*360)%400),336,84,12,orange,4)
    else:
        px(640,321,'See ~/flopa-panel.log for details.',34,paper,1140,True)
        btn('ok','A   Retry',369,432,253,84,True)
    btn('back','B   Cancel' if opening else 'B   Back',513 if opening else 658,432,253,84)
def term_return(target):
    global term_visible,term_deadline,dirty,page,pointer,last_action
    global term_authorize,term_monitor
    if term_visible:unmanaged(True)
    if term_monitor:
        target='monitor'
        radio_panel.poll(True)
        if term_authorize or page=='term-opening':
            radio_panel.notify('Terminal could not start or was cancelled')
    term_authorize=term_monitor=False
    term_visible=False
    term_deadline=0
    pointer=None
    page=target
    dirty=True
    last_action=now()
def term_command(cmd):
    global terminal,term_rx,term_deadline,page,dirty,term_started
    if cmd=='show':
        page='term-opening'
        dirty=True
        term_deadline=now()+12
    try:
        if terminal is None or terminal.poll() is not None:
            if cmd!='show':return
            term_rx=b''
            term_started=False
            terminal=subprocess.Popen(['/usr/bin/python3','-u',str(base/'terminal.py')],
                stdin=subprocess.PIPE,stdout=subprocess.PIPE,bufsize=0)
            for stream in (terminal.stdin,terminal.stdout):os.set_blocking(stream.fileno(),False)
            return
        # Commands are shorter than PIPE_BUF. Never block SDL on a busy child.
        os.write(terminal.stdin.fileno(),(cmd+'\n').encode())
        if cmd=='hide' and term_visible:term_deadline=now()+3
    except BlockingIOError:
        print('Terminal command queue full',flush=True)
    except OSError as exc:
        print('Terminal launch or pipe error',exc,flush=True)
        if term_visible or page=='term-opening':term_return('term-error')
def term_state():
    global term_authorize
    global terminal,term_rx,term_visible,term_deadline,page,pointer,term_started
    if terminal is None:return
    data=terminal.stdout.read(4096)
    if data:
        term_rx+=data
        while b'\n' in term_rx:
            msg,term_rx=term_rx.split(b'\n',1)
            if msg==b'READY':term_started=True
            if msg==b'READY' and page=='term-opening':
                # Only park the LCD after GTK has mapped the shell window.
                unmanaged()
                term_visible=True
                page='live'
                pointer=None
                term_deadline=0
                term_command('focus')
                if term_authorize:
                    term_authorize=False
                    term_command('monitor-auth')
            elif msg==b'MONITOR-ERROR' and term_monitor:
                radio_panel.notify('Check the access point, driver and owner password')
            elif msg==b'HIDDEN' and term_visible:
                term_return('live')
    if terminal.poll() is not None:
        code=terminal.returncode
        terminal=None
        if term_visible or page=='term-opening':
            print('Terminal exited',code,flush=True)
            term_return('term-error' if code or not term_visible else 'live')
    elif term_deadline and now()>=term_deadline:
        print('Terminal window timed out',flush=True)
        # A slow resume must never kill a shell that already has work.
        if term_started:term_command('hide')
        else:
            terminal.terminate()
            terminal=None
        if term_visible or page=='term-opening':term_return('term-error')
        else:term_deadline=0
# The remote stream has no screen identifier. Match only the labels on the
# 862 home page or its selected bold first row, never a generic Run button.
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
            mouse.speed=(.6,1,1.55)[prefs['stick']]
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

def embedded_updates(g):
    # @picker
    import nxui
    return nxui.show(g)

def show_updates(g):
    global home_locked
    home_locked=True
    try:return embedded_updates(g)
    finally:home_locked=False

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
    global dirty,ambient,aquarium,startup,page,last_action,confirm
    if not k:return
    last_action=now()
    global cursor,more,chosen,busy,request_id,files_return,drop_status
    global term_monitor, term_authorize,home_locked
    if page=='setup':
        if d:
            if k=='view' and wizard.screen in ('choose','error','done','staged','resume'):
                home_send(open='diagnostics')
                return
            if wizard.action(k)=='exit':
                page='menu'
                home_locked=False
            dirty=True
        return
    if d and not on_desk and not term_visible and not aquarium:
        if page=='menu' and k in ('setup','edit'):
            wizard.open()
            page='setup'
            home_locked=dirty=True
            return
        if page=='monitor':
            result=radio_panel.action(k)
            dirty=True
            if result=='back':
                page='menu'
            elif result in ('terminal','authorize'):
                term_monitor=True
                term_authorize=result=='authorize'
                term_command('show')
            return
        if page=='wifi' and k in ('monitor','run'):
            if busy and working!='scan':return
            if busy:
                request_id+=1
                busy=False
            radio_panel.confirm=0
            radio_panel.poll(True)
            page='monitor'
            dirty=True
            return
        if page=='ssh':
            ssh.action(k)
            if not ssh.screen:page=ssh.origin
            dirty=True
            return
        if page=='menu' and k=='ssh-card':
            ssh.card()
            if ssh.screen:
                page='ssh'
                ssh.origin='menu'
                dirty=True
            return
        if page=='display':
            dest=external.action(k)
            if dest=='local':desktop_command('show')
            elif dest:page=dest
            dirty=True
            return
        if page=='files':
            if files.event(k)=='exit':
                page=files_return
                files.places()
            dirty=True
            return
        if page=='menu' and more and k in ('view','files'):
            if not ready or port!=8898:drop_status='Needs FlipCTL 24'
            elif busy:drop_status='Busy, try again'
            else:
                drop_status='Opening flopaDrop'
                start('drop',drop_status)
            dirty=True
            return
        if ((page=='live' and k in ('ok','run') and ready and filemanager.selected(frame,port))
                or (page=='menu' and k in ('view','files'))):
            for key in list(held):original_event(key,False)
            files_return=page
            files.places()
            page='files'
            dirty=True
            confirm=0
            return
    if d and page in ('term-opening','term-error'):
        if k in ('menu','back','esc','close'):
            if page=='term-opening':term_command('hide')
            term_return('menu')
        elif k=='ok' and page=='term-error':term_command('show')
        return
    if d and not on_desk and not term_visible and not aquarium:
        if page=='menu':
            dirty=True
            if k in ('left','right','up','down'):
                cursor=tile_step(cursor,k)
                confirm=0
                return
            if k=='home':home_send(open='quick');return
            if k in ('more','run'):
                drop_status=''
                more=not more
                cursor=confirm=0
                return
            if k=='back' and more:
                more=False
                cursor=0
                return
            if k in ('esc','back'):k='close'
            items=extra if more else quick
            if k=='ok':k=items[cursor][0]
            elif k not in ('close','menu','ota'):
                # Touch selection and D-pad focus must agree on return.
                selected=next((i for i,(name,_) in enumerate(items) if name==k),None)
                if selected is None:return
                if selected!=cursor:confirm=0
                cursor=selected
            if k=='remote':
                page='remote'
                return
        elif page=='remote':
            if k in ('close','back','menu'):
                page='menu'
                dirty=True
                return
            if not k.startswith('pad:'):k='pad:'+k
        elif page in ('wifi','apps','installed'):
            dirty=True
            if k in ('back','menu','close','esc'):
                # Ignore a late read response. Connections and installs stay active.
                if busy and working in ('list','scan'):
                    request_id+=1
                    busy=False
                page='menu'
                return
            if busy:return
            data=list_data()
            if k in ('left','right','up','down','prev','next'):
                chosen=list_step(chosen,k,len(data),wheel())
                return
            if k.startswith('card'):
                i=int(k[4:])
                if not 0<=i<len(data):return
                if i!=chosen:chosen=i;return
                k='ok'
            if k=='ok':
                if not data:return
                k='row'+str(chosen)
            if k=='run' and page!='wifi':k='apps' if page=='installed' else 'installed'
            if k=='view':k='refresh'
        if k.startswith('pad:'):
            if ready:
                keys.put((k[4:],True))
                keys.put((k[4:],False))
            return
        if k=='menu' and page=='live':
            cursor=0
            more=False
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
            if k=='menu':
                more=False
                cursor=0
                original_event(k,True)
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
            if show_updates(globals()):
                ssh.shutdown()
                os._exit(71)
        except Exception:
            import traceback
            traceback.print_exc()
        dirty=True
        return
    original_event(k,d)

def original_event(k,d):
    global dirty,lut,tint,confirm,case,page,note,password,visible,shift,symbols
    if not k or on_desk:return
    if not d:
        if k in held: keys.put((k,False));held.discard(k)
        return
    if not term_visible and (k=='desktop' or (page=='live' and desktop_target(k)) or (page=='menu' and k=='run' and desktop_target(k))):
        for button in list(held):original_event(button,False)
        external.open(page)
        page='display'
        dirty=True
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
        if k.startswith('row'):
            i=int(k[3:])
            if 0<=i<len(list_data()):select_row(i)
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
        tint=not tint
        lut=palette(tint)
        home_send(tone=0 if tint else 1)
        return
    if not ready:return
    page='live'
    if k not in held:keys.put((k,True));held.add(k)
# A single D-pad press can arrive as BTN_DPAD, ABS_HAT0 and a
# keyboard mirror. Dispatch only the first press and the last release.
def native_input():
    return page=='live' and not (on_desk or term_visible or home_locked or home_active or aquarium)
controls_state=PanelControls(lambda: bool(devices) and not (on_desk or home_active) and now()>=home_guard)
pending_pad=deque()
devices={}
def dispatch(edges):
    for key,down in edges:event(key,down)
def keyboard_event(typ,ev):
    if home_active:return
    if typ==0x300 and ev.raw[13]==0 and struct.unpack_from('i',ev,16)[0]==67:
        home_send(open='quick')
        return
    if typ==0x200 and ev.raw[12]==13:  # SDL_WINDOWEVENT_FOCUS_LOST
        dispatch(controls_state.forget('sdl'))
    if typ in (0x300,0x301) and ev.raw[13]==0:
        code=struct.unpack_from('i',ev,16)[0]
        dispatch(controls_state.change(('sdl',code),keyboard.get(code) if typ==0x300 else None))
def scan():
    for file in glob.glob('/dev/input/event*'):
        if file in devices:continue
        try:
            name=Path('/sys/class/input',Path(file).name,'device/name').read_text().strip()
            if not any(t in name.lower() for t in ('joy','nintendo','gamepad','switch lite','sio','pro controller')):continue
            f=os.open(file,os.O_RDONLY|os.O_NONBLOCK)
            devices[file]=(f,False)
            node=Path('/sys/class/input',Path(file).name,'device')
            controls_state.register(f,node)
            print('input',name,file,flush=True)
        except OSError:pass
def readpads():
    home_tick()
    # Keep the unread tail accessible if a button opens the nested OTA
    # picker. Do not replay old events on returning to the main menu.
    if not pending_pad:
        batch=[]
        for file,(fd,dropped) in list(devices.items()):
            try:
                data=os.read(fd,24*128)
                if not data:raise OSError()
                for sec,usec,kind,c,v in struct.iter_unpack('llHHi',data):
                    if dropped:
                        if kind==0 and c==0:dropped=False
                        continue
                    if kind==0 and c==3:dropped=True  # SYN_DROPPED
                    if kind in (1,3) or dropped:batch.append((sec,usec,fd,kind,c,v))
                devices[file]=(fd,dropped)
            except BlockingIOError:pass
            except OSError:
                if on_desk and mouse:mouse.reset()
                os.close(fd)
                del devices[file]
                dispatch(controls_state.forget(fd))
        # One short tap may already be buffered on two evdev nodes.
        pending_pad.extend(sorted(batch,key=lambda item:item[:2]))
    while pending_pad:
        sec,usec,fd,kind,c,v=pending_pad.popleft()
        if kind==0:
            dispatch(controls_state.forget(fd))
            if on_desk and mouse:mouse.reset()
            continue
        if kind==1 and c==315:
            if not home_active and now()>=home_guard:plus_button(v)
            continue
        live_keys=native_input()
        edges=controls_state.pad(fd,kind,c,v,mapping if live_keys else base_mapping,sec+usec/1e6)
        if home_active or now()<home_guard:
            for key,down in edges:
                if not down and key in held:original_event(key,False)
            continue
        if on_desk:
            desktop_input(fd,kind,c,v)
        else:dispatch(edges)
    dispatch(controls_state.flush())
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
# @bridge
next_lcd=0
home_boot()
for fun in (stream,send):threading.Thread(target=fun,daemon=True).start()
ev=C.create_string_buffer(64)
nextscan=0
prev=-1
was_ready=False
setup_due=True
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
    ssh.poll(native_input(),page=='ssh' and not home_active)
    if ssh.screen and page=='live':
        ssh.origin='live'
        page='ssh'
        dirty=True
    elif page=='ssh' and not ssh.screen:
        page=ssh.origin
        dirty=True
    if ssh_previous!=ssh.state['state']:
        ssh_previous=ssh.state['state']
        dirty=True
    display_change=external.poll()
    if display_change:
        if page=='display' and display_change=='live':
            page='live'
            last_action=now()
        dirty=True
    if home_active:
        if on_desk:desktop_state()
        while poll(ev):pass
        wait_input(.02)
        continue
    if on_desk:
        desktop_state()
        if on_desk:
            while poll(ev):
                if struct.unpack_from('I',ev)[0] in (0x200,0x301):
                    keyboard_event(struct.unpack_from('I',ev)[0],ev)
            wait_input(.012 if devices else .045)
            continue
    while poll(ev):
        typ=struct.unpack_from('I',ev)[0]
        if typ==0x100:
            ssh.shutdown()
            sys.exit(0)
        if typ==0x200:dirty=True
        keyboard_event(typ,ev)
        if typ==0x401:
            x,y=struct.unpack_from('ii',ev,20)
            pointer=tap(max(0,min(1279,x)),max(0,min(719,y)))
            # The LCD must receive the matching release before switching X11
            # windows. Otherwise SDL retains a pressed mouse button and eats
            # the first tap on returning from the desktop.
            if pointer=='run' and page=='live' and not term_visible and desktop_target('run'):
                pointer='desktop'
            # Consume touch-up before another X11 window takes the focus.
            if page=='setup' and pointer=='view':
                pointer='diagnostics-release'
            elif page=='monitor' and pointer in ('ok','terminal'):
                pointer='radio-'+pointer
            elif pointer not in ('desktop','shell'):event(pointer,True)
        if typ==0x402:
            if pointer=='diagnostics-release':
                if page=='setup':event('view',True)
            elif pointer in ('radio-ok','radio-terminal'):
                if page=='monitor' and not term_visible:event(pointer[6:],True)
            elif pointer=='desktop':event('desktop',True)
            elif pointer=='shell':
                if page=='menu' and not more and not term_visible:event('shell',True)
            else:event(pointer,False)
            pointer=None
    if on_desk:continue
    results()
    if files.poll():dirty=True
    if page=='monitor' and radio_panel.poll():dirty=True
    if confirm and now()>confirm:confirm=0;dirty=True
    if term_visible:
        wait_input(.018)
        continue
    if startup and ready and now()-ocean.start>(3.6 if engine_issue else 1.8):
        startup=aquarium=False
        last_action=now()
        dirty=True
    if setup_due and not startup and ready and page=='live' and not (on_desk or term_visible or home_active or aquarium or held):
        setup_due=False
        if wizard.open(automatic=True):
            page='setup'
            home_locked=dirty=True
    if page=='setup' and wizard.poll():dirty=True
    if not aquarium and ambient and ready and page=='live' and not held and now()-last_action>(30,60,180)[prefs['idle']]:
        if at_home():enter_ocean()
        else:last_action=now()
    if (page=='term-opening' or (busy and page in ('wifi','apps','installed'))) and now()>pulse:
        pulse=now()+.07
        dirty=True
    if page!=last_page:
        last_page=page
        slide_end=now()+.14 if page!='live' and prefs['animations'] else 0
        dirty=True
    slide=bool(slide_end and now()>=slide_frame)
    if slide:
        slide_frame=now()+.02
        if now()>=slide_end:slide_end=0
    if dirty or slide or (aquarium and now()>=ocean.next) or (not aquarium and page=='live' and prev!=frames and now()>=next_lcd):
        next_lcd=now()+1/(15,30,60)[prefs['profile']]
        # Remember the frame we actually painted. A frame received during
        # SDL_RenderPresent must not be discarded.
        shown=frames
        draw(dirty or prev==-1)
        dirty=False;prev=shown
    wait_input(.018 if aquarium else (.004 if not devices else .008))
