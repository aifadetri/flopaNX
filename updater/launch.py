"""Supervisor for the LightDM user session. Only acknowledge a rendered release."""
import os, subprocess, signal, tempfile, time, traceback
from pathlib import Path
import nx

def pointer(name, default):
    try:return nx.version((nx.CACHE/name).read_text().strip())
    except Exception:return default

def run(v,trial):
    sources=nx.local(v)
    with tempfile.TemporaryDirectory(prefix='flopanx-') as name:
        work=Path(name)
        for file,source in sources.items():(work/file).write_text(source)
        for file in ('desktop.png','device.png'):
            (work/file).symlink_to('/usr/local/share/flopa/'+file)
        ready=work/'healthy'
        print('flopaNX start',v,'trial' if trial else 'active')
        proc=subprocess.Popen(['/usr/bin/python3','-u',str(work/'panel.py')],
            env=dict(os.environ,NX_VERSION=v,NX_READY=str(ready),PYTHONPATH=str(nx.ROOT)),
            start_new_session=True)
        try:
            end=time.monotonic()+25
            while proc.poll() is None and not ready.exists() and time.monotonic()<end:
                time.sleep(.1)
            if not ready.exists() or proc.poll() is not None:raise RuntimeError('No panel frame')
            if trial:
                time.sleep(.75)
                if proc.poll() is not None:raise RuntimeError('Panel exited during startup')
            if pointer('active',None)!=v:nx.atomic(nx.CACHE/'active',v.encode())
            print('flopaNX ready',v)
            return proc.wait()
        finally:
            try:os.killpg(proc.pid,signal.SIGTERM)
            except ProcessLookupError:pass
            try:proc.wait(timeout=2)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()

while True:
    active=pointer('active',nx.DEFAULT)
    pending=pointer('pending',None)
    (nx.CACHE/'pending').unlink(missing_ok=True)
    for v in dict.fromkeys([pending,active,nx.DEFAULT]):
        if not v:continue
        try:
            result=run(v,v==pending)
            if result!=71:time.sleep(1)
            break
        except Exception:
            traceback.print_exc()
            try:nx.atomic(nx.CACHE/'notice',('Could not start '+v+'  /  previous version restored').encode())
            except OSError:pass
    else:
        os.execv('/usr/bin/python3',['python3','-u','/usr/local/share/flopa/panel.py'])
