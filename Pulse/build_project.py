"""Assemble a standalone Pulse project from a complete offline repository checkout."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SHARED = [
    "Assets/Cerulean.graphShader",
    "Assets/GNM.glb",
    "Assets/GNMLive.js",
    "Conversion/inputs.json",
    "Conversion/rig.js.txt",
    "Conversion/weights/glr-v4/v4_0/tflite/glr_head_small/metadata.json",
    "Conversion/weights/gnm-v4/v4_0/gnm_openxr_head.npz",
]
SKIP = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store", "build", "built", "local")


def assemble(out):
    if out.exists() or out.is_symlink():
        raise SystemExit(f"Choose a new output directory. Already exists: {out}")
    if out.is_relative_to(HERE):
        raise SystemExit("Choose an output directory outside the Pulse source folder.")
    if shutil.which("node") is None:
        raise SystemExit("Install Node.js 20 or newer to run the offline checks.")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".pulse-") as td:
        project = Path(td) / "GNM Pulse"
        for name in ("Assets", "Source", "Workspaces", "Packages"):
            shutil.copytree(HERE / name, project / name, ignore=SKIP)
        for name in ("LICENSE", "NOTICE", "README.md", "TESTS.md"):
            shutil.copyfile(HERE / name, project / name)
        shutil.copyfile(HERE / "GNM Pulse.esproj.in", project / "GNM Pulse.esproj")
        shutil.copyfile(ROOT / "Assets/GLR.onnx", project / "Assets/GLR.onnx")
        for rel in SHARED:
            dst = project / "Source/Micro/Relief/Adaptive" / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, dst)

        # Run all generators in a disposable tree. The clean release keeps
        # sources and reference assets, without test data or intermediates.
        check = Path(td) / "check"
        shutil.copytree(project, check)
        subprocess.run([sys.executable, "Source/rebuild.py", "--install-missing-mesh"],
                       cwd=check, check=True)
        shutil.copyfile(check / "Assets/GNM.glb", project / "Assets/GNM.glb")
        subprocess.run(["node", "Source/verify.cjs"], cwd=project, check=True)
        if out.exists() or out.is_symlink():
            raise SystemExit(f"Output appeared during build: {out}")
        project.rename(out)
    print(f"Open {out / 'GNM Pulse.esproj'} in Lens Studio.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, default=ROOT / "dist/GNM Pulse")
    assemble(cli.parse_args().out.expanduser().absolute())
