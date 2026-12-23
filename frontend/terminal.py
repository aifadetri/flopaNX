"""Full-screen, resumable VTE terminal for the local unprivileged Switchroot session."""
import os,gi,skin,ctypes as C
import grp, pwd
gi.require_version('Gtk','3.0')
gi.require_version('Vte','2.91')
gi.require_version('GdkX11','3.0')
from gi.repository import Gtk,Gdk,GLib,Pango,Vte,GdkX11

css=Gtk.CssProvider()
css.load_from_data(b"""
window, box { background-color: #130f0d; }
box.header { background-color: #ff9214; }
button { font: 37px Born2bSportyV2; color: #fff0cc; background-image: none; background-color: #372e29; border: 0; border-radius: 7px; padding: 0; min-height: 0; min-width: 0; text-shadow: none; box-shadow: none; }
button.action { background-color: #4a3728; color: #ffca8a; font-size: 30px; }
button.hot { font-size: 30px; }
button:active, button.hot { color: #130f0d; background-color: #ff9214; }
box.header button { font: 30px Born2bSportyV2; background-color: #130f0d; color: #ff9214; border-radius: 0; }
label.owner { font: 32px Born2bSportyV2; color: #ffca8a; }
label.brand { font: 43px Born2bSportyV2; color: #130f0d; }
""")
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
window=Gtk.Window()
window.set_title('flopaNX Terminal')
window.set_decorated(False)
window.set_resizable(False)
window.set_default_size(1280,720)
window.move(0,0)
# Desktop mode leaves Openbox running. The LCD is override-redirect, so a
# managed window (even keep_above) may stay underneath it indefinitely.
window.connect('realize',lambda w:w.get_window().set_override_redirect(True))
window.connect('destroy',lambda *_:Gtk.main_quit())
root=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=6)
root.set_border_width(0)
window.add(root)
bar=Gtk.Box(spacing=8)
bar.set_size_request(-1,64)
bar.get_style_context().add_class('header')
root.pack_start(bar,False,False,0)
title=Gtk.Label(label='  >_   flopaNX   /   Terminal')
title.set_xalign(0)
title.get_style_context().add_class('brand')
bar.pack_start(title,True,True,0)
v=Vte.Terminal()
def color(s):
    c=Gdk.RGBA();c.parse(s);return c
v.set_color_background(color('#130f0d'))
v.set_color_foreground(color('#fff4de'))
v.set_color_cursor(color('#ff881c'))
v.set_font(Pango.FontDescription('DejaVu Sans Mono 15'))
v.set_scrollback_lines(3000)
v.set_scroll_on_output(False)
v.set_scroll_on_keystroke(True)
v.set_allow_hyperlink(False)
v.connect('child-exited',lambda *_:Gtk.main_quit())
work=Gtk.Box(spacing=0)
work.set_border_width(12)
pages=Gtk.Stack()
root.pack_start(pages,True,True,0)
pages.add_named(work,'shell')
owner=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=12)
owner.set_border_width(18)
pages.add_named(owner,'owner')
status=Gtk.Label()
status.set_xalign(0)
status.get_style_context().add_class('owner')
owner.pack_start(status,False,False,0)
actions=Gtk.Box(spacing=16)
actions.set_size_request(-1,72)
owner.pack_start(actions,False,False,0)
prompt=None
def active_input():
    # Ignore all input on the account summary. Never send it to the hidden shell.
    return v if pages.get_visible_child_name()=='shell' else prompt
def refocus():
    current=active_input()
    if current is not None:current.grab_focus()
    else:window.set_focus(None)
work.pack_start(v,True,True,0)
decor=Gtk.DrawingArea()
decor.set_size_request(272,175)
def draw_logo(widget,ctx):
    skin.art(ctx,'terminal',(1188,85,464,289),0,(widget.get_allocated_height()-169)//2,272,169)
decor.connect('draw',draw_logo)
work.pack_end(decor,False,False,0)
board=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5)
board.set_border_width(8)
root.pack_end(board,False,False,0)
shift=ctrl=symbols=alt=False
keys=[]
def keyboard():
    board.set_visible(not board.get_visible())
    decor.set_visible(board.get_visible())
    toggle.set_label('Y   Hide keys' if board.get_visible() else 'Y   Keyboard')
    refocus()
def hide():
    if prompt is not None:cancel_task()
    window.hide()
    window.get_display().sync()
    print('HIDDEN',flush=True)
