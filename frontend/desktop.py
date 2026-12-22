"""flopaNX X11 desktop. Launched for the current unprivileged user."""
import os, sys, time, subprocess, signal
from pathlib import Path
import xml.etree.ElementTree as ET
import gi
gi.require_version('Gtk','3.0')
gi.require_version('Wnck','3.0')
from gi.repository import Gtk,Gdk,Gio,GLib,Wnck,GdkX11

base=Path(__file__).parent
runtime=Path(os.environ['XDG_RUNTIME_DIR'])
external=os.environ.get('NX_EXTERNAL')=='1'
config=runtime/'flopanx-openbox.xml'
ns='http://openbox.org/3.4/rc'
ET.register_namespace('',ns)
tree=ET.parse('/etc/xdg/openbox/rc.xml')
root=tree.getroot()
def field(name,value):
    el=root.find('/'.join('{'+ns+'}'+p for p in name.split('/')))
    if el is not None:el.text=str(value)
field('theme/name','Breeze-ob')
field('desktops/number',2)
field('desktops/firstdesk',2)
field('desktops/popupTime',0)
field('margins/top',64)
field('focus/focusNew','yes')
rules=root.find('{'+ns+'}applications')
if rules is not None:
    app=ET.SubElement(rules,'application',{'class':'Nemo','type':'normal'})
    pos=ET.SubElement(app,'position',{'force':'yes'})
    ET.SubElement(pos,'x').text='380'
    ET.SubElement(pos,'y').text='48'
for parent in root.iter():
    for item in list(parent):
        if item.tag.endswith(('mousebind','keybind')) and any('Desktop' in a.get('name','') or 'ToDesktop' in a.get('name','') for a in item.iter()):
            parent.remove(item)
tree.write(config,encoding='utf-8',xml_declaration=True)
def launch(*args):
    return subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=sys.stderr)
screen=Wnck.Screen.get_default()
screen.force_update()
wm=None
if not screen.get_window_manager_name():
    wm=launch('openbox','--config-file',str(config))
    for _ in range(60):
        time.sleep(.04)
        while Gtk.events_pending():Gtk.main_iteration_do(False)
        screen.force_update()
        if screen.get_window_manager_name():break
if not screen.get_window_manager_name():raise RuntimeError('Openbox did not start')
subprocess.run(['xsetroot','-cursor_name','left_ptr'])
subprocess.run(['feh','--no-fehbg','--bg-scale',str(base/'desktop.png')])
css=Gtk.CssProvider()
css.load_from_data(b"""
#strip, popover.background, #apps {background:#19171e;color:#ffeeda;}
button {background:#302c35; color:#fff0df; border:none;box-shadow:none;
  padding:6px 12px; border-radius:9px; font: bold 15px Sans;text-shadow:none;}
button:hover, button:checked {background:#514052;}
button:active {background:#9e4c26;}
button#home {background:#ff8823;color:#1b1212;font-weight:900;}
button#home:hover {background:#ffb456;}
button#toggle {color:#ffb164;}
#time {font:bold 17px Monospace;color:#ffeacb;padding:0 6px;}
#apps button {padding:12px 9px; font:15px Sans;}
entry {font:17px Sans;padding:6px;}
""")
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,700)
bar=Gtk.Window()
bar.set_name('strip')
bar.set_title('flopaNX Desktop')
bar.set_type_hint(Gdk.WindowTypeHint.DOCK)
bar.set_skip_taskbar_hint(True)
bar.set_accept_focus(False)
bar.set_decorated(False)
bar.set_keep_above(True)
bar.connect("realize",lambda w:w.get_window().set_override_redirect(True))
bar.set_default_size(Gdk.Screen.get_default().get_width(),62)
bar.move(0,0)
box=Gtk.Box(spacing=7)
box.set_border_width(8)
bar.add(box)
def button(label,icon,fn,style='',container=box):
    b=Gtk.Button(label=label)
    b.set_name(style)
    if icon:
        b.set_image(Gtk.Image.new_from_icon_name(icon,Gtk.IconSize.LARGE_TOOLBAR))
        b.set_always_show_image(True)
    b.connect('clicked',lambda *_:fn())
    b.set_can_focus(False)
    container.pack_start(b,False,False,0)
    return b
def go(i):
    screen.force_update()
    ws=screen.get_workspace(i)
    if ws:ws.activate(GdkX11.x11_get_server_time(bar.get_window()))
active=False
osk=None
def hide():
    global active
    if not active:return
    if external:
        Gtk.main_quit()
        return
    active=False
    popup.hide()
    if osk:osk.hide()
    go(0)
    bar.hide()
    Gdk.flush()
    print('HIDE',flush=True)
