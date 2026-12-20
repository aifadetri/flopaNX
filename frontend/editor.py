"""Small editor for FlipCTL scripts. Loaded only when the user asks for it."""
from pathlib import Path
import subprocess,threading,gi
from gi.repository import Gtk,Gdk,GLib
import pyapps

class Editor:
    def __init__(self,leave):
        self.leave=leave
        self.window=w=Gtk.Window(title='Python · flopaNX')
        w.set_name('studio')
        w.set_default_size(1050,555)
        w.move(116,93)
        w.connect('delete-event',lambda *_:w.hide() or True)
        w.connect('key-press-event',self.shortcut)
        css=Gtk.CssProvider()
        css.load_from_data(b"""
        #studio { background:#19171e; color:#ffeeda; }
        #studio entry { background:#302c35; border:0; color:#ffdfbc; }
        #studio textview { font:16px monospace; }
        #studio #status { font:15px Sans; color:#ffc58c; }
        """)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,710)
        container=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=9)
        container.set_border_width(12)
        w.add(container)
        head=Gtk.Box(spacing=8)
        container.pack_start(head,False,False,0)
        def btn(name,fn,style=''):
            b=Gtk.Button(label=name)
            b.set_name(style)
            b.connect('clicked',lambda *_:fn())
            head.pack_start(b,False,False,0)
            return b
        btn('New',self.new)
        btn('Open',self.choose)
        btn('Folder',lambda:subprocess.Popen(['nemo','--no-desktop',str(pyapps.folder())],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL))
        self.name=Gtk.Entry()
        head.pack_start(self.name,True,True,0)
        btn('Save',self.save)
        self.run_button=btn('▶  Run on Flipper',self.launch,'home')
        scroll=Gtk.ScrolledWindow()
        container.pack_start(scroll,True,True,0)
        try:
            gi.require_version('GtkSource','4')
            from gi.repository import GtkSource
            view=GtkSource.View()
            view.set_show_line_numbers(True)
            view.set_auto_indent(True)
            view.set_tab_width(4)
            view.set_insert_spaces_instead_of_tabs(True)
            view.get_buffer().set_language(GtkSource.LanguageManager.get_default().get_language('python3') or GtkSource.LanguageManager.get_default().get_language('python'))
            scheme=GtkSource.StyleSchemeManager.get_default().get_scheme('oblivion')
            if scheme:view.get_buffer().set_style_scheme(scheme)
        except (ValueError,ImportError):
            view=Gtk.TextView()
        self.view=view
        view.set_monospace(True)
        view.set_left_margin(10)
        view.set_top_margin(9)
        self.buffer=view.get_buffer()
        scroll.add(view)
        self.status=Gtk.Label(xalign=0)
        self.status.set_name('status')
        self.status.set_ellipsize(3)
        container.pack_start(self.status,False,False,0)
        self.new()
    def present(self):
        self.window.show_all()
        self.window.present()
        self.view.grab_focus()
    def shortcut(self,w,e):
        if e.keyval==Gdk.KEY_F5:self.launch();return True
        if e.keyval==Gdk.KEY_s and e.state&Gdk.ModifierType.CONTROL_MASK:self.save();return True
        return False
    def discard(self):
        if not self.buffer.get_modified():return True
        dialog=Gtk.MessageDialog(transient_for=self.window,modal=True,text='Discard unsaved edits?')
        dialog.add_button('Cancel',Gtk.ResponseType.CANCEL)
        dialog.add_button('Discard',Gtk.ResponseType.OK)
        ok=dialog.run()==Gtk.ResponseType.OK
        dialog.destroy()
        return ok
    def load(self,name,code):
        self.source=name
        self.original=code
        self.name.set_text(name)
        self.buffer.set_text((code if code is not None else pyapps.sample.read_bytes()).decode('utf-8'))
        self.buffer.place_cursor(self.buffer.get_start_iter())
        self.buffer.set_modified(False)
        self.status.set_text('Apps / Local     ·     Ctrl+S  Save     ·     F5  Run     ·     Close the app on Flipper before running it again.')
    def new(self):
        if not self.discard():return
        folder=pyapps.folder()
        name='counter.fap.py'
        n=1
        while (folder/name).exists():
            n+=1
            name=f'counter-{n}.fap.py'
        self.load(name,None)
    def choose(self):
        if not self.discard():return
        d=Gtk.FileChooserDialog(title='Open script',transient_for=self.window,action=Gtk.FileChooserAction.OPEN)
        d.add_buttons('Cancel',Gtk.ResponseType.CANCEL,'Open',Gtk.ResponseType.OK)
        d.set_current_folder(str(pyapps.folder()))
        f=Gtk.FileFilter()
        f.set_name('FlipCTL Python apps')
        f.add_pattern('*.fap.py')
        d.add_filter(f)
        try:
            if d.run()!=Gtk.ResponseType.OK:return
            path=Path(d.get_filename())
            pyapps.validate(path)
            body=path.read_bytes()
            body.decode('utf-8')
            self.load(path.name,body if path.parent==pyapps.folder() else None)
            if path.parent!=pyapps.folder():
                self.status.set_text('Imported. Saving will create a new copy in Apps / Local.')
        except Exception as e:self.status.set_text(str(e))
        finally:d.destroy()
    def save(self):
        try:
            name=self.name.get_text().strip()
            if Path(name).name!=name:raise ValueError('Enter a filename only.')
            if not name.endswith('.fap.py'):name+='.fap.py'
            p=pyapps.folder()/name
            code=self.buffer.get_text(*self.buffer.get_bounds(),True).encode()
            pyapps.save(p,code,self.original if name==self.source else None)
            self.original=code
            self.source=name
            self.name.set_text(name)
            self.buffer.set_modified(False)
            self.status.set_text('Saved to Apps / Local / '+name)
            return p
        except Exception as e:self.status.set_text(str(e))
    def launch(self):
        if not self.run_button.get_sensitive():return
        path=self.save()
        if path is None:return
        self.run_button.set_sensitive(False)
        self.status.set_text('Starting '+path.name)
        def work():
            try:GLib.idle_add(self.done,True,pyapps.run(path))
            except Exception as e:GLib.idle_add(self.done,False,str(e))
        threading.Thread(target=work,daemon=True).start()
    def done(self,ok,msg):
        self.run_button.set_sensitive(True)
        self.status.set_text(msg)
        if ok:self.leave()
        return False
