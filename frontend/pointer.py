"""X11 pointer driven by Linux evdev, including split controllers."""
import ctypes as C,struct,fcntl,time
def bind(lib,name,result,*args):
    f=getattr(lib,name)
    f.restype=result
    f.argtypes=args
    return f
class Pointer:
    def __init__(self):
        x=C.CDLL('libX11.so.6')
        xt=C.CDLL('libXtst.so.6')
        p,i,l=C.c_void_p,C.c_int,C.c_ulong
        self.d=bind(x,'XOpenDisplay',p,C.c_char_p)(None)
        if not self.d:raise RuntimeError('No display')
        self.move=bind(xt,'XTestFakeRelativeMotionEvent',i,p,i,i,l)
        self.click=bind(xt,'XTestFakeButtonEvent',i,p,C.c_uint,i,l)
        self.flush=bind(x,'XFlush',i,p)
        self.cal={}
        self.buttons=set()
        self.reset()
    def reset(self):
        for b in list(self.buttons):self.button(b,False)
        self.axes={}
        self.keys=set()
        self.frac=[0.,0.]
        self.last=time.monotonic()
        self.wheel=0
        self.cal.clear()
    def button(self,b,pressed):
        if pressed:self.buttons.add(b)
        elif b in self.buttons:self.buttons.remove(b)
        else:return
        self.click(self.d,b,int(pressed),0)
        self.flush(self.d)
    def axis(self,fd,c,v):
        if c in (16,17):
            self.axes[c]=v
            return
        if c not in (0,1,4):return
        if (fd,c) not in self.cal:
            try:
                raw=fcntl.ioctl(fd,0x80184540+c,bytes(24))
                _,lo,hi,*_=struct.unpack('6i',raw)
            except OSError:lo,hi=-32768,32767
            self.cal[fd,c]=((hi+lo)/2,max(1,(hi-lo)/2))
        center,r=self.cal[fd,c]
        a=max(-1,min(1,(v-center)/r))
        self.axes[c]=0 if abs(a)<.19 else (1 if a>0 else -1)*((abs(a)-.19)/.81)**1.6
    def tick(self):
        now=time.monotonic()
        dt=min(.04,now-self.last)
        self.last=now
        dx=[]
        for i,(minus,plus) in enumerate(((546,547),(544,545))):
            a=self.axes.get(i,0)
            step=self.axes.get(i+16,0) or ((plus in self.keys)-(minus in self.keys))
            f=self.frac[i]+(step*345 if step else a*790*getattr(self,"speed",1))*dt
            dx.append(int(f))
            self.frac[i]=f-int(f)
        if any(dx):
            self.move(self.d,*dx,0)
            self.flush(self.d)
        v=self.axes.get(4,0) or ((311 in self.keys)-(310 in self.keys))
        if v and now>=self.wheel:
            b=4 if v<0 else 5
            self.button(b,True);self.button(b,False)
            self.wheel=now+.10/max(.18,abs(v))
