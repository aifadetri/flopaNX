"""First-launch wizard for the local LCD. No remote text entry or clipboard."""
import os
import subprocess
import threading
import time
import nxdevice as device
import nxexpand as storage


class Setup:
    def __init__(self):
        self.secret = self.value = self.message = ''
        self.shift = self.symbols = False
        self.screen = 'choose'
        self.cursor = 2
        self.result = None
        self.next = 0
        self.options = [False, False]
        self.card = None
        self.gpt = False
        self.report = self.read_result = None
        self.gpt_page = 0
        self.show_shortcut = True

    def open(self, automatic=False):
        self.__init__()
        previous = device.previous()
        # The existing marker also records a deliberate skip. Keep R available
        # in either case, without reading the microSD on every menu redraw.
        self.show_shortcut = previous != ['done']
        if automatic and previous == ['done']:
            return False
        try:
            self.card = storage.inspect_card()
            _, size, total = self.card
            used = os.statvfs('/')
            self.size = '%.1f GiB' % (size/2097152)
            self.target = '%.1f GiB' % (total/2097152)
            self.admin = device.enrolled()
            retry = (size == total and (storage.STATUS.exists() or
                     used.f_blocks * used.f_frsize < total*512*.93))
            self.available = [not self.admin, (size == storage.FACTORY and size < total) or retry]
            self.options = self.available[:]
            self.gpt = size == storage.FACTORY and size < total and device.gpt_candidate()
            if storage.LINK.is_symlink() and device.last_report().startswith('SD4  Restart'):
                self.screen = 'resume'
                self.show_shortcut = True
                return True
            if len(previous) == 4 and previous[0] == 'pending':
                if previous[1] == device.boot_id():
                    self.screen = 'staged'
                elif self.gpt and previous[3] == '1' and (previous[2] == '0' or self.admin):
                    self.screen = 'choose'
                else:
                    failed = []
                    if previous[2] == '1' and not self.admin:
                        failed.append('sudo')
                    if previous[3] == '1' and (size < total or retry):
                        failed.append('storage')
                    if failed:
                        self.screen = 'error'
                        self.message = (device.setup_status() if 'storage' in failed else
                                        'Check sudo. Reopen Setup to retry.')
                    else:
                        self.screen = 'done'
            elif not any(self.available):
                self.screen = 'done'
                self.show_shortcut = False
                return not automatic
            if self.screen == 'done':
                self.show_shortcut = False
        except (OSError, ValueError, KeyError) as err:
            self.screen = 'error'
            self.show_shortcut = True
            self.message = str(err) if isinstance(err, ValueError) else 'Cannot verify the flopaNX microSD.'
            if automatic and not previous:
                return False
        return True

    def save(self, secret, repair):
        try:
            device.stage(secret, self.options[1], self.card, repair=repair)
            try:
                device.mark('pending %s %d %d' % (device.boot_id(), *self.options))
            except OSError:
                pass
            self.result = ('staged', '')
        except ValueError as exc:
            self.result = ('error', str(exc))
        except (OSError, subprocess.SubprocessError) as exc:
            self.result = ('error', 'Check FLOPAOS and reboot. Code '+str(getattr(exc,'errno',None) or 'IO'))
        if self.result[0] == 'error':
            try:
                device.mark('error '+self.result[1])
            except OSError:
                pass

    def read_gpt(self, password):
        try:
            self.read_result = (device.gpt_report.scan(password), '')
        except ValueError as exc:
            self.read_result = (None, str(exc))
        except (OSError, subprocess.SubprocessError):
            self.read_result = (None, 'SD read failed. Check sudo access.')

    def poll(self):
        if self.screen == 'gpt-reading':
            if self.read_result is None:
                return False
            self.report, self.message = self.read_result
            if not self.report:
                self.screen = 'gpt-pass'
            else:
                self.screen = 'gpt-show'
                self.gpt_page = next((i//5 for i,row in enumerate(self.report['rows']) if row[5]),0)
            return True
        if self.screen != 'saving' or time.monotonic() < self.next:
            return False
        self.next = time.monotonic()+.12
        if self.result:
            self.screen, self.message = self.result
            self.show_shortcut = True
        return True

    def action(self, key):
        if self.screen in ('saving','gpt-reading'):
            return
        back = key in ('close','back','menu','esc','cancel')
        if key in ('run','gpt-report') and self.screen in ('choose','error','done','staged','resume'):
            self.before_report = (self.screen,self.message)
            self.screen = 'gpt-pass' if getattr(self,'admin',False) else 'gpt-unavailable'
            self.value = self.message = ''
            self.shift = self.symbols = False
            return
        if self.screen in ('gpt-pass','gpt-show','gpt-unavailable') and back:
            self.screen,self.message = self.before_report
            self.value = ''
            self.report = self.read_result = None
            return
        if self.screen == 'gpt-unavailable':
            return
        if self.screen == 'gpt-show':
            pages = max(1,(len(self.report['rows'])+4)//5)
            if key in ('left','right'):
                self.gpt_page = (self.gpt_page + (1 if key=='right' else -1)) % pages
            return
        if self.screen in ('staged','resume','error','done'):
            if self.screen in ('staged','resume') and key in ('reboot','ok'):
                subprocess.Popen(['/usr/bin/systemctl','reboot'])
                return
            if back or key == 'ok':
                if self.screen in ('done','error'):
                    try:
                        device.mark('done' if self.screen == 'done' else 'error '+self.message)
                    except OSError:
                        pass
                return 'exit'
            return
        if back:
            self.value = self.secret = self.message = ''
            if self.screen != 'choose':
                self.screen = 'choose'
                return
            try:
                device.mark('done')
                self.show_shortcut = False
            except OSError:
                pass
            return 'exit'
        if self.screen == 'choose':
            if key in ('up','down'):
                self.cursor = (self.cursor + (1 if key == 'down' else -1)) % 3
            if key == 'ok':
                key = ('owner','grow','next')[self.cursor]
            if key in ('owner','grow'):
                i = int(key == 'grow')
                self.cursor = i
                if self.available[i]:
                    self.options[i] = not self.options[i]
                self.message = ''
            if key == 'next':
                self.cursor = 2
                if not any(self.options):
                    self.message = 'Select at least one action or press B to skip.'
                else:
                    self.screen = 'password' if self.options[0] else 'confirm'
                    self.shift = self.symbols = False
                    self.message = ''
            return
        if self.screen in ('password','repeat','gpt-pass'):
            if key.startswith('char') and len(self.value) < (128 if self.screen=='gpt-pass' else 64):
                self.value += key[4:]
                self.message = ''
            elif key == 'shift':
                self.shift = not self.shift
            elif key == 'symbols':
                self.symbols = not self.symbols
            elif key == 'erase':
                self.value = self.value[:-1]
            elif key in ('join','ok'):
                if self.screen == 'gpt-pass':
                    self.screen = 'gpt-reading'
                    self.read_result = None
                    worker = threading.Thread(target=self.read_gpt,args=(self.value,))
                    self.value = self.message = ''
                    self.shift = self.symbols = False
                    worker.start()
                    return
                if not device.password_ok(self.value):
                    self.message = 'Use 12 to 64 characters. No spaces at either end.'
                    return
                if self.screen == 'password':
                    self.secret = self.value
                    self.screen = 'repeat'
                elif self.secret != self.value:
                    self.message = 'Passwords differ. Repeat the first password.'
                    self.value = ''
                    return
                else:
                    self.screen = 'confirm'
                self.shift = self.symbols = False
                self.value = self.message = ''
            return
        apply = self.screen == 'confirm' and key in ('apply','run')
        repair = self.screen == 'repair' and key in ('approve','ok')
        if apply and self.gpt and self.options[1]:
            self.screen = 'repair'
            return
        if apply or repair:
            self.screen = 'saving'
            worker = threading.Thread(target=self.save, args=(self.secret,repair))
            self.secret = ''
            worker.start()

    def draw_report(self, g):
        px, block, btn = (g[k] for k in ('px','block','btn'))
        amber, paper, muted, brown = g['orange'], g['paper'], g['mute'], g['skin'].brown
        if self.screen == 'gpt-unavailable':
            px(640,286,'SD report unavailable',59,paper,1140,True)
            px(640,365,'Requires the stock microSD layout and sudo access.',37,muted,1180,True)
            px(640,423,'Check Terminal > Admin. Leave expansion off.',37,muted,1180,True)
            btn('back','B   BACK',42,611,315,80,False,26)
            return
        if self.screen == 'gpt-reading':
            px(640,338,'Reading microSD metadata',59,paper,1140,True)
            px(640,420,'Read only   /   Checking both GPT headers',37,muted,1140,True)
            return
        r = self.report
        px(43,127,'SD  %.1f GiB     Linux  %.1f GiB     MBR  %s' %
           (r['total']/2097152,r['linux']/2097152,r['mbr']),40,paper,955)
        px(1115,127,'READ ONLY',37,amber,240,True)
        px(43,183,'Primary   '+r['primary'],37,muted,570)
        px(642,183,'Backup   '+r['backup'],37,muted,595)
        columns = [(60,74),(153,383),(557,222),(796,224),(1031,195)]
        for (x,w),name in zip(columns,('#',r['source']+' type','Start LBA','End LBA','Size')):
            px(x,243,name,32,amber,w)
        rows = r['rows']
        offset = 5*self.gpt_page
        if not rows:
            px(640,385,'No entries to display',39,muted,1100,True)
        for i,row in enumerate(rows[offset:offset+5]):
            y = 294+52*i
            if i%2 == 0:block(39,y-24,1202,49,brown,8)
            for (x,w),value in zip(columns,row):
                px(x,y,str(value),35,amber if row[5] else paper,w)
        if r['bounds'] and len(rows)<=4:
            px(44,502,'Usable LBA   %d - %d      Entries   %d / 128' %
               (*r['bounds'],len(rows)),32,muted,1190)
        px(44,562,r['message'],39,amber,1190)
        btn('back','B   BACK',42,611,315,80,False,26)
        if len(rows)>5:
            btn('left','<  PREV',388,611,245,80)
            px(815,651,'%d / %d' % (self.gpt_page+1,(len(rows)+4)//5),37,paper,300,True)
            btn('right','NEXT  >',988,611,250,80)
        else:
            px(401,651,'Last LBA   %d    /    Layout unchanged' % (r['total']-1),32,muted,830)

    def draw(self, g):
        if self.screen in ('password','repeat','gpt-pass'):
            g['passkeys'](self)
            return
        px, block, hit, btn = (g[k] for k in ('px','block','hit','btn'))
        amber, paper, ink, muted = (g[k] for k in ('orange','paper','ink','mute'))
        skin = g['skin']
        block(0,0,1280,82,amber)
        report = self.screen.startswith('gpt-')
        px(38,40,'flopaNX    /    '+('GPT REPORT' if report else 'DEVICE SETUP'),49,ink)
        px(965,40,g.get('version_label','0.18.4'),36,ink,140,True)
        skin.battery(g['ctx'],g['battery'](),fg=ink)
        if report:
            self.draw_report(g)
            return
        if self.screen == 'choose':
            px(46,145,'Make this Switch yours',54,paper,590)
            px(46,201,'A  Continue    /    X  Read-only report',31,muted,590)
            btn('gpt-report','X   GPT report',651,127,282,83,False,23)
            btn('view','Y   Diagnostics',947,127,289,83,False,23)
            for i,(name,detail) in enumerate((
                    ('Sudo password', 'Keep current password' if self.admin else 'Create a password for flopa'),
                    ('Expand Linux storage', self.size+'  >  '+self.target if self.available[1] else self.size+'  /  No expansion'))):
                y = 245+i*115
                block(44,y,1192,100,amber if i == self.cursor else skin.brown,14)
                block(48,y+4,1184,92,skin.brown,12)
                px(76,y+49,name,45,paper,470)
                px(548,y+49,detail,36,muted,498)
                on = self.options[i]
                block(1070,y+19,134,62,amber if on else ink,10)
                px(1137,y+49,('ON' if on else 'OFF') if self.available[i] else 'SET',
                   37,ink if on else muted,123,True)
                hit(('owner','grow')[i],44,y,1192,100)
            block(48,495,1184,15,skin.brown)
            block(48,495,max(8,1184*self.card[1]/self.card[2]),15,amber)
            hint = ('Continue and apply before restarting to grow storage.' if self.admin
                    else 'Automatic login stays on. Your password is for sudo only.')
            if self.gpt and self.options[1]:
                hint = 'GPT detected. Review recovery before restarting.'
            px(48,552,self.message or hint,35,muted)
            btn('back','B   LATER',44,607,363,84,False,28)
            btn('next','A   CONTINUE' if self.cursor==2 else 'CONTINUE',435,607,799,84,self.cursor==2,30)
            return
        grow = self.options[1]
        advice = 'Close, then press + and R to retry.'
        if 'GPT' in self.message:
            advice = 'Press X for a read-only GPT report.'
        actions = '  +  '.join(t for t,on in zip(('Set sudo password','Expand to '+getattr(self,'target','')),self.options) if on)
        title,lines = {
            'confirm':('Ready to apply?',(actions,
                'Dedicated flopaNX card only. Back up your files first.' if grow else 'Your existing files and storage size stay unchanged.',
                'This uses all unallocated space. Keep the charger connected.' if grow else 'Automatic login stays on. Keep this card private.',
                'Save open work. Setup runs once at the next boot.')),
            'repair':('Review GPT recovery',(
                'Only for a dedicated flopaNX card with a full backup.',
                'If verified, the old GPT signature will be cleared.',
                'Growing Linux can destroy old data beyond the image.',
                'Shared card, emuMMC or unsure? Press B to cancel.')),
            'saving':('Preparing setup',('Checking FLOPAOS and staging the boot update.','Keep the console powered on.')),
            'staged':('Restart required',('Setup is queued on this microSD.','Restart into flopaNX to apply your choices.','Keep power connected until the menu appears.')),
            'resume':('One more restart',('The partition grew. Linux needs to reload its size.',
                      'Restart into flopaNX to finish growing ext4.', 'Keep the charger connected.')),
            'done':('Setup complete',('Sudo access enabled' if getattr(self,'admin',False) else 'Sudo setup skipped',
                    'Linux partition   /   '+getattr(self,'size',''), 'Check sudo in Terminal > Admin.')),
            'error':('Setup needs attention',(self.message,advice,'Keep the card intact. Do not format it.'))
        }[self.screen]
        px(55,178,title,69,amber,1175)
        spacing = 62 if self.screen == 'repair' else 75
        for i,line in enumerate(lines):
            px(58,282+i*spacing,line,42 if i==0 else 37,paper if i==0 else muted,1170)
        if self.screen in ('error','done','staged','resume'):
            btn('view','Y   Diagnostics',46,490,380,78,False,23)
            btn('gpt-report','X   GPT report',450,490,380,78,False,23)
        if self.screen == 'saving':
            block(56,590,1160,16,skin.brown)
            block(56+int(time.monotonic()*380)%948,590,210,16,amber)
        elif self.screen == 'confirm':
            btn('back','B   BACK',46,605,371,86)
            label = 'X   REVIEW GPT RECOVERY' if self.gpt and grow else 'X   APPLY ON NEXT BOOT'
            btn('apply',label,449,605,783,86,True,28)
        elif self.screen == 'repair':
            # Keep consent outside the previous Apply button's touch area.
            btn('back','B   CANCEL',46,519,371,80)
            btn('approve','A   I BACKED UP / APPLY',449,519,783,80,True,28)
        elif self.screen in ('staged','resume'):
            btn('back','B   LATER',46,605,371,86)
            btn('reboot','A   RESTART NOW',449,605,783,86,True,28)
        else:
            btn('back','A   CLOSE',46,605,1186,86,True,28)
