"""Full-screen, resumable VTE terminal for the local unprivileged Switchroot session."""
import os,sys,gi
gi.require_version('Gtk','3.0')
gi.require_version('Vte','2.91')
from gi.repository import Gtk,Gdk,GLib,Pango,Vte

css=Gtk.CssProvider()
css.load_from_data(b"""
window, box { background-color: #151316; }
button { font: bold 23px 'DejaVu Sans'; color: #fff3da; background: #312d30; border: 0; border-radius: 12px; box-shadow: none; text-shadow: none; padding: 0; min-height: 0; min-width: 0; }
button:active, button.hot { color: #1b1010; background: #ff881c; }
button.action { background: #46362d; color: #ffb264; font-size: 19px; }
button.action:active { background: #ffad3d; color: #181317; }
label.brand { font: bold 22px 'DejaVu Sans'; color: #ff962c; }
""")
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
window=Gtk.Window()
window.set_title('flopaNX Terminal')
window.set_decorated(False)
window.set_resizable(False)
window.set_default_size(1280,720)
window.move(0,0)
window.set_keep_above(True)
window.connect('destroy',lambda *_:Gtk.main_quit())
root=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=6)
root.set_border_width(10)
window.add(root)
bar=Gtk.Box(spacing=8)
bar.set_size_request(-1,53)
root.pack_start(bar,False,False,0)
title=Gtk.Label(label='  >_   TERMINAL     /     SWITCHROOT')
title.set_xalign(0)
title.get_style_context().add_class('brand')
bar.pack_start(title,True,True,0)
v=Vte.Terminal()
def color(s):
    c=Gdk.RGBA();c.parse(s);return c
v.set_color_background(color('#151316'))
v.set_color_foreground(color('#fff4de'))
v.set_color_cursor(color('#ff881c'))
v.set_font(Pango.FontDescription('DejaVu Sans Mono 15'))
v.set_scrollback_lines(3000)
v.set_scroll_on_output(False)
v.set_scroll_on_keystroke(True)
v.set_allow_hyperlink(False)
v.connect('child-exited',lambda *_:Gtk.main_quit())
root.pack_start(v,True,True,2)
board=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5)
root.pack_end(board,False,False,0)
shift=ctrl=symbols=False
keys=[]
def keyboard():
    board.set_visible(not board.get_visible())
    toggle.set_label('HIDE KEYS' if board.get_visible() else 'KEYBOARD')
    v.grab_focus()
def hide():
    window.hide()
    print('hidden',flush=True)
def show():
    window.move(0,0)
    window.show()
    window.present()
    window.get_window().raise_()
    window.get_window().focus(Gdk.CURRENT_TIME)
    v.grab_focus()
def button(row,name,cb,width=0,style=None):
    b=Gtk.Button.new_with_label(name)
    b.set_can_focus(False)
    b.set_focus_on_click(False)
    if style:b.get_style_context().add_class(style)
    if width:b.set_size_request(width,-1)
    b.connect('clicked',lambda *_:cb())
    row.pack_start(b,not width,True,0)
    return b
toggle=button(bar,'HIDE KEYS',keyboard,168,'action')
button(bar,'FLIPPER  +',hide,167,'hot')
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
        elif key in ('CTRL','SHIFT','#+='):
            on={'CTRL':ctrl,'SHIFT':shift,'#+=':symbols}[key]
            ctx=b.get_style_context()
            if on:ctx.add_class('hot')
            else:ctx.remove_class('hot')
            if key=='#+=':b.set_label('ABC' if symbols else key)
def type_key(key):
    global ctrl,shift,symbols
    if key=='CTRL':ctrl=not ctrl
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
        v.feed_child(value.encode())
        ctrl=shift=False
    refresh()
    v.grab_focus()
for i in range(5):
    row=Gtk.Box(spacing=6)
    row.set_homogeneous(True)
    row.set_size_request(-1,60 if i!=4 else 66)
    board.pack_start(row,False,False,0)
    labels=([(i,j) for j in range(11)] if i<4 else ['ESC','TAB','CTRL','SHIFT','#+=','←','↑','↓','→','SPACE','DEL','ENTER'])
    for k in labels:
        b=button(row,k if isinstance(k,str) else ' ',lambda k=k:type_key(k),style=('hot' if k=='ENTER' else 'action' if k in ('SPACE','TAB','ESC','DEL') else None))
        keys.append((k,b))
refresh()
def handle(fd,cond):
    if cond&(GLib.IO_HUP|GLib.IO_ERR):Gtk.main_quit();return False
    data=os.read(fd,4096)
    if not data:Gtk.main_quit();return False
    for cmd in data.decode().splitlines():
        if cmd=='show':show()
        elif cmd=='hide':hide()
        elif cmd=='keys':keyboard()
        elif cmd in ('up','down','right','left','ok','back','esc','run','edit'):
            type_key({'up':'↑','down':'↓','left':'←','right':'→','ok':'ENTER','back':'DEL','esc':'ESC','run':'CTRL C','edit':'TAB'}[cmd])
    return True
GLib.io_add_watch(0,GLib.IO_IN|GLib.IO_HUP|GLib.IO_ERR,handle)
window.show_all()
show()
env=os.environ.copy()
env.update(TERM='xterm-256color',COLORTERM='truecolor',FLOPA_APPS='/opt/flopa/home/user/Apps')
v.spawn_sync(Vte.PtyFlags.DEFAULT,os.path.expanduser('~'),['/bin/bash','-i'],[k+'='+val for k,val in env.items()],GLib.SpawnFlags.DEFAULT,None,None,None)
Gtk.main()
