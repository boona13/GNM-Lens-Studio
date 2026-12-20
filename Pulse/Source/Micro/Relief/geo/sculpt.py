"""Add expression-driven surface relief to a generated GNM Adaptive rig.

Run only on a clean generated asset. The original data chunk is preserved,
and new morph accessors are appended without vertex or index changes.
"""

import argparse
import json
import struct
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def read_glb(path):
    raw = path.read_bytes()
    magic, version, size, length, tag = struct.unpack_from("<4s4I", raw)
    if (magic, version, size, tag) != (b"glTF", 2, len(raw), 0x4E4F534A):
        raise ValueError("Expected glTF 2.0 GLB")
    head = json.loads(raw[20 : 20 + length])
    n, tag = struct.unpack_from("<II", raw, 20 + length)
    if tag != 0x004E4942 or n + 28 + length != size or len(head["meshes"]) != 1:
        raise ValueError("Expected a single GNM mesh and one data chunk")
    return head, bytearray(raw[28 + length :])


def accessor(head, blob, ix):
    a = head["accessors"][ix]
    view = head["bufferViews"][a["bufferView"]]
    if "byteStride" in view:
        raise ValueError("Expected the original GNM conversion layout")
    offset = view.get("byteOffset", 0) + a.get("byteOffset", 0)
    channels = {"SCALAR": 1, "VEC3": 3}[a["type"]]
    return (
        np.frombuffer(
            blob,
            {5123: "<u2", 5126: "<f4"}[a["componentType"]],
            count=a["count"] * channels,
            offset=offset,
        )
        .reshape(-1, channels)
        .copy()
    )


def add_array(head, blob, array):
    a = np.ascontiguousarray(array, dtype="<f4")
    if not np.isfinite(a).all():
        raise ValueError("Invalid morph values")
    blob.extend(b"\0" * (-len(blob) % 4))
    head["bufferViews"].append(
        dict(buffer=0, byteOffset=len(blob), byteLength=a.nbytes, target=34962)
    )
    blob.extend(a.tobytes())
    head["accessors"].append(
        dict(
            bufferView=len(head["bufferViews"]) - 1,
            componentType=5126,
            count=len(a),
            type="VEC3",
            min=a.min(axis=0).tolist(),
            max=a.max(axis=0).tolist(),
        )
    )
    return len(head["accessors"]) - 1


def write_glb(path, head, blob):
    head["buffers"][0]["byteLength"] = len(blob)
    meta = json.dumps(head, separators=(",", ":")).encode()
    meta += b" " * (-len(meta) % 4)
    with path.open("wb") as f:
        f.write(struct.pack("<4s4I", b"glTF", 2, len(blob) + len(meta) + 28, len(meta), 0x4E4F534A))
        f.write(meta)
        f.write(struct.pack("<II", len(blob), 0x004E4942))
        f.write(blob)


def smoothstep(lo, hi, x):
    u = np.clip((x - lo) / (hi - lo), 0, 1)
    return u * u * (3 - 2 * u)


def gauss(x):
    return np.exp(-0.5 * x * x)


def normals(v, t):
    a, b, c = v[t].transpose(1, 0, 2)
    n = np.zeros_like(v)
    area = np.cross(b - a, c - a)
    for ix in t.T:
        np.add.at(n, ix, area)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1.0e-9)


def mesh_info(head, blob, weights):
    # Weld only duplicate UV vertices, by exact canonical position. Use actual
    # triangles for the area-weighted normal, including across grid seams.
    mesh = head["meshes"][0]
    prim = mesh["primitives"][0]
    points = accessor(head, blob, prim["attributes"]["POSITION"])
    indices = accessor(head, blob, prim["indices"]).reshape(-1, 3)
    with np.load(weights, allow_pickle=False) as d:
        v = (d["template_vertex_positions"] - d["template_joint_positions"][2:].mean(0)) * 100
        groups = dict(zip(d["vertex_group_names"], d["vertex_groups"] > 0.5))
        q = d["quads"]
        q = q[~groups["eye_interiors"][q].any(1)]
    lookup = {v[i].tobytes(): i for i in np.unique(q)}
    try:
        weld = np.array([lookup[xyz.tobytes()] for xyz in points])
    except KeyError as error:
        raise ValueError("Expected the uncalibrated GNM v4 mean head in cm") from error
    faces = weld[indices]
    if not np.array_equal(faces, np.vstack([q[:, :3], q[:, [2, 3, 0]]])):
        raise ValueError("Unexpected GNM topology")
    return v.astype(float), groups, q, weld, faces


