"""Files for the flopaNX panel. All I/O runs as the logged-in user."""
from dataclasses import dataclass
from datetime import datetime
import ctypes
import io
import os
from pathlib import Path
import queue
import shutil
import stat
import threading
import zlib

GUEST = Path('/opt/flopa')
USER = GUEST/'home/user'
HOME = Path.home()
PLACES = [('Flipper home', USER), ('Apps', USER/'Apps'), ('Switch home', HOME),
          ('Removable media', Path('/media')), ('Flipper OS', GUEST), ('Linux', Path('/'))]
WRITE_ROOTS = (USER, HOME, Path('/media'), Path('/mnt'))
TEXT_LIMIT = 128 * 1024
COPY_LIMIT = 128 * 1024 * 1024
ROWS = 7


def selected(frame, port):
    # The remote API has no selected-row field. Match the bold Files label
    # AND the Desktop Computer label above it in FlipCTL 24's main menu.
    if port != 8898 or len(frame) != 256*144:
        return False
    def crc(x,y,w,h):
        return zlib.crc32(b''.join(frame[i*256+x:i*256+x+w] for i in range(y,y+h)))
    return crc(25,82,44,14) == 0x761fdb2f and crc(25,28,110,14) == 0x4cb792e3


def clean(text):
    return ''.join(c if c.isprintable() else '?' for c in str(text))


def size(value):
    for unit in ('B','KB','MB','GB','TB'):
        if value < 1024 or unit == 'TB':
            return f'{value:g} B' if unit == 'B' else f'{value:.1f} {unit}'
        value /= 1024


def allowed(path):
    path = path.resolve(strict=True)
    for root in ('/proc','/dev','/sys','/run','/opt/flopa/proc','/opt/flopa/dev',
                 '/opt/flopa/sys','/opt/flopa/run'):
        if path.is_relative_to(root):
            raise ValueError('Device and runtime trees are unavailable.')
    return path


def writable(path):
    return any(path.is_relative_to(root) for root in WRITE_ROOTS)


@dataclass(frozen=True)
class Entry:
    path: Path
    name: str
    kind: str
    length: int = 0
    modified: float = 0

    @property
    def folder(self):
        return self.kind in ('Folder','Place','Folder link')


def listing(path, hidden, order):
    path = allowed(path)
    entries = []
    with os.scandir(path) as items:
        for item in items:
            if not hidden and item.name.startswith('.'):
                continue
            try:
                meta = item.stat(follow_symlinks=False)
                if item.is_symlink():
                    kind = 'Folder link' if item.is_dir() else 'Link'
                elif stat.S_ISDIR(meta.st_mode):
                    kind = 'Folder'
                elif stat.S_ISREG(meta.st_mode):
                    kind = 'File'
                else:
                    kind = 'Special'
                entries.append(Entry(Path(item.path),clean(item.name),kind,meta.st_size,meta.st_mtime))
            except OSError:
                entries.append(Entry(Path(item.path),clean(item.name),'Locked'))
    def by(item):
        rank = {'Name':0, 'Newest':-item.modified, 'Size':-item.length}[order]
        return not item.folder,rank,item.name.casefold()
    entries.sort(key=by)
    try:
        disk = shutil.disk_usage(path)
    except OSError:
        disk = None
    return path,entries,disk


def read_regular(path):
    path = allowed(path)
    if not stat.S_ISREG(path.stat().st_mode):
        raise ValueError('Only regular files can be opened.')
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    if not stat.S_ISREG(os.fstat(fd).st_mode):
        os.close(fd)
        raise ValueError('File changed. Refresh the folder.')
    return os.fdopen(fd,'rb')


