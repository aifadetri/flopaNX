"""Build the native ARM64 scene adapter from Flipper One MCU firmware 0.2.0."""
from pathlib import Path
import sys,os,subprocess,tempfile,json,base64,shutil
mcu=Path(sys.argv[1]).resolve()
gui=mcu/'applications/services/gui'
out=Path(sys.argv[2]).resolve()
out.mkdir(parents=True,exist_ok=True)
here=Path(__file__).parent.resolve()
with tempfile.TemporaryDirectory() as name:
 d=Path(name)
 images={}
 spec=[]
 for kind in ['desktop','home_screen']:
  for p in sorted((mcu/'assets'/kind).glob('*.png')):
   if kind=='desktop' and not p.stem.startswith(('sleepd_','swim','bubble_')):continue
   data=p.read_bytes()
   spec.append('static const Image %s = {%d,%d};'%(p.stem,len(images),int.from_bytes(data[16:20],'big')))
   images[p.stem]=base64.b64encode(data).decode()
 (out/'sprites.json').write_text(json.dumps(images))
 scene=(gui/'../desktop/scenes/desktop_scene.c').read_text()
 (d/'scene.inc').write_text('\n'.join(spec)+'\n'+scene[scene.index('#define HOME_SCENE_WIDTH'):scene.index('#define DESKTOP_VERSION_X')])
 para=(gui/'modules/parallax.c').read_text()
 (d/'parallax.inc').write_text(para[:para.index('void parallax_element(')])
 (d/'gui').mkdir()
 for name in ['gui/clay_helper.h','furi.h','math.h','stdlib.h','string.h']:(d/name).touch()
 for src in ('scene','profile'):
  obj=d/(src+'.o')
  subprocess.run([os.environ.get('CLANG','clang'),'--target=aarch64-linux-gnu','-ffreestanding','-fPIC','-Os','-nostdlib','-I'+str(d),'-I'+str(gui/'modules'),'-c',str(here/(src+'.c')),'-o',obj],check=True)
  subprocess.run(['ld.lld','-shared','-z','relro','-z','now','-Bsymbolic','--strip-all',obj,'-o',out/(src+'.so')],check=True)
