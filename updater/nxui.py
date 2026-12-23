"""Embedded release browser. The panel retains its window, stream, and input devices."""
import cairo, ctypes as C, os, queue, struct, threading, time
import nx,feed

orange,paper,mute,slate,ink=0xff881c,0xfff8e9,0xc3b5a5,0x332e2b,0x171513
import html, json, re, urllib.request, unicodedata

# These versions were published together under v0.7. Never assign them the
# installation instructions from the enclosing release.
HISTORY={
    '0.17':'Wi-Fi Monitor. Press +, open Wi-Fi, then press X. Diagnostics work without setup. Switching requires a compatible local owner helper and driver.',
    '0.1':'The original full-screen panel. Use the directional pad, A and B to navigate FlipCTL.',
    '0.2':'Adds the device view, Wi-Fi setup and the application catalog to the original panel.',
    '0.3':'Adds a terminal and a controls menu alongside the full-screen display.',
    '0.3.1':'A maintenance update for the 0.3 terminal and controls. Introduces the flopaNX name.',
    '0.4':'Improves panel responsiveness and terminal input. Includes the existing device view and Wi-Fi controls.',
    '0.5':'Adds the Linux desktop and pointer controls. Switch between the handheld display and a desktop session.',
    '0.6':'Adds a desktop editor and local Python apps. Edit a script and run it back on the handheld display.',
    '0.7':'Adds the signed GitHub catalog and version picker. Switch interfaces without rebooting Linux.',
    '0.14':'External Display. Open + / X / Desktop to use a browser over Wi-Fi while FlipCTL stays on the console. Approve on Switch.',
    '0.13':'USB hotplug for USB Analyzer in Apps / USB. Find FlopaStore 0.2.0 in Apps / Local. Replaces the old store client and keeps your apps.',
    '0.12':'Press + then X then Y to open flopaDrop. Scan the QR or enter the code to transfer files and install Python apps over trusted Wi-Fi.',
    '0.11':'Open Files in FlipCTL or use + then Y. Browse folders, preview text and images, copy files and create or rename folders.',
    '0.10.3':'A selects and B goes back in FlipCTL, HOME, quick controls and Updates. Use HOME > Controls for alternate drivers.',
    '0.10.2':'Fixes mirrored confirm and back inputs when opening Apps or Settings inside FlipCTL.',
    '0.10.1':'D-pad input filtering, fresh signed catalogs with retries, last check time and a HOME update notice.',
    '0.10':'Press HOME for quick settings, hold for Control Center or double tap for tasks. Hold + to open the system monitor.',
    '0.9.2':'Fixes terminal launch and resume after Desktop mode. Press B to cancel startup or A to retry a failed launch.',
    '0.9.1':'One D-pad press moves one item. Fixes mirrored buttons and keeps focus inside the quick menu grid.',
    '0.9':'Pixel quick controls, Wi-Fi lighthouse, cartridge catalog, terminal keyboard and detailed GitHub release notes.',
    '0.8':'Adds FlipCTL 24 and the animated aquarium. Keep Wi-Fi connected for the first 6.24 MB download.',
}
NOTES_URL='https://api.github.com/repos/aifadetri/flopaNX/releases?per_page=30'
NOTES_LIMIT=2*1024*1024

def readable(body):
    # Plain text only. Never follow links, fetch external images or execute Markdown.
    body=html.unescape(body[:32000])
    body=re.sub(r'!\[[^\]\n]*\]\([^\n)]*\)','',body)
    body=re.sub(r'\[([^\]\n]+)\]\([^\n)]*\)',r'\1',body)
    body=re.sub(r'<!--.*?-->|<[^<>\n]*>','',body,flags=re.S)
    body=re.sub(r'https?://\S+','',body)
    lines=[]
    for line in body.splitlines():
        line=''.join(c for c in line if not unicodedata.category(c).startswith('C'))
        line=re.sub(r'^\s*#{1,6}\s+','',line)
        line=re.sub(r'^\s*[-*+]\s+','• ',line)
        line=' '.join(line.replace('**','').replace('`','').split())
        if line:lines.append(line)
    return '\n'.join(lines)

