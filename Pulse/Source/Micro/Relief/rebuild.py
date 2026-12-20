"""Optional offline rebuild from the included Adaptive input. Does not touch Assets."""
from pathlib import Path
import sys, subprocess, hashlib, json
D=Path(__file__).resolve().parent
S=D/'Adaptive'
inputs=json.loads((S/'Conversion/inputs.json').read_text())
for f in (S/'Conversion/weights').rglob('*'):
    if f.is_file() and f.suffix in ('.npz','.json'):
        assert hashlib.sha256(f.read_bytes()).hexdigest()==inputs[f.relative_to(S/'Conversion').as_posix()]['sha256']
def call(*args):
    subprocess.run(args, cwd=D, check=True)
py=sys.executable
call(py,'geo/sculpt.py','--project',S,'--out','geo/built')
call(py,'geo/verify_sculpt.py','--project',S,'--glb','geo/built/GNM.glb')
call(py,'patches.py',S)
call(py,'compose.py',S)
call(py,'check.py')
call('node','geo/verify_sculpt.cjs','build/GNMLive.js')
call('node','verify.cjs','build/GNMLive.js')