def show():
    global active
    active=True
    bar.show_all()
    bar.move(0,0)
    bar.get_window().raise_()
    go(1)
    print('READY',flush=True)
def keys():
    global osk
    if osk is not None and osk.get_visible():osk.hide();return
    if osk is None:
        import ctypes as C
        from pointer import bind
        p,i,l=C.c_void_p,C.c_int,C.c_ulong
        x=C.CDLL('libX11.so.6')
        xt=C.CDLL('libXtst.so.6')
        d=bind(x,'XOpenDisplay',p,C.c_char_p)(None)
        code=bind(x,'XKeysymToKeycode',C.c_ubyte,p,l)
        fake=bind(xt,'XTestFakeKeyEvent',i,p,C.c_uint,i,l)
        sync=bind(x,'XFlush',i,p)
        osk=Gtk.Window()
        osk.set_accept_focus(False)
        osk.set_name('strip')
        osk.set_decorated(False)
        osk.set_skip_taskbar_hint(True)
        osk.connect("realize",lambda w:w.get_window().set_override_redirect(True))
        rows=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5)
        rows.set_border_width(7)
        osk.add(rows)
        mods={}
        letters=[]
        def update(*_):
            for b,lo,hi in letters:b.set_label(hi if mods['Shift'].get_active() else lo)
        def send(keysym):
            held=[code(d,mod) for label,mod in [('Ctrl',0xffe3),('Alt',0xffe9),('Shift',0xffe1)] if mods[label].get_active()]
            key=code(d,keysym)
            if not key:return
            for k in held+[key]:fake(d,k,1,0)
            for k in [key]+held[::-1]:fake(d,k,0,0)
            sync(d)
            for b in mods.values():b.set_active(False)
        for n,(lo,hi) in enumerate([('1234567890-=','!@#$%^&*()_+'),('qwertyuiop[]','QWERTYUIOP{}'),("asdfghjkl;'","ASDFGHJKL:\""),('zxcvbnm,./','ZXCVBNM<>?'),('','')]):
            row=Gtk.Box(spacing=5)
            rows.pack_start(row,True,True,0)
            def special(text,sym):
                if text in ('Shift','Ctrl','Alt'):
                    b=Gtk.ToggleButton(label=text)
                    b.set_can_focus(False)
                    mods[text]=b
                    if text=='Shift':b.connect('toggled',update)
                    row.pack_start(b,False,False,0)
                else:b=button(text,None,(lambda:send(sym)) if sym else keys,container=row)
                row.set_child_packing(b,True,True,0,Gtk.PackType.START)
            if n==1:special('Tab',0xff09)
            if n==3:special('Shift',0)
            for ch,upper in zip(lo,hi):
                b=button(ch,None,lambda v=ord(ch):send(v),container=row)
                row.set_child_packing(b,True,True,0,Gtk.PackType.START)
                letters.append((b,ch,upper))
            if n==0:special('Delete',0xff08)
            if n==2:special('Enter',0xff0d)
            if n==3:special('↑',0xff52)
            if n==4:
                for name,val in [('Esc',0xff1b),('Ctrl',0),('Alt',0),('             Space             ',32),('←',0xff51),('↓',0xff54),('→',0xff53),('Hide',0)]:special(name,val)
        osk.set_default_size(1120,282)
    osk.move(80,430)
    osk.show_all()
    osk.get_window().raise_()
def terminal():
    launch('xterm','-fa','DejaVu Sans Mono','-fs','13','-geometry','78x23+128+112','-bg','#18161e','-fg','#fff2dd','-cr','#ff8823','-T','flopaNX Terminal')
def files():launch('nemo','--no-desktop',str(Path.home()))
def web():
    # Use Debian Chromium with its own sandbox and profile. Switchroot's legacy
    # launcher adds unsafe flags, so it isn't used by either browser shortcut.
    profile=Path.home()/('.local/share/flopanx-external-web' if external else '.local/share/flopanx-web')
    profile.mkdir(mode=0o700,parents=True,exist_ok=True)
    downloads=Path.home()/'Downloads'
    downloads.mkdir(exist_ok=True)
    auth=os.environ.get('XAUTHORITY') or str(Path.home()/'.Xauthority')
    launch('/usr/bin/bwrap','--die-with-parent','--unshare-pid','--unshare-ipc',
           '--ro-bind','/opt/flopa/usr','/usr','--ro-bind','/opt/flopa/etc','/etc',
           '--symlink','usr/bin','/bin','--symlink','usr/lib','/lib','--symlink','usr/sbin','/sbin',
           '--proc','/proc','--dev','/dev','--tmpfs','/dev/shm','--tmpfs','/tmp',
           '--ro-bind','/tmp/.X11-unix','/tmp/.X11-unix','--ro-bind',auth,'/run/nx-auth',
           '--bind',str(profile),'/home/user','--bind',str(downloads),'/home/user/Downloads',
           '--chdir','/home/user','--clearenv','--setenv','HOME','/home/user',
           '--setenv','PATH','/usr/bin:/bin','--setenv','LANG','C.UTF-8',
           '--setenv','DISPLAY',os.environ['DISPLAY'],'--setenv','XAUTHORITY','/run/nx-auth',
           '/usr/bin/chromium','--no-first-run','--no-default-browser-check','--window-size=1090,585','--window-position=80,80')
