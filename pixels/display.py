"""Pixel front end for local and browser desktops."""
import json
import socket
import subprocess
from pathlib import Path
import skin

class Display:
    def __init__(self):
        self.proc=self.pipe=None
        self.stage='choose'
        self.index=0
        self.origin='live'
        self.qr=None

    def open(self,origin):
        self.origin=origin
        self.index=int(self.stage=='live')
        if not self.proc:self.stage='choose'

    def start(self):
        if self.proc:return
        self.stage='loading'
        self.pipe,child=socket.socketpair(socket.AF_UNIX,socket.SOCK_DGRAM)
        self.pipe.setblocking(False)
        try:
            self.proc=subprocess.Popen(['/usr/bin/python3','-u',str(Path(__file__).with_name('external.py')),
                str(child.fileno())],pass_fds=(child.fileno(),))
        except OSError:
            self.stage='failed'
            self.msg='Could not start display'
            self.pipe.close()
        finally:child.close()

    def send(self,data):
        try:self.pipe.send(data.encode())
        except OSError:pass

    def stop(self):
        if self.proc:
            self.send('stop')
            self.stage='closing'
        else:self.stage='choose'

    def poll(self):
        if not self.proc:return
        result=None
        try:raw=self.pipe.recv(2048)
        except OSError:raw=None
        if raw and self.stage!='closing':
            data=json.loads(raw)
            self.stage=data['stage']
            result=self.stage
            if self.stage=='waiting':
                from display_qr import QrCode
                self.url,self.fingerprint=data['url'],data['fingerprint']
                self.qr=QrCode.encode_text(self.url,QrCode.Ecc.MEDIUM)
            elif self.stage=='pair':
                self.code,self.peer=data['code'],data['peer']
            elif self.stage=='failed':self.msg=data['msg']
            elif self.stage=='live':self.index=1
        if self.proc.poll() is not None:
            self.proc=None
            self.pipe.close()
            self.qr=None
            if self.stage!='failed':
                self.stage='choose'
                self.index=1
            return 'ended'
        return result

    def action(self,k):
        if k in ('back','menu','close','esc'):
            if self.stage=='end':
                self.stage='live'
                return
            if self.stage not in ('live','choose','failed'):self.stop()
            return self.origin
        if self.stage in ('choose','live'):
            if k in ('up','down','right','left'):self.index=1-self.index
            if k in ('local','browser','ok'):
                if k!='ok':self.index=int(k=='browser')
                if self.index==0:return 'local'
                if self.stage=='live':self.stage='end'
                else:self.start()
        elif k=='ok':
            if self.stage=='pair':
                self.send(self.code)
                self.stage='opening'
            elif self.stage=='end':self.stop()
            elif self.stage=='failed' and not self.proc:self.start()

    def draw(self,c,hit,footer):
        ink,orange,paper=skin.ink,skin.amber,skin.paper
        def rect(*args):skin.rect(c,*args)
        def label(*args):skin.label(c,*args)
        rect(0,0,1280,720,orange)
        rect(0,0,1280,82,ink)
        label(40,40,'flopaNX   /   Desktop',52,orange)
        label(1050,40,'1280 x 720',38,paper,202)
        primary='Select'
        back='Back'
        if self.stage in ('choose','live'):
            for n in range(2):
                x=44+n*610
                on=self.index==n
                fg,bg=(orange,ink) if on else (ink,orange)
                rect(x,128,580,420,ink,24)
                rect(x+6,134,568,408,bg,19)
                if n:
                    rect(x+168,179,244,146,fg,13)
                    rect(x+180,191,220,112,bg)
                    rect(x+275,318,30,30,fg)
                    rect(x+227,344,126,9,fg)
                    for i in range(4):rect(x+241+i*26,269-i*18,18,14+i*18,fg)
                else:
                    rect(x+124,208,332,135,fg,18)
                    rect(x+180,219,220,113,bg)
                    rect(x+139,270,26,8,bg)
                    rect(x+148,261,8,26,bg)
                    for dx,dy in ((0,0),(-12,12),(12,12),(0,24)):rect(x+424+dx,259+dy,8,8,bg)
                    label(x+290,275,'NX',70,fg,182,True)
                title='On Switch' if not n else 'Stop display' if self.stage=='live' else 'External Display'
                hint='Use this screen' if not n else 'Connected  /  '+self.peer if self.stage=='live' else 'Wi-Fi   /   Browser'
                label(x+290,415,title,57,fg,540,True)
                label(x+290,482,hint,33,fg,515,True)
                hit('browser' if n else 'local',x,128,580,420)
        elif self.stage=='waiting':
            back='Cancel'
            primary=''
            rect(40,130,440,440,0xffffff,20)
            size=self.qr.get_size()
            step=425//(size+8)
            start=(440-step*size)//2
            for y in range(size):
                for x in range(size):
                    if self.qr.get_module(x,y):rect(40+start+x*step,130+start+y*step,step,step,0)
            label(517,156,'Open on the same Wi-Fi',49,ink,738)
            rect(515,211,726,84,ink,12)
            label(878,253,self.url,45,orange,698,True)
            label(519,348,'Local certificate  /  SHA-256',34,ink,718)
            for i in range(2):
                label(520,396+i*42,self.fingerprint[i*32:(i+1)*32],31,ink,717,False,False)
            label(519,515,'Check it before accepting the warning.',32,ink,720)
            label(519,561,'Waiting for one browser  /  3 min',29,ink,714)
        elif self.stage=='pair':
            primary='Allow'
            back='Deny'
            label(640,163,'Match this code in your browser',51,ink,1190,True)
            rect(319,221,642,160,ink,20)
            label(640,302,self.code[:3]+' '+self.code[3:],123,orange,594,True)
            label(640,442,self.peer,48,ink,1160,True)
            label(640,516,'Allow full Linux access only on your own device.',36,ink,1190,True)
        else:
            title,hint,primary={
                'opening':('Starting desktop','FlipCTL will stay here',''),
                'loading':('Preparing display','Checking Wi-Fi',''),
                'end':('End external desktop?','Unsaved work in the browser will be lost.','End session'),
                'closing':('Closing display','Please wait',''),
                'failed':('External Display',getattr(self,'msg','Try again'),'Retry'),
            }[self.stage]
            label(640,270,title,76,ink,1180,True)
            label(640,389,hint,46,ink,1180,True)
        buttons=[('back',45,410,'B',back)]
        if primary:buttons.append(('ok',819,430,'A',primary))
        footer(buttons,True)
