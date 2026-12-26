"""Pixel-painted HOME views. Every value is provided by the current session."""
import time,math
from gi.repository import Gdk
import skin
from systeminfo import size

INK=0x130f0d
TILE=0x2d2622
EDGE=0x483a31
PAPER=0xfff0d1
MUTE=0xc6ac90
THEMES=(0xff9415,0x68e4be,0xffcb72)
NAMES=['Wi-Fi','Bluetooth','Battery','Display','Audio','Performance','Controls','Appearance','System']
SYMBOLS={
'Wi-Fi':[0,0x3fc,0xc03,0,0x1f8,0x204,0,0xf0,0x108,0,0x60,0x60],
'Bluetooth':[0x40,0x60,0x50,0x448,0x250,0x160,0xc0,0x160,0x250,0x448,0x50,0x60,0x40],
'Battery':[0,0,0xffe,0x802,0xb6b,0xb6b,0xb6b,0xb6b,0x802,0xffe,0],
'Display':[0x60,0x861,0x402,0xf0,0x108,0x909,0x909,0x108,0xf0,0x402,0x861,0x60],
'Audio':[0,0x42,0xc1,0x148,0xf45,0xf45,0xf45,0xf45,0x148,0xc1,0x42,0],
'Performance':[0x18,0x30,0x60,0xc0,0x180,0x3fc,0x3fc,0x18,0x30,0x60,0xc0,0x180],
'Controls':[0,0,0x7fe,0x801,0xa05,0xf0b,0xa05,0x801,0x9f9,0xa05,0x402,0],
'Appearance':[0x100,0x100,0x380,0x440,0x882,0x444,0x39f,0x104,0x104,0,0x20,0],
'System':[0xe0,0x4e2,0x7fe,0x3fc,0x318,0xf0f,0xf0f,0x318,0x3fc,0x7fe,0x4e2,0xe0],
'Home':[0x60,0xf0,0x198,0x30c,0x606,0xc03,0x402,0x4f2,0x492,0x492,0x492,0xf9f],
'Tasks':[0xff0,0x810,0x810,0x9ff,0x901,0x901,0xf01,0x101,0x101,0x101,0x1ff],
'Monitor':[0,0x100,0x100,0x100,0x280,0x290,0x694,0xc5b,0x40,0x40,0x40,0],
'FlipCTL':[0xfff,0x801,0xbfd,0xa05,0xa05,0xbfd,0x801,0x885,0x9c9,0x885,0x801,0xfff],
'Terminal':[0xfff,0x801,0xa01,0x901,0x881,0x841,0x881,0x901,0xa7d,0x801,0xfff],
'Desktop':[0xfff,0x801,0x801,0x801,0x801,0x801,0xfff,0x60,0x60,0x60,0x3fc],
}
def percent(n):
    return '--' if n is None else str(round(n))+'%'
def temperature(n):
    return '--' if n is None else str(round(n))+' C'
def power(n):
    return '--' if n is None else '%.1f W'%n
def switch(n):
    return '--' if n is None else 'On' if n else 'Off'

