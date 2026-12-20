"""Rebuild in Source/build, then check against the distributed project.

The repository assembler can also install the verified mesh in a fresh
temporary project. A normal check never modifies Assets.
"""
from pathlib import Path
import sys,subprocess,hashlib,shutil
D=Path(__file__).resolve().parent
py=sys.executable
def run(*cmd):subprocess.run(cmd,cwd=D,check=True)
def digest(f):
    h=hashlib.sha256()
    with f.open('rb') as s:
        for chunk in iter(lambda:s.read(2**20),b''):h.update(chunk)
    return h.digest()
run(py,D/'Micro/rebuild.py')
m=D/'Micro/build'
for t in (D/'templates').iterdir():
    if t.is_file():shutil.copyfile(t,m/t.name)
run(py,'build.py',m)
run(py,'chart.py',m/'GNM.glb')
run(py,'proxy.py')
run('node','verify.cjs','build/GNMLive.js')
run(py,'stereo_test.py')
expected = {
    'Cerulean.graphShader', 'Cerulean.mat', 'GNM.glb', 'GNMLive.js',
    'Registration.glb', 'Registration.glb.meta', 'Scene.scene', 'rig.js.txt',
    *(name + suffix for name in ('Sample', 'Resolve') for suffix in
      ('.graphShader', '.graphShader.meta', '.mat', '.mat.meta')),
}
generated = {f.name for f in (D/'build').iterdir() if f.is_file() and not f.name.startswith('.')}
if expected != generated:
    raise ValueError('Unexpected or missing outputs: ' + str(sorted(expected ^ generated)))
for name in sorted(expected):
    f = D/'build'/name
    ref=D/f.name if f.name=='rig.js.txt' else D.parent/'Assets'/f.name
    if f.name == 'GNM.glb' and sys.argv[1:] == ['--install-missing-mesh'] and not ref.exists():
        if digest(f).hex() != 'a570d8a545b2d789e3dde7f20397712ef44d9cadda4537ec01d50a9c4294c81a':
            raise ValueError('Dense mesh does not match the Pulse release')
        shutil.copyfile(f, ref)
    if digest(f)!=digest(ref):raise ValueError('Output differs from the supplied file '+f.name)
    print('Identical',f.name)
