# Render the upstream 0.2.0 parallax scene at native LCD resolution.
# The build inserts the sprites and ARM64 adapters into the signed OTA here.
# @resources
from PIL import Image,ImageOps,ImageDraw,ImageFont
for name,encoded in (('profile.so',PROFILE_SO),('scene.so',SCENE_SO)):
    (runtime/name).write_bytes(base64.b64decode(encoded))
class Ocean:
    def __init__(self):
        self.lib=C.CDLL(str(runtime/'scene.so'))
        self.lib.draw.argtypes=[C.c_uint,C.c_float]
        self.lib.draw.restype=C.c_uint
        self.sprites=[]
        for blob in SPRITES.values():
            img=Image.open(io.BytesIO(base64.b64decode(blob))).convert('RGBA')
            self.sprites.append((img,ImageOps.mirror(img)))
        self.cb=C.CFUNCTYPE(None,I,I,I,I,I)(self.paint)
        self.lib.on_sprite(self.cb)
        self.font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',10)
        self.reset()
    def paint(self,i,x,y,flip,alpha):
        sprite=self.sprites[i][bool(flip)]
        mask=sprite.getchannel('A')
        if alpha!=255:mask=mask.point(lambda n:n*alpha//255)
        self.img.paste(sprite,(x,y),mask)
    def reset(self):
        self.lib.reset()
        self.start=now()
        self.next=0
        self.speed=0
        self.stamp=0
        self.charge=False
        self.info=''
    def render(self,loading):
        tick=now()
        ms=int((tick-self.start)*1000)
        if tick>self.stamp:
            self.stamp=tick+8
            self.info=battery()
            try:self.charge=any(Path(p).read_text().strip()=='Charging' for p in glob.glob('/sys/class/power_supply/*/status'))
            except OSError:self.charge=False
        self.img=Image.new('RGB',(256,144),'white')
        delay=self.lib.draw(ms,self.speed or (-24 if self.charge or loading and ms>1600 else 0))
        self.next=tick+max(.045,min(delay/1000,.1 if loading else .45))
        pen=ImageDraw.Draw(self.img)
        def label(x,y,msg,align='la'):
            pen.text((x,y),msg,font=self.font,fill='black',anchor=align,stroke_width=1,stroke_fill='white')
        if loading:
            label(128,101,engine_status,'ma')
            pen.rounded_rectangle((38,116,218,122),radius=3,fill='white',outline='black')
            n=int(176*engine_percent/100)
            if n:pen.rectangle((40,118,39+n,120),fill='black')
            if not engine_done and ms>2500:label(128,127,'B   ·   Use installed version','ma')
        else:
            label(6,5,'flopaNX')
            if self.info:label(250,5,('⚡ ' if self.charge else '')+self.info,'ra')
            if ms<3400:label(128,113,'◀   Swim   ▶      A   Return','ma')
        return self.img.convert('L').tobytes()
