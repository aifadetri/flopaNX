"""Embedded release browser. The panel retains its window, stream, and input devices."""
import cairo, ctypes as C, math, os, queue, struct, threading, time
from pathlib import Path
import nx

orange,paper,mute,slate,ink=0xff881c,0xfff8e9,0xc3b5a5,0x332e2b,0x171513
def show(g):
    op,ren,ev=g['op'],g['ren'],g['ev']
    P,I=C.c_void_p,C.c_int
    bg=cairo.ImageSurface(cairo.FORMAT_ARGB32,1280,720)
    ctx=cairo.Context(bg)
    targets=[]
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
    current=os.environ['NX_VERSION']
    entries=nx.index()
    def ordered():
        return sorted(entries,key=lambda v:tuple(map(int,v.split('.'))),reverse=True)
    versions=ordered()
    row=0
    q=queue.Queue()
    actions=[]
    online=confirm=installing=False
    checking=True
    note='Checking GitHub Releases…'
    notice=nx.CACHE/'notice'
    warning=''
    if notice.exists():
        warning=notice.read_text()[:80]
        notice.unlink(missing_ok=True)
    def worker(install=None):
        def progress(n,total):
            if install:q.put(('progress',f'{n//1024} / {total//1024} KB' if total else f'{n//1024} KB'))
        try:
            if install:
                nx.stage(*install,progress)
                q.put(('done',None))
            else:q.put(('list',nx.refresh(progress)))
        except Exception as exc:
            print('flopaNX OTA',type(exc).__name__,str(exc)[:180])
            q.put(('error' if install else 'offline',type(exc).__name__))
    def check():
        threading.Thread(target=worker,daemon=True).start()
    def draw():
        targets.clear()
        color(ink)
        ctx.paint()
        text(38,51,'flopaNX',39,orange)
        text(245,53,'/   Software updates',29,paper)
        btn('refresh','REFRESH',904,21,181,64,False,21)
        btn('back','BACK',1099,21,145,64,False,21)
        top=row//6*6
        for i,v in enumerate(versions[top:top+6]):
            y=109+i*78
            active=i+top==row
            box(36,y,389,70,orange if active else slate,13)
            text(58,y+34,'v'+v,28,ink if active else paper)
            badge='RUNNING' if v==current else ('LATEST' if v==versions[0] else '')
            text(336,y+35,badge,17,ink if active else mute,157,True)
            hit(i+top,36,y,389,70)
        btn('left','▲',36,582,104,62,False,23)
        btn('right','▼',321,582,104,62,False,23)
        text(230,612,f'{row+1}  /  {len(versions)}',22,mute,160,True)
        v=versions[row]
        box(449,109,795,456,0x26221f,19)
        text(483,154,'GITHUB  /  aifadetri/flopaNX' if online else 'THIS DEVICE  /  LOCAL COPIES',20,orange)
        text(480,224,'flopaNX  '+v,48,paper)
        text(483,291,entries[v]['title'],25,paper,720,False,False)
        if confirm or installing:
            text(483,358,'Restart the panel and close open windows?',25,orange)
            text(483,403,'Save your work first. Linux will keep running.',23,paper,717,False,False)
        else:
            text(483,358,'Only the flopaNX interface will restart.',24,paper,720,False,False)
            text(483,400,'Apps, Wi-Fi settings and Linux stay in place.',23,mute,720,False,False)
        cached=any((folder/nx.filename(v)).is_file() for folder in (nx.STOCK,nx.CACHE))
        title='INSTALL NOW' if confirm else ('DOWNLOAD & INSTALL' if online else 'INSTALL FROM CARD')
        if v==current and not confirm:title='REINSTALL'
        if not cached and not online:title='REFRESH TO DOWNLOAD'
        btn('ok','VERIFYING…' if installing else title,480,455,491,79,True,24)
        btn('back','CANCEL' if confirm else 'CLOSE',985,455,227,79,False,23)
        text(455,612,warning or note,22,orange if not online else paper,787,False,False)
        text(39,684,'↑ ↓   Choose version        A   Select        B   Back        Y   Refresh',21,mute)
        bg.flush()
        g['update'](layer,None,C.addressof(C.c_char.from_buffer(bg.get_data())),5120)
        g['copy'](ren,layer,None,None)
        g['present'](ren)
    layer=g['check'](op('CreateTexture',P,P,I,I,I,I)(ren,0x16362004,1,1280,720))
    logical=op('RenderSetLogicalSize',I,P,I,I)
    logical(ren,1280,720)
    old=g['event']
    g['event']=lambda k,d:actions.append(k) if k and d else None
    dirty=True
    next_scan=0
    check()
    try:
        while True:
            if time.monotonic()>next_scan:
                g['scan']()
                next_scan=time.monotonic()+3
            g['readpads']()
            while g['poll'](ev):
                typ=struct.unpack_from('I',ev)[0]
                if typ==0x200:dirty=True
                if typ==0x300 and ev.raw[13]==0:
                    actions.append(g['keyboard'].get(struct.unpack_from('i',ev,16)[0]))
                if typ==0x401:
                    x,y=struct.unpack_from('ii',ev,20)
                    for k,l,u,w,h in targets:
                        if l<=x<l+w and u<=y<u+h:
                            actions.append(k)
                            break
            while not q.empty():
                kind,data=q.get()
                dirty=True
                if kind=='done': return True
                if kind=='progress':note='Downloading   '+data
                if kind in ('list','offline'):
                    checking=False
                    if confirm or installing:
                        if not installing:note='Using the local copy for this installation.'
                        continue
                    online=kind=='list'
                    if online:
                        previous=versions[row]
                        entries=data
                        versions=ordered()
                        row=versions.index(previous) if row and previous in versions else 0
                        note='Signed catalog verified  /  GitHub'
                    else:
                        note='GitHub unavailable. Showing local copies.'
                if kind=='error':
                    installing=confirm=online=False
                    note='Update failed. Try a local copy or refresh.  '+data
            for k in actions:
                if installing:continue
                warning=''
                dirty=True
                if k in ('back','esc','menu'):
                    if confirm:
                        confirm=False
                        if not online:note='Local copies available. Refresh to check GitHub.'
                    else:return False
                elif k in ('view','refresh') and not checking:
                    checking=True
                    online=confirm=False
                    note='Checking GitHub Releases…'
                    check()
                elif k=='ok':
                    if not online and not any((folder/nx.filename(versions[row])).is_file() for folder in (nx.STOCK,nx.CACHE)):
                        if not checking:
                            checking=True
                            note='Checking GitHub Releases…'
                            check()
                        continue
                    if confirm:
                        installing=True
                        note='Verifying signed package…'
                        v=versions[row]
                        threading.Thread(target=worker,args=((v,entries[v],online),),daemon=True).start()
                    else:confirm=True
                elif isinstance(k,int) or k in ('up','down','left','right'):
                    confirm=False
                    if isinstance(k,int):row=k
                    elif k in ('up','down'):row=(row+(1 if k=='down' else -1))%len(versions)
                    else:row=max(0,min(len(versions)-1,row+(6 if k=='right' else -6)))
            actions.clear()
            if dirty:draw();dirty=False
            time.sleep(.015)
    finally:
        g['event']=old
        if current=='0.1':logical(ren,256,144)
        op('DestroyTexture',None,P)(layer)