def parse_releases(payload):
    rows=json.loads(payload)
    if not isinstance(rows,list):raise ValueError('GitHub releases unavailable')
    notes={}
    for item in rows:
        if not isinstance(item,dict) or item.get('draft'):continue
        tag=item.get('tag_name','')
        if not isinstance(tag,str) or not re.fullmatch(r'v\d{1,4}(?:\.\d{1,4}){1,2}',tag):continue
        body=item.get('body')
        if not isinstance(body,str):continue
        clean=readable(body)
        if not clean:continue
        date=str(item.get('published_at',''))[:10]
        notes[tag[1:]]={'body':clean,'date':date if re.fullmatch(r'\d{4}-\d\d-\d\d',date) else ''}
    return notes

def load_notes():
    try:
        path=nx.CACHE/'release-notes.json'
        if path.stat().st_size>NOTES_LIMIT:return {}
        data=json.loads(path.read_bytes())
        return {v:item for v,item in data.items() if isinstance(item,dict)
                and isinstance(item.get('body'),str) and 0<len(item['body'])<=32000
                and isinstance(item.get('date'),str) and len(item['date'])<=10}
    except (OSError,ValueError,TypeError,AttributeError):return {}

def fetch_notes():
    req=urllib.request.Request(NOTES_URL,headers={'User-Agent':'flopaNX-Notes/1','Accept':'application/vnd.github+json'})
    with urllib.request.urlopen(req,timeout=8) as response:
        payload=response.read(NOTES_LIMIT+1)
        if len(payload)>NOTES_LIMIT:raise ValueError('Oversized notes')
    fresh=parse_releases(payload)
    data={**load_notes(),**fresh}
    packed=json.dumps(data,ensure_ascii=False).encode()
    if fresh and len(packed)<=NOTES_LIMIT:
        try:nx.atomic(nx.CACHE/'release-notes.json',packed)
        except OSError:pass
    return fresh

def wrap_notes(body,measure,width):
    result=[]
    for paragraph in body.splitlines():
        line=''
        for word in paragraph.split():
            if line and measure(line+' '+word)>width:
                result.append(line)
                line=''
            while len(word)>1 and (len(word)>128 or measure(word)>width):
                lo,hi=1,min(len(word),128)
                while lo+1<hi:
                    mid=(lo+hi)//2
                    if measure(word[:mid])<=width:lo=mid
                    else:hi=mid
                result.append(word[:lo])
                word=word[lo:]
            line=(line+' '+word).lstrip()
        if line:result.append(line)
    return result or ['No additional notes for this version.']

