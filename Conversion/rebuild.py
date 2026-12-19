"""Verify the four upstream files and rebuild locally. Existing Lens assets stay intact."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--download', action='store_true', help='Download missing inputs from Google on Hugging Face')
    args = parser.parse_args()
    inputs = json.loads((HERE/'inputs.json').read_text())
    for name, expected in inputs.items():
        dest = HERE / name
        if not dest.is_file():
            if not args.download:
                sys.exit('Missing '+name+'. Use --download or supply the file from inputs.json.')
            dest.parent.mkdir(parents=True, exist_ok=True)
            url = expected['source']
            if not url.startswith('https://huggingface.co/google/'):
                sys.exit('Unexpected URL in manifest')
            print('Fetching', name, flush=True)
            with urlopen(url, timeout=90) as response:
                raw = response.read()
            if hashlib.sha256(raw).hexdigest() != expected['sha256']:
                sys.exit('Incoming file failed verification: '+name)
            dest.write_bytes(raw)
        if sha(dest) != expected['sha256']:
            sys.exit('Input checksum mismatch: '+name)
    work = HERE/'rebuilt'
    work.mkdir(exist_ok=True)
    subprocess.run([sys.executable,str(HERE/'build.py'),str(HERE/'weights'),str(work)], check=True)
    for module in ('onnx_export.py','compat.py'):
        subprocess.run([sys.executable,str(HERE/module)],cwd=work,check=True)
    different=[]
    for name in ('GNM.glb','GNMLive.js','GLR.onnx'):
        match = sha(work/name) == sha(HERE.parent/'Assets'/name)
        print(name, 'byte match' if match else 'differs')
        if not match:
            different.append(name)
    if different:
        sys.exit('Check platform, versions and numerical equivalence before replacing any assets.')
    print('Rebuild matches. The authored shader, materials and scene are separate assets.')

if __name__ == '__main__':
    main()
