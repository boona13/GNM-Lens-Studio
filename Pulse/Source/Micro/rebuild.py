"""Offline, optional. Rebuild without modifying the live project or downloading files."""
from pathlib import Path
import subprocess,sys,hashlib
D=Path(__file__).resolve().parent
R=D/'Relief'
A=R/'Adaptive'
weights=A/'Conversion/weights/gnm-v4/v4_0/gnm_openxr_head.npz'
def digest(p):
    s=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):s.update(chunk)
    return s.hexdigest()
def call(*args):
    subprocess.run(args,cwd=D,check=True)
py=sys.executable
call(py,R/'rebuild.py')
base=R/'build'
mesh=D/'geo/built/GNM.glb'
call(py,'geo/dense.py','--project',R,'--source',base/'GNM.glb','--weights',weights,'--out',mesh)
call(py,'geo/verify_dense.py','--project',R,'--source',base/'GNM.glb','--weights',weights,'--dense',mesh)
call(py,'build.py',base)
call(py,'guard.py')
call('node','verify.cjs','build/GNMLive.js')