def sculpt(v, g, q, faces):
    # All distances in cm, measured from the midpoint of the eyes. Positive
    # X is the wearer's left. Use the quad edges for isotropic filtering.
    normal = normals(v, faces)
    i, j = np.vstack([q.ravel(), np.roll(q, -1, axis=1).ravel()])
    i, j = np.r_[i, j], np.r_[j, i]
    lengths = np.linalg.norm(v[i] - v[j], axis=1)

    def scatter(x):
        return np.bincount(i, weights=x, minlength=len(v))

    count = np.maximum(scatter(np.ones(len(i))), 1)
    spacing = scatter(lengths) / count

    # The local edge length spans roughly 1.5 mm around the eyes to 4.2 mm
    # over the forehead. Prefilter the groove width at the local resolution.
    def crease(distance, width):
        w = np.sqrt(width**2 + (0.44 * spacing) ** 2)
        t = distance / w
        return -0.99 * gauss(t) + 0.39 * gauss((t - 1.92) / 1.14) + 0.39 * gauss((t + 1.92) / 1.14)

    def feather(mask):
        field = mask.astype(float)
        for _ in range(2):
            field = 0.36 * field + 0.64 * scatter(field[j]) / count
        return field

    def region(*names):
        return feather(np.logical_or.reduce([g[n] for n in names]))

    blocked = (
        ~g["skin_exterior"]
        | g["eyes"]
        | g["eye_sockets"]
        | g["upper_lip"]
        | g["lower_lip"]
        | g["mouth_sock"]
        | g["teeth"]
        | g["gums"]
        | g["tongue"]
        | g["ears"]
    )
    # Reserve every triangle touching protected points, including diagonals.
    safe = ~blocked
    safe[faces[blocked[faces].any(1)].ravel()] = False
    x, y, z = v.T
    a = abs(x)
    fade = safe * feather(safe) * smoothstep(-2.4, -0.4, z) * smoothstep(0.08, 0.50, normal[:, 2])
    # Put transverse folds on gentle, non-concentric arcs, thinning toward
    # the temples. The centre smoothly shares the two independent sides.
    forehead = region(
        "forehead_region", "left_brow_region", "right_brow_region", "middle_brow_region"
    )
    front = 0.073 * crease(
        y - (3.38 - 0.024 * x * x + 0.10 * np.cos(1.5 * x)), 0.18
    ) + 0.056 * crease(y - (4.65 - 0.020 * x * x + 0.06 * np.cos(1.3 * x)), 0.195)
    front *= forehead * gauss((a / 4.35) ** 2) * smoothstep(1.88, 2.66, y)
    # Paired vertical creases between the brows with a raised medial ridge.
    furrow = 0.073 * crease(a - (0.405 + 0.13 * (y - 1.0) + 0.035 * (y - 1.5) ** 2), 0.145)
    furrow *= gauss((y - 1.7) / 0.85) * smoothstep(0.1, 0.72, y)
    furrow *= region(
        "middle_brow_region", "left_brow_region", "right_brow_region", "forehead_region"
    )
    # Dorsal and lateral nasal compression. Stay well above the nares.
    nose = 0.055 * crease(y + 0.55 + 0.34 * a, 0.125) * gauss(a / 1.2)
    nose += 0.044 * crease(y + 1.28 + 0.48 * a, 0.128) * gauss((a - 1.12) / 0.58)
    nose *= region("nose_region", "middle_brow_region") * smoothstep(-3.05, -2.27, y)
    # Relax the labiomental groove into the chin pad.
    chin = 0.089 * crease(y + 8.91 + 0.14 * a * a, 0.211) * gauss(a / 1.13)
    chin += 0.052 * gauss((y + 9.82) / 0.46) * gauss((a - 0.7) / 0.66)
    chin *= region("lower_lip_region", "chin_region")
    fields = {"sculpt_furrow": furrow, "sculpt_nose": nose, "sculpt_chin": chin}
    for suffix, side, sign in [("l", "left", 1), ("r", "right", -1)]:
        orbit = region(
            side + "_orbital_region",
            side + "_zygomatic_region",
            side + "_brow_region",
            side + "_infraorbital_region",
        )
        cheek = region(
            side + "_cheek_region",
            side + "_infraorbital_region",
            side + "_zygomatic_region",
            "upper_lip_region",
            "lower_lip_region",
        )
        fields["sculpt_brow_" + suffix] = front * smoothstep(-0.66, 0.66, x * sign)
        # Two diverging lateral folds and a soft crescent under the eye.
        dx = a - 4.35
        lateral = 0.051 * crease(y + 0.23 - 0.22 * dx, 0.118) + 0.054 * crease(
            y + 0.55 + 0.45 * dx, 0.135
        )
        lateral *= smoothstep(0.04, 0.52, dx) * gauss((dx - 0.69) / 0.66)
        lower = 0.052 * crease(y + 1.29 - 0.23 * (a - 3.1) ** 2, 0.141) * gauss((a - 3.0) / 1.00)
        lower *= smoothstep(0.2, 0.85, -y)
        fields["sculpt_eye_" + suffix] = (lateral + lower) * orbit
        # From the alar wing, follow the cheek outside the mouth corner.
        u = -y - 4.24
        arc = 1.94 + 0.72 * u - 0.101 * u * u
        groove = crease(a - arc, 0.153 + 0.018 * np.clip(u, 0, 3))
        flank = smoothstep(-0.32, 0.52, u) * smoothstep(-4.23, -2.78, -u)
        fold = 0.117 * groove * flank + 0.043 * gauss((a - arc - 0.68) / 0.46) * gauss(
            (u - 1.36) / 1.0
        )
        # Lateral soft-tissue bunching and a small dimple below the crease.
        mound = 0.083 * gauss((a - 4.03) / 0.99) * gauss((y + 3.42 + 0.23 * (a - 4.03)) / 0.84)
        dimple = -0.079 * gauss((a - 3.66 + 0.12 * (y + 6.85)) / 0.26) * gauss((y + 6.85) / 0.43)
        fields["sculpt_smile_" + suffix] = fold * cheek * smoothstep(0.15, 1.2, sign * x)
        fields["sculpt_cheek_" + suffix] = (
            (mound + dimple) * cheek * smoothstep(0.15, 1.2, sign * x)
        )
    out = {}
    for name, field in fields.items():
        field = field * fade
        # A small edge-aware low pass suppresses staircase facets without
        # washing out the central groove. Reapply the exclusion ring.
        field = (0.83 * field + 0.17 * scatter(field[j]) / count) * safe
        field[np.abs(field) < 0.0001] = 0.0
        dp = normal * field[:, None]
        dn = normals(v + dp, faces) - normal
        assert np.max(abs(dp[~safe])) == 0 and np.max(abs(dn[blocked])) == 0
        out[name] = (dp, dn)
    return out, blocked