def preview(path):
    with read_regular(path) as stream:
        length = os.fstat(stream.fileno()).st_size
        data = stream.read(TEXT_LIMIT)
        if path.suffix.lower() in ('.png','.jpg','.jpeg','.bmp','.gif','.webp') and length <= 12*1024**2:
            try:
                from PIL import Image,ImageOps
                stream.seek(0)
                with Image.open(io.BytesIO(stream.read(12*1024**2))) as src:
                    if src.width*src.height > 12000000:
                        raise ValueError('Image too large')
                    label = f'{src.width} x {src.height} px'
                    src.thumbnail((1190,460))
                    img = ImageOps.exif_transpose(src).convert('RGBA')
                    bg = Image.new('RGB',img.size,(36,30,26))
                    bg.paste(img,mask=img.getchannel('A'))
                    return label,[],(bg.width,bg.height,bytearray(bg.tobytes('raw','BGRX')))
            except Exception:
                pass  # Damaged images still have a byte preview.
    if not data:
        return 'Empty file', ['This file is empty.'],None
    if b'\x00' in data or sum(c<9 or 13<c<32 for c in data[:1024])>4:
        lines = []
        for offset in range(0,min(8192,len(data)),16):
            chunk = data[offset:offset+16]
            chars = ''.join(chr(c) if 32<=c<127 else '.' for c in chunk)
            lines.append(f'{offset:08X}   {chunk.hex(" "):47}   {chars}')
        return ('Hex / first 8 KB' if length>8192 else 'Hex'),lines,None
    lines = []
    for line in data.decode('utf-8-sig','replace').splitlines():
        line = clean(line.expandtabs(4)) or ' '
        lines.extend(line[i:i+80] for i in range(0,len(line),80))
    return ('Text / first 128 KB' if length>TEXT_LIMIT else 'Text'),lines or [' '],None


def modify(action, folder, name, source=None):
    """One explicit action. Refuse existing destinations, including links."""
    parent = allowed(folder)
    if not writable(parent) or parent != folder:
        raise ValueError('This location is read-only in Files.')
    if not name.strip() or name in ('.','..') or '/' in name or clean(name)!=name:
        raise ValueError('Choose a valid name without slashes.')
    dest = parent/name
    if action=='New folder':
        dest.mkdir(mode=0o755)
    elif action=='Rename':
        if source.parent!=parent or source.is_symlink():
            raise ValueError('Choose a local file or folder.')
        if source==dest:
            return dest
        # Linux RENAME_NOREPLACE prevents overwriting a concurrent change.
        libc=ctypes.CDLL(None,use_errno=True)
        if not hasattr(libc,'renameat2'):
            raise ValueError('Safe rename unavailable on this system.')
        if libc.renameat2(-100,bytes(source),-100,bytes(dest),1):
            code=ctypes.get_errno()
            raise OSError(code,os.strerror(code))
    elif action=='Paste':
        with read_regular(source) as src:
            length=os.fstat(src.fileno()).st_size
            if length>COPY_LIMIT:
                raise ValueError('Copy limit is 128 MB per file.')
            with dest.open('xb') as out:
                try:
                    os.fchmod(out.fileno(),0o600)
                    remaining=length
                    while remaining:
                        chunk=src.read(min(262144,remaining))
                        if not chunk:
                            raise ValueError('Source file changed while copying.')
                        out.write(chunk)
                        remaining-=len(chunk)
                    out.flush()
                    os.fsync(out.fileno())
                except Exception:
                    if os.path.samestat(dest.lstat(),os.fstat(out.fileno())):
                        dest.unlink()
                    raise
    else:
        raise ValueError('Unknown file action.')
    return dest


