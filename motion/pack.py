"""Assemble the unprivileged 0.8 panel sources for the flopaNX v1 signer."""
from pathlib import Path
import sys,json,base64
here=Path(__file__).parent.resolve()
def sources(resources):
    folder=here.parent/'frontend'
    sources={p.name:p.read_text() for p in folder.glob('*.py')}
    def embed(name):return repr(base64.b64encode((resources/name).read_bytes()).decode())
    data='PROFILE_SO='+embed('profile.so')+'\nSCENE_SO='+embed('scene.so')+'\nSPRITES='+(resources/'sprites.json').read_text()
    code=(here/'engine.py').read_text()+'\n'+(here/'scene.py').read_text().replace('# @resources',data)
    assert '# @motion' in sources['panel.py']
    sources['panel.py']=sources['panel.py'].replace('# @motion',code)
    for name,s in sources.items():compile(s,name,'exec')
    return sources
if __name__=='__main__':print(json.dumps(sources(Path(sys.argv[1]))))