# GDK's regular focus request is routed to Openbox, which ignores
# unmanaged surfaces. Set X input focus directly on our mapped window.
x11=C.CDLL('libX11.so.6')
x11.XOpenDisplay.argtypes=[C.c_char_p]
x11.XOpenDisplay.restype=C.c_void_p
x11.XSetInputFocus.argtypes=[C.c_void_p,C.c_ulong,C.c_int,C.c_ulong]
x11.XSync.argtypes=[C.c_void_p,C.c_int]
display=x11.XOpenDisplay(None)
def focus():
    if not window.get_mapped():return
    surface=window.get_window()
    surface.move(0,0)
    surface.raise_()
    refocus()
    window.get_display().sync()
    if display:
        x11.XSetInputFocus(display,GdkX11.X11Window.get_xid(surface),2,0)
        x11.XSync(display,0)
    else:surface.focus(Gdk.CURRENT_TIME)
def ready():
    if window.get_mapped():
        focus()
        print('READY',flush=True)
    return False
def show():
    window.move(0,0)
    window.show()
    GLib.idle_add(ready)
def button(row,name,cb,width=0,style=None):
    b=Gtk.Button.new_with_label(name)
    b.set_can_focus(False)
    b.set_focus_on_click(False)
    if style:b.get_style_context().add_class(style)
    if width:b.set_size_request(width,-1)
    b.connect('clicked',lambda *_:cb())
    row.pack_start(b,not width,True,0)
    return b
def account(message=''):
    try:
        enabled=(pwd.getpwuid(os.getuid()).pw_name=='flopa' and
                 grp.getgrnam('sudo').gr_gid in os.getgroups())
    except KeyError:
        enabled=False
    actions.set_visible(enabled)
    if enabled:
        status.set_text('flopa   /   sudo group enabled\n'+(message or
                        'Enter your password only at the Linux prompt. Input stays hidden.'))
    else:
        status.set_text('flopa   /   Owner setup required\n'
                        'Power off. Connect the FLOPAOS card to a Mac.\n'
                        'Run Setup.command from flopaNX-Owner-Mac.zip in release v0.15.\n'
                        'Boot the Switch again, then return here to check sudo.')
def end_task(term,message):
    global prompt
    if prompt is not term:return
    prompt=None
    term.destroy()
    account(message)
    owner_button.set_label('Terminal')
    refocus()
def cancel_task():
    if prompt is not None:end_task(prompt,'Closed. Check sudo to verify access.')
def admin_view():
    if prompt is not None:
        cancel_task()
        return
    if pages.get_visible_child_name()=='shell':
        pages.set_visible_child_name('owner')
        title.set_text('  >_   flopaNX   /   Admin')
        owner_button.set_label('Terminal')
        account()
    else:
        pages.set_visible_child_name('shell')
        title.set_text('  >_   flopaNX   /   Terminal')
        owner_button.set_label('Admin')
    refocus()
def start_monitor():
    if prompt is not None:
        print('MONITOR-ERROR',flush=True)
        return
    if pages.get_visible_child_name()=='shell':
        admin_view()
    if not board.get_visible():
        keyboard()
    task('monitor')

def task(change):
    global prompt,ctrl,shift,alt,symbols
    if prompt is not None:return
    ctrl=shift=alt=symbols=False
    refresh()
    term=Vte.Terminal()
    term.set_font(Pango.FontDescription('DejaVu Sans Mono 16'))
    term.set_color_background(color('#130f0d'))
    term.set_color_foreground(color('#fff4de'))
    term.set_scrollback_lines(0)
    prompt=term
    owner.pack_start(term,True,True,0)
    actions.hide()
    status.set_text('flopa   /   '+('Change password' if change else 'Check sudo')+'    •    Input stays hidden')
    owner_button.set_label('Cancel')
    term.show()
    argv=['/usr/bin/passwd'] if change else ['/usr/bin/sudo','-k','--','/usr/bin/true']
    success='Password changed.' if change else 'Verified. sudo accepted your password.'
    if change=='monitor':
        status.set_text('Wi-Fi Monitor   /   Enter your Linux password   /   Input stays hidden')
        argv=['/usr/bin/sudo','-k','--','/usr/local/sbin/nxmon','start']
    def finish_monitor(child,code):
        if prompt is not child:return False
        if code!=0:print('MONITOR-ERROR',flush=True)
        end_task(child,'')
        admin_view()
        hide()
        return False
    def done(child,code):
        if change=='monitor':
            GLib.idle_add(finish_monitor,child,code)
            return
        GLib.idle_add(end_task,child,success if code==0 else
                      'Request failed or cancelled. Try again.')
    term.connect('child-exited',done)
    try:
        ok,_=term.spawn_sync(Vte.PtyFlags.DEFAULT,'/',argv,
                             ['LANG=C.UTF-8','TERM=xterm-256color','PATH=/usr/bin:/bin'],
                             GLib.SpawnFlags.DEFAULT,None,None,None)
        if not ok:raise RuntimeError('No prompt')
    except (GLib.Error,RuntimeError):
        end_task(term,'Could not start the Linux password prompt.')
        return
    refocus()
