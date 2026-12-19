"""Convert generic Google GNM v4 weights to an adaptive rig, without any face data."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import anchors
from export import build

HERE = Path(__file__).resolve().parent
MODES = 24
EXPECTED = {
    "gnm-v4/v4_0/gnm_head.npz": "89bfb586614cf9baf7afbbe552877d6e96ea9d1877117fb8d01ebca0b0a2fc44",
    "gnm-v4/v4_0/gnm_openxr_head.npz": "92b12b276fa9612c529ff58ff68847691ba31ec3551f498f8f7e32a5dc544229",
    "glr-v4/v4_0/tflite/glr_head_small/metadata.json": "6e3426d4e9d84eeef0fc6fd29b00ed01ce7ea57d7da85e729a00c16bf41102b2",
}


def main(root, output):
    def verified(key):
        path = root / key
        if hashlib.sha256(path.read_bytes()).hexdigest() != EXPECTED[key]:
            raise ValueError(f"Unexpected source version for {path}")
        return path

    standard, xr, meta = map(verified, EXPECTED)
    model = np.load(standard, allow_pickle=False)
    reference = np.load(xr, allow_pickle=False)
    for key in (
        "quads",
        "template_vertex_positions",
        "template_joint_positions",
        "skinning_weights",
    ):
        if not np.array_equal(model[key], reference[key]):
            raise ValueError(f"Incompatible topology for {key}")
    output.mkdir(parents=True, exist_ok=True)
    mouth = build(xr, output / "GNM.glb", model, meta, MODES)
    text = (HERE / "rig.js.txt").read_text()
    text = text.replace("/*MOUTH_DATA*/null", json.dumps(mouth, separators=(",", ":")))
    text = text.replace("/*MODE_COUNT*/24", str(MODES))
    table = anchors.table(xr, meta, MODES).replace("],[", "],\n[")
    (output / "GNMLive.js").write_text(text + "function fitData(){return " + table + ";}\n")
    print("Exported GNM.glb and GNMLive.js with", MODES, "shape channels")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("weights", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    main(args.weights, args.output)
