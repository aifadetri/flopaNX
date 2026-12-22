"""Assemble the unprivileged panel sources for the flopaNX v1 signer."""
from pathlib import Path
import sys,json,base64,textwrap
here=Path(__file__).parent.resolve()
def sources(resources):
    folder=here.parent/'frontend'
    sources={p.name:p.read_text() for p in folder.glob('*.py')}
    # https://github.com/aifadetri/flopaDrop/releases/tag/v0.1.0
    import hashlib
    drop=(resources/'flopaDrop.fap.py').read_bytes()
    if hashlib.sha256(drop).hexdigest()!='ddb235b787fc0b21a6fb64a1129a10008839e8d8e2134328d3ec1bd5fc7fbc83':
        raise ValueError('Expected flopaDrop 0.1.0')
    marker="b''  # @flopadrop"
    assert sources['pyapps.py'].count(marker)==1
    sources['pyapps.py']=sources['pyapps.py'].replace(marker,repr(drop))
    for filename,tag,sha in (
        ('FlopaStore.fap.py','flopastore','2c7780e51474f13938637566cc263bc5b57809ef3f3c0b57b826784a9e7c0112'),
        ('usb-analyzer.fap.py','usbanalyzer','bb8c20188c3156a32c1970629f277dda28a646440cdd347c5bfd48d58165c1c0'),
    ):
        data=(resources/filename).read_bytes()
        if hashlib.sha256(data).hexdigest()!=sha:
            raise ValueError('Unexpected app bundle: '+filename)
        marker="b''  # @"+tag
        assert sources['pyapps.py'].count(marker)==1
        sources['pyapps.py']=sources['pyapps.py'].replace(marker,repr(data))
    def embed(name):return repr(base64.b64encode((resources/name).read_bytes()).decode())
    data='PROFILE_SO='+embed('profile.so')+'\nSCENE_SO='+embed('scene.so')+'\nSPRITES='+(resources/'sprites.json').read_text()
    code=(here/'controls.py').read_text()+'\n'+(here/'engine.py').read_text()+'\n'+(here/'scene.py').read_text().replace('# @resources',data)
    assert '# @motion' in sources['panel.py']
    sources['panel.py']=sources['panel.py'].replace('# @motion',code)
    # Keep the original updater's filename allowlist. Materialize the
    # signed UI resources in its private per-launch directory.
    assets=here.parent/'pixels'
    bundle={f.name:base64.b64encode(f.read_bytes()).decode() for f in sorted(assets.iterdir())
            if f.suffix in ('.webp','.ttf') or f.name in ('skin.py','home.py','systeminfo.py','homeview.py','filemanager.py')}
    bundle['feed.py']=base64.b64encode((here.parent/'updater/feed.py').read_bytes()).decode()
    bundle['usbview.py']=base64.b64encode((here/'usbview.py').read_bytes()).decode()
    # Reuse the MIT QR encoder from the digest-checked flopaDrop runtime.
    bundle['display_qr.py']=base64.b64encode(drop.split(b'"""Transfers scoped to three destinations')[0]).decode()
    for name in ('display.py','external.py','display.html'):
        bundle[name]=base64.b64encode((assets/name).read_bytes()).decode()
    deb=(resources/'xvfb.deb').read_bytes()
    if hashlib.sha256(deb).hexdigest()!='15827310fc6f356ba8259b102301f5417264f742a9abf3bd7f3487dc1c5ad42c':
        raise ValueError('Expected Ubuntu noble-updates ARM64 xvfb 21.1.12-1ubuntu1.9')
    bundle['xvfb.deb']=base64.b64encode(deb).decode()
    bundle['controls.py']=base64.b64encode((here/'controls.py').read_bytes()).decode()
    assert sources['panel.py'].count('# @bridge')==1
    sources['panel.py']=sources['panel.py'].replace('# @bridge',(here/'bridge.py').read_text())
    boot="for filename,blob in "+repr(bundle)+".items():\n    (runtime/filename).write_bytes(base64.b64decode(blob))"
    assert '# @pixels' in sources['panel.py']
    sources['panel.py']=sources['panel.py'].replace('# @pixels',boot)
    # Installed 0.7 supervisors accept only the existing frontend filenames.
    # Include the new reader inside the signed panel, retaining the system
    # nx module for catalog verification and version switching.
    marker="    # @picker\n    import nxui\n    return nxui.show(g)"
    assert sources['panel.py'].count(marker)==1
    picker=(here.parent/'updater/nxui.py').read_text()
    sources['panel.py']=sources['panel.py'].replace(marker,textwrap.indent(picker,'    ')+'    return show(g)')
    for name,s in sources.items():compile(s,name,'exec')
    return sources
if __name__=='__main__':print(json.dumps(sources(Path(sys.argv[1]))))