def main(args):
    paths = args.project
    mesh = args.glb or paths / "Assets/GNM.glb"
    template = args.rig or paths / "Conversion/rig.js.txt"
    script = args.js or paths / "Assets/GNMLive.js"
    weights = args.weights or paths / "Conversion/weights/gnm-v4/v4_0/gnm_openxr_head.npz"
    if not args.out.is_dir():
        args.out.mkdir(parents=True)
    for src, name in [(mesh, "GNM.glb"), (template, "rig.js.txt"), (script, "GNMLive.js")]:
        if src.resolve() == (args.out / name).resolve():
            raise ValueError("Choose a separate output directory")
    head, blob = read_glb(mesh)
    model = head["meshes"][0]
    prim = model["primitives"][0]
    names = model["extras"]["targetNames"]
    if any(n.startswith("sculpt_") for n in names):
        raise ValueError("Input already contains sculpt targets")
    v, g, q, weld, faces = mesh_info(head, blob, weights)
    targets, blocked = sculpt(v, g, q, faces)
    for name, (dp, dn) in targets.items():
        prim["targets"].append(
            dict(POSITION=add_array(head, blob, dp[weld]), NORMAL=add_array(head, blob, dn[weld]))
        )
        names.append(name)
        model["weights"].append(0.0)
        length = np.linalg.norm(dp, axis=1) * 10
        angle = np.degrees(2 * np.arcsin(np.linalg.norm(dn, axis=1) / 2))
        print(
            f"{name:20s} {np.count_nonzero(length):4d} verts   {length.max():.3f} mm   {angle.max():.2f} deg"
        )
    write_glb(args.out / "GNM.glb", head, blob)
    if not args.mesh_only:
        for source, dest in [(template, "rig.js.txt"), (script, "GNMLive.js")]:
            (args.out / dest).write_text(patch_js(source.read_text()))


def patch_js(source):
    helper = (HERE / "sculpt.js.txt").read_text()
    if "function updateSculpt(" in source:
        raise ValueError("Already patched")
    for key, replacement in [
        ("function drive(w){", helper + "\nfunction drive(w){"),
        ("    updates++;", "    updateSculpt(false);\n    updates++;"),
        ("    view=next;", "    view=next;\n    updateSculpt(true);"),
        ("function loseFace(){", "function loseFace(){\n    clearSculpt();"),
    ]:
        if source.count(key) != 1:
            raise ValueError("Expected a single hook for " + key)
        source = source.replace(key, replacement)
    return source


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--project", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    for option in ["weights", "glb", "rig", "js"]:
        p.add_argument("--" + option, type=Path)
    p.add_argument("--mesh-only", action="store_true")
    main(p.parse_args())