button(actions,'Check sudo',lambda:task(False))
button(actions,'Change password',lambda:task(True))
owner_button=button(bar,'Admin',admin_view,162,'action')
toggle=button(bar,'Y   Hide keys',keyboard,222,'action')
button(bar,'+   Close',hide,175,'hot')
codes={'ESC':27,'TAB':9,'SPACE':32,'ENTER':13,'DEL':127,'CTRL C':3}
arrows={'↑':'A','↓':'B','→':'C','←':'D'}
normal=['1234567890-','qwertyuiop/','asdfghjkl.:','zxcvbnm,~_=']
special=['!@#$%^&*()+','[]{}<>?'+chr(92)+'|~-',chr(39)+chr(34)+chr(96)+';:$&*%=/',',.012345678']
def refresh():
    for key,b in keys:
        if isinstance(key,tuple):
            r,j=key
            ch=(special if symbols else normal)[r][j]
            b.set_label(ch.upper() if shift else ch)
        elif key in ('CTRL','ALT','SHIFT','#+='):
            on={'ALT':alt,'CTRL':ctrl,'SHIFT':shift,'#+=':symbols}[key]
            ctx=b.get_style_context()
            if on:ctx.add_class('hot')
            else:ctx.remove_class('hot')
            if key=='#+=':b.set_label('ABC' if symbols else key)
def type_key(key):
    global ctrl,shift,symbols,alt
    if key=='ALT':alt=not alt
    elif key=='CTRL':ctrl=not ctrl
    elif key=='SHIFT':shift=not shift
    elif key=='#+=':symbols=not symbols
    else:
        if isinstance(key,tuple):
            i,j=key
            value=(special if symbols else normal)[i][j]
            if shift:value=value.upper()
        elif key in arrows:value=chr(27)+'['+arrows[key]
        else:value=chr(codes[key])
        if ctrl and len(value)==1:value=chr(ord(value.upper())&31)
        if alt:value=chr(27)+value
        target=active_input()
        if target is not None:target.feed_child(value.encode())
        ctrl=shift=alt=False
    refresh()
    refocus()
for i in range(5):
    row=Gtk.Box(spacing=6)
    row.set_homogeneous(True)
    row.set_size_request(-1,62 if i!=4 else 70)
    board.pack_start(row,False,False,0)
    labels=([(i,j) for j in range(11)] if i<4 else ['ESC','TAB','CTRL','ALT','SHIFT','#+=','←','↑','↓','→','SPACE','DEL','ENTER'])
    for k in labels:
        b=button(row,k if isinstance(k,str) else ' ',lambda k=k:type_key(k),style=('hot' if k=='ENTER' else 'action' if isinstance(k,str) else None))
        keys.append((k,b))
refresh()
def handle(fd,cond):
    if cond&(GLib.IO_HUP|GLib.IO_ERR):Gtk.main_quit();return False
    data=os.read(fd,4096)
    if not data:Gtk.main_quit();return False
    for cmd in data.decode().splitlines():
        if cmd=='show':show()
        elif cmd=='hide':hide()
        elif cmd=='focus':focus()
        elif cmd=='keys':keyboard()
        elif cmd=='monitor-auth':start_monitor()
        elif cmd in ('up','down','right','left','ok','back','esc','run','edit'):
            type_key({'up':'↑','down':'↓','left':'←','right':'→','ok':'ENTER','back':'DEL','esc':'ESC','run':'CTRL C','edit':'TAB'}[cmd])
    return True
GLib.io_add_watch(0,GLib.IO_IN|GLib.IO_HUP|GLib.IO_ERR,handle)
root.show_all()
window.realize()
env=os.environ.copy()
env.update(TERM='xterm-256color',COLORTERM='truecolor',FLOPA_APPS='/opt/flopa/home/user/Apps')
v.spawn_sync(Vte.PtyFlags.DEFAULT,os.path.expanduser('~'),['/bin/bash','-i'],[k+'='+val for k,val in env.items()],GLib.SpawnFlags.DEFAULT,None,None,None)
show()
Gtk.main()