def show(g):
    skin=g['skin']
    received=total_size=0
    op,ren,ev=g['op'],g['ren'],g['ev']
    P,I=C.c_void_p,C.c_int
    bg=cairo.ImageSurface(cairo.FORMAT_ARGB32,1280,720)
    ctx=cairo.Context(bg)
    targets=[]
    def color(v):
        ctx.set_source_rgb((v>>16)/255,(v>>8&255)/255,(v&255)/255)
    def box(x,y,w,h,fill,r=16):
        skin.rect(ctx,x,y,w,h,fill,min(12,r))
    def text(x,y,value,size=26,fill=paper,maxw=1180,center=False,bold=True):
        if bold:skin.label(ctx,x,y,value,round(size*1.41),fill,maxw,center)
        else:skin.label(ctx,x,y,value,size/.65,fill,maxw,center,False)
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
    last_checked=feed.last_label()
    notice=nx.CACHE/'notice'
    warning=''
    if notice.exists():
        warning=notice.read_text()[:80]
        notice.unlink(missing_ok=True)
    def worker(install=None):
        def progress(n,total):
            if install:q.put(('progress',(n,total)))
        try:
            if install:
                nx.stage(*install,progress)
                q.put(('done',None))
            else:q.put(('list',feed.refresh(lambda n:q.put(('attempt',n)))))
        except Exception as exc:
            print('flopaNX OTA',type(exc).__name__,str(exc)[:180])
            q.put(('error' if install else 'offline',type(exc).__name__))
    notes=load_notes()
    fetched=set()
    notes_loading=False
    details=None
    page=0
    def load_worker():
        try:q.put(('notes',fetch_notes()))
        except Exception as exc:
            print('flopaNX release notes:',type(exc).__name__)
            q.put(('notes',{}))
    def check():
        nonlocal notes_loading
        threading.Thread(target=worker,daemon=True).start()
        if not notes_loading:
            notes_loading=True
            threading.Thread(target=load_worker,daemon=True).start()
    def description(v):
        item=notes.get(v)
        if item:
            source='GITHUB' if v in fetched else 'SAVED FROM GITHUB'
            return source+('   /   '+item['date'] if item['date'] else ''),item['body']
        origin='VERSION GUIDE' if v in HISTORY else 'CATALOG'
        return origin,HISTORY.get(v,entries[v]['title'])
    def lines(body,size,width):
        ctx.select_font_face('DejaVu Sans',0,0)
        ctx.set_font_size(size)
        return wrap_notes(body,lambda s:ctx.text_extents(s)[4],width)
    def draw_notes():
        origin,body=details
        block=lines(body,25,1092)
        pages=(len(block)+9)//10
        text(38,51,'flopaNX',40,orange)
        text(245,53,'/   Release notes',29,paper)
        btn('back','B   BACK',1038,21,206,64,False,21)
        box(36,107,1208,456,0x26221f,19)
        text(75,154,'Version '+versions[row],33,orange)
        text(510,155,origin,20,mute,676)
        box(76,190,1128,3,slate,1)
        for i,line in enumerate(block[page*10:page*10+10]):
            text(76,222+i*34,line,25,paper,1110,False,False)
        btn('previous','◀   PREV',36,580,207,69,page>0,21)
        btn('next','NEXT   ▶',1037,580,207,69,page+1<pages,21)
        text(640,613,f'{page+1}  /  {pages}',23,paper,212,True)
        text(38,684,'D-PAD   Read pages        B   Return to versions',21,mute)
    def draw_install():
        v=versions[row]
        skin.art(ctx,'update',(0,0,736,941),0,0,560,720)
        text(606,60,'flopaNX   /   Updates',32,paper,630)
        text(605,155,'Version '+v,56,orange,629)
        text(606,217,entries[v]['title'],22,paper,628,False,False)
        if installing:
            text(606,323,'Verifying' if received and received==total_size else 'Downloading' if online else 'Installing',34,paper)
            if total_size:
                text(1105,323,str(int(received*100/total_size))+'%',31,orange,137)
            box(606,374,620,72,orange,8)
            box(610,378,612,64,ink,6)
            filled=int(received*16/total_size) if total_size else 0
            for i in range(16):
                box(617+i*37,385,33,50,orange if i<filled else slate,1)
            text(606,495,note,22,mute,620,False,False)
            text(606,626,'Keep your console on.',25,paper)
        else:
            text(606,302,'Restart the panel?',33,paper)
            text(606,354,'Save open files first. Linux will keep running.',22,mute,627,False,False)
            text(606,398,'Open terminal and desktop windows will close.',22,mute,627,False,False)
            text(606,480,'Current   '+current+'       /       '+('GitHub' if online else 'Local copy'),25,orange)
            btn('ok','A   Install now',605,558,363,92,True,27)
            btn('back','B   Cancel',984,558,249,92,False,26)
    def draw():
        targets.clear()
        color(ink)
        ctx.paint()
        if details:
            draw_notes()
        elif confirm or installing:
            draw_install()
        else:
            draw_versions()
        bg.flush()
        g['update'](layer,None,C.addressof(C.c_char.from_buffer(bg.get_data())),5120)
        g['copy'](ren,layer,None,None)
        g['present'](ren)
    def draw_versions():
        text(38,51,'flopaNX',40,orange)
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
        btn('prev','▲',36,582,104,62,False,23)
        btn('next','▼',321,582,104,62,False,23)
        text(230,612,f'{row+1}  /  {len(versions)}',22,mute,160,True)
        v=versions[row]
        box(449,109,795,456,0x26221f,19)
        origin,body=description(v)
        text(482,145,'flopaNX  '+v,35,paper)
        text(768,145,origin,18,orange,450)
        text(482,201,entries[v]['title'],22,orange,722)
        # Lead with the change list when available. The reader keeps
        # installation instructions and the rest of the original text.
        changes=[]
        for line in body.splitlines():
            if line=='Files':break
            if line.startswith('• '):
                changes.append(re.split(r'(?<=[.!?])\s+',line,maxsplit=1)[0])
        excerpt='\n'.join(changes) if changes else body
        if not changes and v=='0.7' and v in notes:
            excerpt=body.partition('Choose a frontend on Nintendo Switch')[2].strip().split('\n')[0] or body
        preview=lines(excerpt,22,702)
        for i,line in enumerate(preview[:6]):
            if i==5 and len(preview)>6:line=line.rstrip(' .')+'…'
            text(483,248+i*32,line,22,paper,718,False,False)
        cached=any((folder/nx.filename(v)).is_file() for folder in (nx.STOCK,nx.CACHE))
        title='DOWNLOAD & INSTALL' if online else 'INSTALL FROM CARD'
        if v==current:title='REINSTALL'
        if not cached and not online:title='REFRESH TO DOWNLOAD'
        btn('ok',title,480,455,491,79,True,24)
        btn('details','X   NOTES',985,455,227,79,False,23)
        text(456,589,warning or note,21,orange if not online else paper,780,False,False)
        text(456,626,'Last verified   '+last_checked,20,mute,780,False,False)
        text(39,684,'D-PAD   Choose version       A   Select       X   Notes       B   Back       Y   Refresh',21,mute)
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
            if g.get('home_active'):
                while g['poll'](ev):pass
                time.sleep(.025)
                continue
            while g['poll'](ev):
                typ=struct.unpack_from('I',ev)[0]
                if typ==0x200:dirty=True
                g['keyboard_event'](typ,ev)
                if typ==0x401:
                    x,y=struct.unpack_from('ii',ev,20)
                    for k,l,u,w,h in targets:
                        if l<=x<l+w and u<=y<u+h:
                            actions.append(k)
                            break
            while not q.empty():
                kind,data=q.get()
                dirty=True
                if kind=='attempt' and not (installing or confirm):
                    note=f'Checking GitHub Releases...  {data} / 3'
                    continue
                if kind=='notes':
                    notes_loading=False
                    fetched=set(data)
                    notes.update(data)
                    if details and versions[row] in data:
                        details=description(versions[row])
                        page=min(page,max(0,(len(lines(details[1],25,1092))-1)//10))
                    continue
                if kind=='done': return True
                if kind=='progress':
                    received,total_size=data
                    note=f'{received//1024} / {total_size//1024} KB' if total_size else f'{received//1024} KB'
                if kind in ('list','offline'):
                    checking=False
                    if kind=='list':last_checked=feed.last_label()
                    if confirm or installing:
                        if not installing:note='Using the local copy for this installation.'
                        continue
                    online=kind=='list'
                    if online:
                        previous=versions[row]
                        entries=data
                        versions=ordered()
                        row=versions.index(previous) if (row or details) and previous in versions else 0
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
                if details:
                    if k in ('back','esc','menu','run','details','ok'):
                        details=None
                    elif k in ('previous','left','up'):page=max(0,page-1)
                    elif k in ('next','right','down'):
                        page=min((len(lines(details[1],25,1092))-1)//10,page+1)
                    continue
                if k in ('run','details') and not confirm:
                    details=description(versions[row])
                    page=0
                    continue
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
                        received=total_size=0
                        installing=True
                        note='Verifying signed package…'
                        v=versions[row]
                        threading.Thread(target=worker,args=((v,entries[v],online),),daemon=True).start()
                    else:confirm=True
                elif not confirm and (isinstance(k,int) or k in ('up','down','left','right','prev','next')):
                    if isinstance(k,int):row=min(k,len(versions)-1)
                    else:row=g['list_step'](row,k,len(versions),6)
            actions.clear()
            if dirty:draw();dirty=False
            time.sleep(.015)
    finally:
        g['event']=old
        if current=='0.1':logical(ren,256,144)
        op('DestroyTexture',None,P)(layer)