apps=button('flopaNX','view-app-grid-symbolic',lambda:menu(),'home')
button('Files','folder',files)
button('Web','web-browser',web)
button('Terminal','utilities-terminal',terminal)
studio=None
def python_apps():
    global studio
    if studio is None:
        from editor import Editor
        studio=Editor(hide)
    studio.present()
button('Python','text-x-python',python_apps,'toggle')
tasks=Wnck.Tasklist.new()
tasks.set_grouping(Wnck.TasklistGroupingType.AUTO_GROUP)
tasks.set_include_all_workspaces(False)
box.pack_start(tasks,True,True,0)
button('Keys','input-keyboard',keys)
clock=Gtk.Label()
clock.set_name('time')
box.pack_start(clock,False,False,0)
if not external:button('Flipper','go-previous-symbolic',hide,'toggle')
def tick():
    clock.set_text(time.strftime('%H:%M'))
    if wm and wm.poll() is not None:Gtk.main_quit()
    return True
tick()
GLib.timeout_add_seconds(2,tick)
popup=Gtk.Window()
popup.set_title('flopaNX Apps')
popup.set_name('apps')
popup.set_decorated(False)
popup.set_keep_above(True)
popup.set_skip_taskbar_hint(True)
popup.set_resizable(False)
popup.move(8,66)
popup.connect('delete-event',lambda *_:popup.hide() or True)
popup.connect('focus-out-event',lambda *_:popup.hide() or False)
popup.connect('key-press-event',lambda _,e:e.keyval==Gdk.KEY_Escape and (popup.hide() or True))
content=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8)
content.set_border_width(12)
content.set_name('apps')
popup.add(content)
search=Gtk.SearchEntry()
search.set_placeholder_text('Find an application')
content.pack_start(search,False,False,0)
scroll=Gtk.ScrolledWindow()
scroll.set_size_request(404,425)
scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
content.pack_start(scroll,True,True,0)
choices=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=4)
scroll.add(choices)
def start(a):
    popup.hide()
    try:a.launch([],None)
    except GLib.Error as err:print(err,file=sys.stderr)
def populate(*_):
    for w in choices.get_children():w.destroy()
    needle=search.get_text().casefold()
    seen=set()
    for a in sorted(Gio.AppInfo.get_all(),key=lambda i:i.get_display_name().casefold()):
        name=a.get_display_name()
        if "chromium" in (a.get_executable() or "").lower() or not a.should_show() or needle not in name.casefold() or name in seen:continue
        seen.add(name)
        b=button(name,None,lambda app=a:start(app),container=choices)
        b.get_child().set_ellipsize(3)
        b.get_child().set_max_width_chars(32)
        b.set_alignment(0,.5)
        if a.get_icon():
            b.set_image(Gtk.Image.new_from_gicon(a.get_icon(),Gtk.IconSize.LARGE_TOOLBAR))
            b.set_always_show_image(True)
    choices.show_all()
    scroll.get_vadjustment().set_value(0)
def menu():
    if popup.get_visible():popup.hide();return
    search.set_text('')
    populate()
    popup.show_all()
    popup.move(8,66)
    popup.present()
    search.grab_focus()
search.connect('search-changed',populate)
search.connect('activate',lambda *_:choices.get_children()[0].clicked() if choices.get_children() else None)
def command(source,cond):
    line=sys.stdin.readline().strip()
    if not line:
        Gtk.main_quit()
        return False
    if line=='show':show()
    elif line=='hide':hide()
    elif line=='keys':keys()
    elif line=='menu':menu()
    elif line.startswith('window ') and line[7:].isdigit():
        screen.force_update()
        for w in screen.get_windows():
            if w.get_xid()==int(line[7:]):
                w.activate(GdkX11.x11_get_server_time(bar.get_window()))
                break
    return True
GLib.io_add_watch(sys.stdin,GLib.IO_IN|GLib.IO_HUP,command)
show()
Gtk.main()
if wm and wm.poll() is None:wm.terminate()
