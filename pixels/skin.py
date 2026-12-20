"""Drawing primitives shared by the controls, update picker and VTE keyboard."""
import cairo, ctypes as C
from pathlib import Path
from functools import lru_cache

root=Path(__file__).parent
ink=0x130f0d
paper=0xfff0cc
amber=0xff9214
brown=0x372e29
muted=0xc6ac90
font='Born2bSportyV2'
fc=C.CDLL('libfontconfig.so.1')
fc.FcConfigAppFontAddFile.argtypes=[C.c_void_p,C.c_char_p]
if not fc.FcConfigAppFontAddFile(None,bytes(root/'pixel.ttf')):
    font='DejaVu Sans'

def color(c,n):
    c.set_source_rgb((n>>16)/255,(n>>8&255)/255,(n&255)/255)

def rect(c,x,y,w,h,n,r=0):
    x,y,w,h=map(round,(x,y,w,h))
    color(c,n)
    r=min(r,w//2,h//2)
    if r<2:c.rectangle(x,y,w,h)
    else:
        step=r//2
        c.rectangle(x+r,y,w-2*r,h)
        c.rectangle(x+step,y+step,w-2*step,h-2*step)
        c.rectangle(x,y+r,w,h-2*r)
    c.fill()

def face(c,size,pixel=True):
    c.select_font_face(font if pixel else 'DejaVu Sans',0,0)
    c.set_font_size(size)
    opts=cairo.FontOptions()
    opts.set_antialias(cairo.ANTIALIAS_NONE if pixel else cairo.ANTIALIAS_GRAY)
    c.set_font_options(opts)

def label(c,x,y,val,size=38,fill=paper,maxw=1190,center=False,pixel=True):
    val=str(val).replace(chr(0),'').replace(chr(10),' ')
    pixel=pixel and val.isascii()
    face(c,size if pixel else size*.65,pixel)
    measure=lambda a:c.text_extents(a)[4]
    if measure(val)>maxw:
        lo,hi=0,len(val)
        while lo+1<hi:
            mid=(hi+lo)//2
            if measure(val[:mid]+'...')>maxw:hi=mid
            else:lo=mid
        val=val[:lo]+'...'
    color(c,fill)
    c.move_to(round(x-(measure(val)/2 if center else 0)),round(y+size*(.30 if pixel else .22)))
    c.show_text(val)

@lru_cache(maxsize=3)
def sheet(name):
    raw=(root/(name+'.webp')).read_bytes()
    lib=C.CDLL('libwebp.so.7')
    decode=lib.WebPDecodeBGRAInto
    decode.argtypes=[C.c_char_p,C.c_size_t,C.c_void_p,C.c_size_t,C.c_int]
    decode.restype=C.c_void_p
    img=cairo.ImageSurface(cairo.FORMAT_ARGB32,1672,941)
    buf=img.get_data()
    if not decode(raw,len(raw),C.addressof(C.c_char.from_buffer(buf)),len(buf),img.get_stride()):
        raise RuntimeError('Invalid panel art')
    img.mark_dirty()
    return img

def art(c,name,src,x,y,w,h):
    # Source rectangles refer only to artwork. All UI text, widgets, network
    # state, progress and keyboard controls are drawn by the app.
    sx,sy,sw,sh=src
    c.save()
    c.rectangle(x,y,w,h)
    c.clip()
    c.translate(x,y)
    c.scale(w/sw,h/sh)
    c.set_source_surface(sheet(name),-sx,-sy)
    c.get_source().set_filter(cairo.FILTER_NEAREST)
    c.paint()
    c.restore()

def battery(c,value,x=1180,y=37,fg=amber):
    if not value:return
    label(c,x-85,y,value,33,fg,85)
    rect(c,x,y-13,55,26,fg,4)
    rect(c,x+55,y-7,5,14,fg)
    rect(c,x+4,y-9,47,18,ink if fg==amber else amber)
    rect(c,x+7,y-6,round(min(100,int(value.rstrip('%')))*.41),12,fg)