class View:
    def __init__(self,home,c):
        self.h=home
        self.c=c
        self.a=THEMES[home.prefs['theme']]
        self.m=home.metrics
        self.t=time.monotonic() if home.prefs['animations'] else 0
        self.h.hits=[]
    def box(self,x,y,w,h,color,r=0):
        skin.rect(self.c,x,y,w,h,color,r)
    def text(self,x,y,s,n=33,col=PAPER,width=700,center=False):
        skin.label(self.c,x,y,str(s),n,col,width,center)
    def hit(self,key,x,y,w,h):
        self.h.hits.append((key,x,y,w,h))
    def icon(self,name,x,y,u,col):
        for j,row in enumerate(SYMBOLS.get(name,SYMBOLS['Home'])):
            for i in range(12):
                if row&(2048>>i):self.box(x+i*u,y+j*u,u,u,col)
    def shot(self,pix,x,y,w,h):
        if not pix:return
        c=self.c
        c.save()
        c.rectangle(x,y,w,h);c.clip()
        c.translate(x,y)
        c.scale(w/pix.get_width(),h/pix.get_height())
        Gdk.cairo_set_source_pixbuf(c,pix,0,0)
        c.paint()
        c.restore()
    def bar(self,x,y,w,h,value,fg,bg=EDGE,count=24):
        unit=w/count
        for i in range(count):
            self.box(x+int(unit*i),y,max(2,int(unit)-3),h,fg if i*100<count*(value or 0) else bg)
    def dolphin(self,x,y,u):
        # A few animated pixels, drawn from the console palette.
        low=(self.m.get('charge') if self.m.get('charge') is not None else 100)<18
        hot=(self.m.get('temp') or 0)>75
        lift=round(math.sin(self.t*3)*1.5)
        rows=['          ####','         #ooo#','       ##oooo#','     ##ooooooo###','    #oooooooooooo#','   #oooooooooooooo#','  #ooooooooooooooo#','  #ooooooooooooooo####',' #ooooooowwwwwwwwwwwww#',' #ooooowwwwwwwwwww####',' #oooowwwwwwwww###',' #ooowww######',' #oowww#ooo#',' #ooww# ##','  #ow#','  #oo#','###ooo###','#ooo#ooo#','###  ###']
        for j,row in enumerate(rows):
            for i,ch in enumerate(row):
                if ch==' ':continue
                xx=x+(i+(round(math.sin(self.t*5)) if j>14 else 0))*u
                self.box(xx,y+(j+lift)*u,u,u,{'#':INK,'o':self.a,'w':PAPER}[ch])
        self.box(x+13*u,y+(5+lift)*u,2*u,u if low or hot or self.t%4>3.74 else 2*u,INK)
        self.box(x+15*u,y+(8+lift)*u,5*u,u,INK)
        self.box(x+14*u,y+(9 if low else 7)*u+lift*u,u,u,INK)
        for k in range(3):
            off=(self.t*6+k*7)%21
            self.box(x+u*(21+k*2),y+u*(6-off*.43),u*2,u*2,INK)
            self.box(x+u*(21+k*2)+1,y+u*(6-off*.43)+1,u*2-2,u*2-2,self.a)
        return 'Cooling down' if hot else 'Feed me power' if low else 'Charging up' if self.m.get('status')=='Charging' else 'All systems go'
    def head(self,title):
        self.box(0,0,1280,720,INK)
        self.icon('Home',34,23,3,self.a)
        self.text(87,41,'flopaNX',49,self.a)
        self.text(277,41,'/   '+title,41,PAPER,650)
        self.text(936,42,time.strftime('%H:%M'),34,PAPER,118)
        self.text(1050,42,percent(self.m['charge']) if self.m.get('charge') is not None else self.h.version,28,self.a,85)
        self.box(1141,18,106,49,TILE,10)
        self.text(1194,41,'Close',28,PAPER,90,True)
        self.hit('close',1135,8,121,66)
        self.box(31,83,1218,3,EDGE)
    def foot(self,items):
        self.box(30,636,1220,3,EDGE)
        x=34
        for key,title,action in items:
            wide=max(42,len(key)*18+14)
            self.box(x,659,wide,42,self.a,8)
            self.text(x+wide//2,680,key,30,INK,wide-5,True)
            w=min(302,len(title)*17+50)
            self.text(x+wide+12,680,title,30,PAPER,w-22)
            self.hit(action,x-4,645,wide+w,74)
            x+=wide+w
    def quick(self):
        h=self.h
        self.shot(h.backdrop,0,0,1280,720)
        self.c.set_source_rgba(0,0,0,.49);self.c.paint()
        self.hit('close',0,0,736,720)
        offset=max(0,1-(self.t-h.opened)/.16)**3 if self.t else 0
        self.c.save()
        self.c.translate(round(544*offset),0)
        self.box(736,0,544,720,INK)
        self.box(736,0,6,720,self.a)
        self.icon('Home',766,24,3,self.a)
        self.text(821,40,'Quick settings',43,PAPER,300)
        self.text(1146,41,time.strftime('%H:%M'),33,self.a,118)
        for i,(name,key) in enumerate([('Display','level'),('Audio','volume')]):
            y=84+83*i
            on=h.pos==i
            val=h.hardware.get(key)
            self.box(766,y,489,71,self.a if on else TILE,12)
            self.icon(name,785,y+18,3,INK if on else self.a)
            self.bar(841,y+23,290,25,val,INK if on else self.a,0xdb7814 if on else EDGE,18)
            self.text(1191,y+34,percent(val),32,INK if on else PAPER,94,True)
            self.hit(('level',key),766,y,489,71)
        for i,key in enumerate(['wifi','bt']):
            x=766+i*250
            fg=INK if h.pos==i+2 else PAPER
            self.box(x,250,239,72,self.a if fg==INK else TILE,12)
            self.icon(NAMES[i],x+16,267,3,INK if fg==INK else self.a)
            self.text(x+65,286,'Wi-Fi' if not i else 'BT',32,fg,91)
            self.text(x+186,286,switch(h.hardware.get(key)),31,fg,75,True)
            self.hit(i+2,x,250,239,72)
        self.box(766,334,489,65,self.a if h.pos==4 else TILE,12)
        fg=INK if h.pos==4 else PAPER
        self.icon('Performance',785,348,3,INK if h.pos==4 else self.a)
        self.text(840,366,'Profile',32,fg)
        self.text(1000,366,'< '+h.value('profile')+' >',31,fg,244)
        self.hit(4,766,334,489,65)
        for i,label in enumerate(['Settings','Tasks','Monitor']):
            x=766+166*i
            on=h.pos==i+5
            self.box(x,414,157,98,self.a if on else TILE,12)
            self.icon('System' if i==0 else label,x+60,427,3,INK if on else self.a)
            self.text(x+78,488,label,29,INK if on else PAPER,147,True)
            self.hit(i+5,x,414,157,98)
        self.box(766,529,489,125,self.a,13)
        mood=self.dolphin(783,546,5)
        self.text(937,559,mood,35,INK,303)
        line1=percent(self.m['charge']) if self.m.get('charge') is not None else 'RAM '+percent(self.m.get('ram'))
        line2=temperature(self.m['temp']) if self.m.get('temp') else 'CPU '+percent(h.average())
        self.text(937,598,line1+'   /   '+line2,30,INK,300)
        info=[x for x in (self.m.get('remaining'),power(self.m.get('watts'))) if x and x!='--']
        self.text(937,632,'    '.join(info) or self.m.get('ip','Offline'),25,INK,300)
        if h.update_version:
            self.box(766,665,489,46,self.a,8)
            self.text(1010,687,'Update available    v'+h.update_version+'   >',29,INK,465,True)
            self.hit('updates',766,657,489,63)
        else:
            self.text(768,686,'D-PAD   Adjust     A   Select     B   Back',26,MUTE,489)
            self.hit('back',1120,658,150,62)
        self.c.restore()
    def center(self):
        self.head('Control center')
        summaries=self.h.summaries()
        for i,title in enumerate(NAMES):
            x=32+i%3*408;y=107+i//3*174
            on=self.h.pos==i
            self.box(x,y,396,158,self.a if on else TILE,18)
            self.box(x+20,y+33,91,91,INK,12)
            self.icon(title,x+36,y+49,5,self.a)
            self.text(x+132,y+58,title,40,INK if on else PAPER,250)
            self.text(x+132,y+104,summaries[i],30,INK if on else MUTE,243)
            self.hit(i,x,y,396,158)
        self.foot([('A','Open','ok'),('X','Tasks','x'),('Y','Monitor','y'),('B','Back','back')])
    def settings(self):
        h=self.h
        self.head('Settings   /   '+(NAMES+['Storage'])[h.category])
        self.box(32,108,344,505,self.a,18)
        self.icon((NAMES+['System'])[h.category],60,140,6,INK)
        self.text(60,272,(NAMES+['Storage'])[h.category],46,INK,308)
        self.text(60,321,'flopaNX   /   '+h.version,29,INK)
        self.dolphin(95,403,8)
        rows=h.rows()
        for i,(key,title,val) in enumerate(rows):
            y=108+i*84
            on=h.pos==i
            self.box(396,y,849,74,self.a if on else TILE,11)
            self.text(420,y+36,title,34,INK if on else PAPER,462)
            self.text(1056,y+36,val,31,INK if on else self.a,330,True)
            self.hit(i,396,y,849,74)
        self.foot([('L/R','Change','right'),('A','Select','ok'),('B','Back','back')])
    def graph(self,x,y,w,height,values,ceiling):
        for i in range(4):self.box(x,y+height*i//3,w,2,EDGE)
        for j,v in enumerate(list(values)[-48:]):
            bar=max(2,min(height,round(height*v/max(1,ceiling))))
            self.box(x+j*w//48,y+height-bar,w//48-3,bar,self.a)
    def monitor(self):
        h=self.h;m=self.m
        self.head('System monitor')
        for x,title,value,history,ceiling in [(32,'CPU',percent(h.average()),h.usage,100),
                (444,'Memory',percent(m.get('ram')),h.memory,100),(856,'Network',size(m.get('rx'))+'/s',h.traffic,max(h.traffic or [1]))]:
            self.box(x,110,391,178,TILE,14)
            self.text(x+18,145,title,37,PAPER,172)
            self.text(x+286,145,value,35,self.a,196,True)
            self.graph(x+19,187,354,74,history,ceiling)
        self.box(32,305,391,308,TILE,14)
        self.text(51,338,'Cores',36,self.a)
        for i,val in enumerate(m.get('cpu',[])[:6]):
            y=378+i*39
            self.text(51,y,'#'+str(i),28)
            self.bar(96,y-9,216,18,val,self.a,EDGE,16)
            self.text(358,y,percent(val),28,PAPER,82,True)
        for x,rows in [(444,[('RAM',m.get('mem')),('Swap',m.get('swap')),('Temp',temperature(m.get('temp'))),('Fan',str(m['rpm'])+' RPM' if m.get('rpm') is not None else '--'),('Power',power(m.get('watts')))]),
                       (856,[('Link',m.get('iface')),('IP',m.get('ip')),('Signal',m.get('signal')),('Down',size(m.get('rx'))+'/s'),('Up',size(m.get('tx'))+'/s')])]:
            self.box(x,305,391,308,TILE,14)
            for i,(label,val) in enumerate(rows):
                self.text(x+19,342+57*i,label,31,MUTE,114)
                self.text(x+140,342+57*i,val or '--',30,PAPER,240)
        self.foot([('A','Pause' if not h.paused else 'Resume','ok'),('X','Tasks','x'),('Y','Settings','y'),('B','Back','back')])
    def tasks(self):
        h=self.h
        self.head('Task manager')
        start=h.pos//3*3
        for i,(name,key,proc,pix,stats) in enumerate(h.cards[start:start+3]):
            x=32+408*i
            on=start+i==h.pos
            self.box(x,126,396,394,self.a if on else TILE,16)
            self.box(x+13,140,370,208,INK,10)
            if pix:self.shot(pix,x+13,140,370,208)
            else:self.icon(key if key in SYMBOLS else 'Tasks',x+150,197,8,self.a)
            fg=INK if on else PAPER
            self.text(x+24,393,name,41,fg,351)
            self.text(x+24,444,stats,30,fg,350)
            self.text(x+24,488,'Running' if proc else 'Open',28,fg if on else self.a,340)
            self.hit(i+start,x,126,396,394)
        self.text(32,577,'<   '+str(h.pos+1)+' / '+str(len(h.cards))+'   >',32,self.a,222)
        self.hit('left',28,530,94,97);self.hit('right',123,530,94,97)
        self.text(263,578,'CPU  '+percent(h.average())+'     RAM  '+str(self.m.get('mem','--')),34,PAPER,930)
        self.foot([('A','Switch','ok'),('X','End task','x'),('Y','FlipCTL apps','y'),('B','Back','back')])
    def diagnostics(self):
        self.head('Device diagnostics')
        for i,(name,detail) in enumerate(self.h.report or [('Checking','Reading system status...')]):
            y=107+86*i
            self.box(32,y,1216,76,TILE,12)
            self.box(32,y+12,6,52,self.a if i%2==0 else EDGE,3)
            self.text(58,y+37,name,33,self.a if i%2==0 else MUTE,300)
            self.text(376,y+37,detail,31,PAPER,848)
        self.foot([('A','Refresh','ok'),('X','GPT report','x'),('B','Back','back')])
    def logs(self):
        h=self.h
        self.head('Panel log')
        for i,line in enumerate(h.logs[max(0,len(h.logs)-h.pos-13):len(h.logs)-h.pos]):
            self.text(38,121+39*i,line,27,PAPER if i%2 else MUTE,1200)
        self.foot([('UP','Older','up'),('DN','Newer','down'),('B','Back','back')])
    def paint(self):
        h=self.h
        getattr(self,h.page)()
        if h.confirm:
            self.c.set_source_rgba(0,0,0,.68);self.c.paint()
            self.h.hits=[]
            self.box(243,193,794,329,self.a,18)
            self.text(640,266,h.confirm[0],48,INK,720,True)
            self.text(640,333,h.confirm[1],31,INK,718,True)
            for i,(label,key) in enumerate([('B   Cancel','back'),('A   Confirm','ok')]):
                self.box(295+361*i,394,331,84,INK,12)
                self.text(460+361*i,435,label,36,PAPER,306,True)
                self.hit(key,295+361*i,394,331,84)
        if h.message and time.monotonic()<h.until:
            self.box(146,558,988,68,self.a,14)
            self.text(640,592,h.message,33,INK,950,True)