class Files:
    def __init__(self, wake):
        self.wake = wake
        self.results = queue.SimpleQueue()
        self.ticket = 0
        self.busy = ''
        self.clip = None
        self.hidden = False
        self.order = 'Name'
        self.places()

    def places(self):
        self.path = self.disk = self.content = None
        self.stack = []
        self.rows = [Entry(path,title,'Place') for title,path in PLACES]
        self.pos = 0
        self.mode = 'list'
        self.note = ''

    @property
    def current(self):
        return self.rows[self.pos] if self.rows else None

    def start(self, title, function, args, done):
        self.note = ''
        self.busy = title
        self.ticket += 1
        token = self.ticket
        def worker():
            result,error = None,''
            try:
                result = function(*args)
            except FileExistsError:
                error = 'Name already in use. Nothing overwritten.'
            except FileNotFoundError:
                error = 'Path unavailable. Refresh or check the drive.'
            except PermissionError:
                error = 'Access denied for this user.'
            except Exception as exc:
                error = clean(getattr(exc,'strerror',None) or str(exc)) or 'Cannot open item.'
            self.results.put((token,result,error,done))
            self.wake()
        threading.Thread(target=worker,daemon=True).start()

    def poll(self):
        changed = False
        while not self.results.empty():
            token,result,error,done = self.results.get()
            if token == self.ticket:
                changed = True
                self.busy = ''
                if error:
                    self.note = error
                else:
                    done(result)
        return changed

    def load(self, path, stack, focus=None, message=''):
        def done(result):
            self.path,self.rows,self.disk = result
            self.pos = next((i for i,e in enumerate(self.rows) if e.path==focus),0)
            self.stack,self.mode,self.note = stack,'list',message
        self.start('Reading folder...',listing,(path,self.hidden,self.order),done)

    def back(self):
        if self.mode!='list':
            self.mode,self.content = 'list',None
        elif self.stack:
            path,child = self.stack[-1]
            if path is None:
                self.places()
                self.pos = next((i for i,e in enumerate(self.rows) if e.path==child),0)
            else:
                self.load(path,self.stack[:-1],child)
        else:
            return 'exit'

    def open(self):
        item = self.current
        if not item:
            return
        if item.folder:
            self.load(item.path,self.stack+[(self.path,item.path)])
        else:
            def done(result):
                self.mode,self.content,self.line = 'preview',result,0
            self.start('Opening...',preview,(item.path,),done)

    def options(self):
        item = self.current
        items = []
        if item:
            items.append('Details')
            if item.kind=='File':
                items.append('Copy file')
        if self.path and writable(self.path):
            if self.clip:
                items.append('Paste')
            items.append('New folder')
            if item and item.kind in ('File','Folder'):
                items.append('Rename')
        if self.path:
            items.extend(['Hide hidden files' if self.hidden else 'Show hidden files',
                          'Sort by '+{'Name':'newest','Newest':'size','Size':'name'}[self.order],
                          'Refresh'])
        return items

    def change(self, action, name, source=None):
        def done(dest):
            if action=='Paste':
                self.clip = None
            if dest.name.startswith('.'):
                self.hidden = True
            self.load(self.path,self.stack,dest,{'Paste':'Copied','New folder':'Folder created',
                                               'Rename':'Renamed'}[action])
        self.mode = 'list'
        self.start('Saving...',modify,(action,self.path,name,source),done)

    def choose(self, action):
        item = self.current
        self.mode = 'list'
        if action=='Details':
            self.mode = 'details'
        elif action=='Copy file':
            self.clip,self.note = item.path,'Copied to clipboard. Use X to paste.'
        elif action=='Paste':
            self.change(action,self.clip.name,self.clip)
        elif action in ('New folder','Rename'):
            self.mode,self.title,self.value = 'name',action,item.name if action=='Rename' else ''
            self.shift,self.keypos = False,0
        else:
            if action.startswith('Sort by'):
                self.order = {'Name':'Newest','Newest':'Size','Size':'Name'}[self.order]
            elif action!='Refresh':
                self.hidden = not self.hidden
            self.load(self.path,self.stack,item.path if item else None)

    def keyboard(self):
        chars = '1234567890qwertyuiopasdfghjkl-zxcvbnm._ '
        return list(chars.upper() if self.shift else chars)+['Shift','Space','Erase','Clear','Save']

    def type_name(self,k):
        if k.startswith('key:'):
            self.keypos = int(k[4:])
            k = 'ok'
        pos = self.keypos
        if k=='left':
            self.keypos = max(40 if pos>=40 else 0,pos-1)
        elif k=='right':
            self.keypos = min(44 if pos>=40 else 39,pos+1)
        elif k=='up':
            self.keypos = 30+(pos-40)*2 if pos>=40 else max(0,pos-10)
        elif k=='down':
            self.keypos = 40+(pos-30)//2 if 30<=pos<40 else pos+10 if pos<30 else pos
        elif k in ('ok','view','run'):
            char = {'view':'Erase','run':'Save'}.get(k,self.keyboard()[pos])
            if char=='Erase':
                self.value = self.value[:-1]
            elif char=='Shift':
                self.shift = not self.shift
            elif char=='Clear':
                self.value = ''
            elif char=='Save':
                if self.value.strip():
                    self.change(self.title,self.value,self.current.path if self.title=='Rename' else None)
                else:
                    self.note = 'Enter a name first.'
            elif len(self.value)<246:
                self.value += ' ' if char=='Space' else char

    def event(self,k):
        if self.busy:
            if self.busy!='Saving...' and k in ('back','esc','menu','close'):
                self.ticket += 1
                self.busy = ''
                if k in ('menu','close'):
                    return 'exit'
            return
        self.note = ''
        if k in ('menu','close'):
            return 'exit'
        if k in ('back','esc'):
            return self.back()
        if self.mode=='name':
            self.type_name(k)
        elif self.mode=='preview':
            last = max(0,len(self.content[1])-14)
            if k=='ok':
                self.back()
            else:
                self.line = min(last,max(0,self.line+{'down':1,'up':-1,'left':-14,'right':14,
                                                     'run':-last,'view':last}.get(k,0)))
        elif self.mode=='details':
            if k=='ok':
                self.back()
        elif self.mode=='options':
            actions = self.options()
            if k.startswith('action:'):
                self.choice = int(k[7:])
                k = 'ok'
            if k=='run':
                self.back()
            elif k=='ok' and self.choice<len(actions):
                self.choose(actions[self.choice])
            else:
                self.choice = max(0,min(len(actions)-1,self.choice+{'up':-1,'down':1}.get(k,0)))
        elif k=='view':
            self.places()
        elif k=='run':
            self.mode,self.choice = 'options',0
        elif k=='ok':
            self.open()
        elif k.startswith('entry:'):
            index = int(k[6:])
            if index<len(self.rows):
                self.pos = index
                self.open()
        else:
            step = {'up':-1,'down':1,'left':-ROWS,'right':ROWS}.get(k,0)
            self.pos = max(0,min(len(self.rows)-1,self.pos+step))


    def draw(self,ctx,hit,footer):
        import cairo
        import skin
        black,paper,accent,sub = skin.ink,skin.paper,skin.amber,skin.muted
        tile,dim = 0x2d2622,0x483a31

        def box(*args):
            skin.rect(ctx,*args)
        def label(x,y,s,pt=34,color=paper,width=1200,center=False):
            skin.label(ctx,x,y,clean(s),pt,color,width,center)
        def button(key,x,y,w,h,title,active=False):
            box(x,y,w,h,accent if active else tile,10)
            label(x+w/2,y+h/2,title,32,black if active else paper,w-12,True)
            hit(key,x,y,w,h)
        def icon(x,y,scale,folder,fg,bg):
            if folder:
                rows = (0x780,0xfc0,0xffe,0x802,0xbff,0xa01,0xa01,0xa01,0xa01,0xfff)
            else:
                rows = (0x7e0,0x430,0x428,0x43c,0x404,0x5f4,0x404,0x5e4,0x404,0x7fc)
            for j,bits in enumerate(rows):
                for i in range(12):
                    if bits & (2048>>i):
                        box(x+i*scale,y+j*scale,scale,scale,fg)
        def lines(value,width,limit):
            s = clean(value)
            return [s[i:i+width] for i in range(0,len(s),width)][:limit]
        def stamp(item):
            try:
                return datetime.fromtimestamp(item.modified).strftime('%d %b %Y   %H:%M')
            except (ValueError,OverflowError,OSError):
                return 'Unknown'

        item = self.current
        label(34,43,'Files',58,accent,120)
        full = clean(self.path) if self.path else 'Places'
        label(161,44,full if len(full)<=54 else '...'+full[-51:],33,paper,814)
        button('close',1120,15,130,58,'Close')
        box(30,86,1220,3,dim)
        if self.mode=='list':
            button('left',969,15,62,58,'<')
            button('right',1042,15,62,58,'>')
            box(30,110,378,432,accent,16)
            folder = not item or item.folder
            icon(139,144,13,folder,black,accent)
            if folder:
                box(187,218,10,14,black)
                box(240,218,10,14,black)
                box(205,241,26,6,black)
            label(56,313,item.name if item else 'Empty folder',40,black,331)
            if not self.path:
                label(56,360,item.path,30,black,333)
                label(56,465,'A   Open location',34,black,329)
                label(56,502,'B   Return to menu',30,black,329)
            else:
                if item:
                    label(56,357,item.kind+('   /   '+size(item.length) if not folder else ''),31,black,327)
                    label(56,393,stamp(item),29,black,327)
                if self.disk and self.disk.total:
                    for j in range(20):
                        box(56+16*j,458,13,20,black if j<round(self.disk.used*20/self.disk.total) else 0xd37016)
                    label(56,502,size(self.disk.free)+' free',31,black,330)
            label(42,575,('Sorted by '+self.order if self.path else 'Choose a location')+
                  ('   + hidden' if self.hidden and self.path else ''),29,sub,358)
            top = self.pos//ROWS*ROWS
            for j,entry in enumerate(self.rows[top:top+ROWS]):
                i = top+j
                y = 110+j*66
                focus = i==self.pos
                fg,bg = (black,accent) if focus else (paper,tile)
                box(434,y,816,60,bg,10)
                icon(455,y+15,3,entry.folder,black if focus else accent,bg)
                label(516,y+30,entry.name,35,fg,549)
                label(1156,y+30,'>' if entry.folder else size(entry.length),31,
                      black if focus else sub,158,True)
                hit('entry:'+str(i),434,y,816,60)
            if not item:
                label(842,311,'No visible items',44,paper,715,True)
                label(842,365,'Press X for folder actions',31,sub,710,True)
            label(438,586,('Clipboard    '+clean(self.clip.name)) if self.clip else
                  ('Left / Right    Page' if len(self.rows)>ROWS else 'Up / Down    Select'),28,sub,607)
            label(1150,586,f'{self.pos+1 if item else 0} / {len(self.rows)}',31,accent,192,True)
            footer([('ok',34,214,'A','Open'),('run',275,278,'X','Actions'),
                    ('view',592,310,'Y','Places'),('back',1000,244,'B','Back')])
        elif self.mode=='preview':
            title,content,image = self.content
            label(38,121,item.name,36,accent,765)
            label(1034,121,title,30,sub,424,True)
            box(30,151,1220,450,tile,14)
            if image:
                w,h,data = image
                surface = cairo.ImageSurface.create_for_data(data,cairo.FORMAT_RGB24,w,h,w*4)
                ctx.save()
                ctx.set_source_surface(surface,(1280-w)//2,(752-h)//2)
                ctx.paint()
                ctx.restore()
            else:
                ctx.save()
                ctx.rectangle(46,156,1186,440)
                ctx.clip()
                ctx.select_font_face('DejaVu Sans Mono',0,0)
                ctx.set_font_size(23)
                for j,line in enumerate(content[self.line:self.line+14]):
                    skin.color(ctx,sub)
                    ctx.move_to(50,182+31*j)
                    ctx.show_text(f'{self.line+j+1:5}')
                    skin.color(ctx,paper)
                    ctx.move_to(136,182+31*j)
                    ctx.show_text(line)
                ctx.restore()
                if len(content)>14:
                    box(1235,161+round(422*self.line/len(content)),6,max(6,round(422*14/len(content))),accent)
            footer(([('left',34,360,'<','Previous'),('right',408,340,'>','Next')] if len(content)>14 else [])+
                   [('back',1000,244,'B','Back')])
        elif self.mode=='options':
            label(36,142,'Actions',51,accent,354)
            label(36,203,item.name if item else 'This folder',32,paper,366)
            if self.clip:
                label(36,345,'Clipboard',30,accent,350)
                label(36,383,self.clip.name,30,paper,358)
            if self.path and not writable(self.path):
                label(36,520,'Read-only location',30,sub,366)
            for j,action in enumerate(self.options()):
                button('action:'+str(j),426,109+j*62,818,56,action,j==self.choice)
            footer([('ok',34,330,'A','Select'),('back',1000,244,'B','Back')])
        elif self.mode=='details':
            label(36,132,'Location',34,accent)
            for j,line in enumerate(lines(item.path,65,6)):
                label(36,177+j*40,line,33,paper,1205)
            label(36,467,item.kind,33,accent)
            if item.kind!='Place':
                label(36,528,stamp(item),38)
                if not item.folder:
                    label(812,528,f'{item.length:,} bytes',36,accent,423)
            footer([('back',1000,244,'B','Back')])
        elif self.mode=='name':
            label(37,131,self.title,38,accent,276)
            label(306,131,self.value[-48:]+'_',36,paper,896)
            for j,ch in enumerate(self.keyboard()):
                row = j//10
                width = 122 if row<4 else 244
                button('key:'+str(j),33+(j%10)*width,181+row*83,width-8,74,
                       ch if ch!=' ' else 'SP',self.keypos==j)
            footer([('ok',34,204,'A','Type'),('view',265,246,'Y','Erase'),
                    ('run',562,275,'X','Save'),('back',962,298,'B','Cancel')])
        if self.busy or self.note:
            box(29,548,1220,59,dim,10)
            label(640,577,self.busy or self.note,33,paper,1196,True)
