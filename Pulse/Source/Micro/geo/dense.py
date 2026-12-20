"""Densify the GNM Relief mesh and add expression-driven cutaneous folds.

Only NumPy and Python's standard library are required. The source GLB and
weights stay unchanged. Original vertices retain their indices, and midpoints
are appended in deterministic passes. A single topology is used by every pose.
"""

import argparse
import copy
import json
import struct
import tempfile
import shutil
from pathlib import Path

import numpy as np

KEY = 1 << 20  # packed edge handles, including the unwelded UV copies


def read_header(f):
    magic, ver, size, n, tag = struct.unpack("<4s4I", f.read(20))
    if (magic, ver, tag) != (b"glTF", 2, 0x4E4F534A):
        raise ValueError("Expected GLB v2")
    h = json.loads(f.read(n))
    length, tag = struct.unpack("<2I", f.read(8))
    if size != length + n + 28 or tag != 0x004E4942:
        raise ValueError("Unexpected GLB chunks")
    return h, f.tell()


def attr(f, h, start, i):
    a = h["accessors"][i]
    b = h["bufferViews"][a["bufferView"]]
    if b.get("byteStride") or "sparse" in a:
        raise ValueError("Expected packed arrays")
    dtype = {5123: "<u2", 5126: "<f4"}[a["componentType"]]
    width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
    f.seek(start + b.get("byteOffset", 0) + a.get("byteOffset", 0))
    return np.fromfile(f, dtype, count=a["count"] * width).reshape(-1, width)


def put(f, h, i, v):
    a = h["accessors"][i]
    b = h["bufferViews"][a["bufferView"]]
    v = np.ascontiguousarray(v, dtype={5123: "<u2", 5126: "<f4"}[a["componentType"]])
    if not np.isfinite(v).all():
        raise ValueError("Non-finite buffer")
    f.write(b"\0" * (-f.tell() % 4))
    a.update(count=len(v), min=v.min(0).tolist(), max=v.max(0).tolist())
    b.update(byteOffset=f.tell(), byteLength=v.nbytes)
    v.tofile(f)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1.0e-10)


def area(v, faces):
    a, b, c = v[faces].transpose(1, 0, 2)
    return np.cross(b - a, c - a)


def normals(v, t):
    n = np.zeros_like(v)
    a = area(v, t)
    for idx in t.T:
        np.add.at(n, idx, a)
    return unit(n)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def g(x):
    return np.exp(-0.5 * x * x)


def pair(a, b):
    return np.minimum(a, b) * KEY + np.maximum(a, b)


def topology(v, t, weights):
    with np.load(weights, allow_pickle=False) as d:
        canonical = (
            d["template_vertex_positions"] - d["template_joint_positions"][2:].mean(0)
        ) * 100
        groups = dict(zip(d["vertex_group_names"], d["vertex_groups"] > 0.5))
        q = d["quads"]
        q = q[~groups["eye_interiors"][q].any(1)]
    ref = {canonical[k].tobytes(): k for k in np.unique(q)}
    weld = np.array([ref[k.tobytes()] for k in v], dtype=np.int64)
    if not np.array_equal(weld[t], np.vstack([q[:, :3], q[:, [2, 3, 0]]])):
        raise ValueError(
            "Use the original GNM Relief render topology and GNM v4 OpenXR weights"
        )
    forbidden = ~groups["skin_exterior"]
    for key in (
        "eyes",
        "eye_sockets",
        "ears",
        "mouth_sock",
        "teeth",
        "tongue",
        "upper_lip",
        "lower_lip",
        "gums",
    ):
        forbidden |= groups[key]
    # Keep an unmodified triangle ring between the detail and sensitive rims.
    safe = ~forbidden[weld]
    touched = t[~safe[t].all(1)]
    safe[np.isin(weld, weld[touched].ravel())] = False
    return weld, safe


def density(p):
    # Prefer expressive skin; do not pay to subdivide the back of the skull.
    x, y, z = p.T
    a = abs(x)
    brow = smooth(1.25, 2.5, y) * smooth(6.15, 4.85, y) * smooth(6.0, 4.2, a)
    eyelid = g((a - 4.20) / 1.34) * g((y + 0.86) / 0.93)
    cheek = g((a - 3.96) / 1.52) * g((y + 4.4) / 2.33)
    smile = g((a - 2.8) / 0.82) * g((y + 5.95) / 1.57)
    chin = g(x / 1.94) * g((y + 9.25) / 1.0)
    nose = g(x / 1.35) * g((y + 0.19) / 1.95)
    peak = np.maximum.reduce(
        [brow, 1.52 * eyelid, 0.68 * cheek, 1.25 * smile, chin, 1.3 * nose]
    )
    return peak * smooth(-2.8, -0.65, z)


def tri_split(t, mid, p):
    # Each edge is marked globally. Red (3) splits are regular; transition
    # triangles with one or two marked edges get conforming green splits.
    count = (mid >= 0).sum(1)
    result = [t[count == 0]]
    for kind in (1, 2, 3):
        a = t[count == kind]
        m = mid[count == kind]
        if not len(a):
            continue
        if kind < 3:
            # Rotate each face so the first edge is marked and the last isn't.
            rot = (m >= 0).argmax(1) if kind == 1 else (m < 0).argmax(1) + 1
            r = np.arange(len(a))[:, None]
            c = (rot[:, None] + np.arange(3)) % 3
            a = a[r, c]
            m = m[r, c]
        i, j, k = a.T
        u, v, w = m.T
        if kind == 1:
            result.extend([np.c_[i, u, k], np.c_[u, j, k]])
        elif kind == 2:
            shorter = ((p[u] - p[k]) ** 2).sum(1) <= ((p[i] - p[v]) ** 2).sum(1)
            result.extend(
                [
                    np.c_[u, j, v],
                    np.where(shorter[:, None], np.c_[i, u, k], np.c_[i, u, v]),
                    np.where(shorter[:, None], np.c_[u, v, k], np.c_[i, v, k]),
                ]
            )
        else:
            result.extend(
                [np.c_[i, u, w], np.c_[u, j, v], np.c_[w, v, k], np.c_[u, v, w]]
            )
    return np.vstack(result)


def refine(p, t, weld, safe, budget):
    levels = []
    for floor in (0.092, 0.074, 0.0, 0.0):
        room = budget - len(p)
        if room < 1:
            break
        packed, inv = np.unique(
            pair(t, np.roll(t, -1, axis=1)).ravel(), return_inverse=True
        )
        i, j = packed // KEY, packed % KEY
        # Split an entire canonical edge, including every UV copy, or none.
        keys, groups, cost = np.unique(
            pair(weld[i], weld[j]), return_inverse=True, return_counts=True
        )
        score = np.zeros(len(keys))
        metric = density((p[i] + p[j]) * 0.5) * np.linalg.norm(p[i] - p[j], axis=1)
        np.maximum.at(score, groups, metric * safe[i] * safe[j])
        candidate = np.flatnonzero(score > max(0.02, floor))
        order = candidate[np.argsort(-score[candidate], kind="stable")]
        selected = order[np.cumsum(cost[order]) <= room]
        if not len(selected):
            continue
        labels = np.full(len(keys), -1, dtype=np.int64)
        labels[selected] = weld.max() + 1 + np.arange(len(selected))
        take = labels[groups] >= 0
        left, right = i[take], j[take]
        levels.append((left, right))
        mids = np.full(len(i), -1, dtype=np.int64)
        mids[take] = len(p) + np.arange(len(left))
        weld = np.r_[weld, labels[groups[take]]]
        safe = np.r_[safe, safe[left] & safe[right]]
        p = np.vstack([p, (p[left] + p[right]) * 0.5])
        t = tri_split(t, mids[inv].reshape(-1, 3), p)
        print(f"Pass {len(levels)}: {len(p)} vertices, {len(t)} triangles", flush=True)
    return t, weld, safe, levels


def interpolate(a, levels):
    result = np.empty(
        (len(a) + sum(len(i) for i, j in levels), a.shape[1]), dtype=a.dtype
    )
    n = len(a)
    result[:n] = a
    for i, j in levels:
        result[n : n + len(i)] = (result[i] + result[j]) * 0.5
        n += len(i)
    return result


def field(name, p, spacing):
    # Smooth furrows with flanking ridges. Optical width is limited by local
    # edge spacing. Distances and signed displacement are in centimetres.
    x, y, z = p.T
    a = abs(x)

    def line(d, width=0.055):
        w = np.sqrt(width**2 + (0.48 * spacing) ** 2)
        u = d / w
        return -g(u) + 0.39 * (g((u - 2.04) / 1.05) + g((u + 2.04) / 1.05))

    if name == "sculpt_furrow":
        arc = 0.385 + 0.132 * (y - 1.0) + 0.037 * (y - 1.5) ** 2
        h = line(a - arc + 0.025 * np.sin(4 * y)) + 0.42 * line(a - arc - 0.46, 0.049)
        return 0.03 * h * g((y - 1.62) / 0.76) * smooth(0.04, 0.64, y)
    if name == "sculpt_nose":
        h = line(y + 0.54 + 0.33 * a + 0.04 * np.cos(5 * a), 0.046) * g(x / 1.06)
        h += 0.75 * line(y + 1.22 + 0.49 * a, 0.050) * g((a - 1.12) / 0.46)
        return 0.021 * h * smooth(-3.1, -2.22, y)
    if name == "sculpt_chin":
        h = line(y + 8.91 + 0.14 * a * a + 0.035 * np.cos(4 * x), 0.068)
        h += 0.46 * line(y + 9.51 + 0.11 * a * a, 0.061)
        return 0.024 * h * g(x / 1.18) * smooth(0.4, 1.9, z)
    region, side = name[7:].split("_")
    s = x if side == "l" else -x
    if region == "brow":
        u = y + 0.023 * x * x - 0.086 * np.cos(1.5 * x) - 0.035 * np.sin(3.1 * x + 0.8)
        h = (
            line(u - 3.33)
            + 0.68 * line(u - 4.04 + 0.075 * np.sin(1.6 * x))
            + 0.84 * line(u - 4.69 + 0.052 * np.cos(2 * x))
        )
        h += 0.33 * line(u - 5.30, 0.05) * g(x / 2.9)
        return (
            0.026
            * h
            * smooth(-0.61, 0.61, s)
            * g((a / 4.28) ** 2)
            * smooth(1.88, 2.57, y)
        )
    if region == "eye":
        dx = s - 4.32
        h = 0.75 * line(y + 0.22 - 0.27 * dx + 0.044 * dx**2, 0.041)
        h += line(y + 0.44 + 0.225 * dx + 0.06 * dx**2, 0.044) + 0.73 * line(
            y + 0.62 + 0.66 * dx, 0.044
        )
        h *= smooth(0.05, 0.54, dx) * g((dx - 0.71) / 0.55)
        t = y + 1.25 - 0.20 * (s - 3.12) ** 2
        h += (
            (0.69 * line(t, 0.042) + 0.44 * line(t + 0.39, 0.044))
            * g((s - 3.15) / 0.92)
            * smooth(0.4, 0.84, -y)
        )
        return 0.024 * h * smooth(1.3, 2.1, s)
    if region == "smile":
        u = -y - 4.24
        d = s - (1.94 + 0.72 * u - 0.101 * u * u) + 0.04 * np.sin(2.16 * u)
        h = line(d, 0.06) + 0.47 * line(d - 0.37 - 0.06 * u, 0.05) * g((u - 2.2) / 1.25)
        return (
            0.032
            * h
            * smooth(-0.27, 0.49, u)
            * smooth(4.08, 2.93, u)
            * smooth(1.0, 1.81, s)
        )
    if region == "cheek":
        u = -y - 3.08
        h = line(u - 0.42 * (s - 4.27) + 0.16 * (s - 4.27) ** 2, 0.066) * g(
            (s - 4.42) / 0.89
        )
        h += (
            1.3
            * line(s - 3.69 + 0.16 * (y + 6.89) - 0.033 * (y + 6.89) ** 2, 0.069)
            * g((y + 6.9) / 0.58)
        )
        return 0.018 * h * smooth(2.33, 3.34, s) * smooth(1.5, 2.5, -y)
    raise ValueError(name)


def details(mesh, head, src, stream, buffer, start, weights, budget):
    prim = mesh["primitives"][0]
    ids = prim["attributes"]

    def get(i):
        return attr(stream, src, start, i)

    p0 = get(ids["POSITION"])
    t0 = get(prim["indices"]).reshape(-1, 3).astype("int64")
    weld, safe = topology(p0, t0, weights)
    t, weld, safe, levels = refine(p0, t0, weld, safe, budget)
    if len(weld) > 65000 or t.max() >= len(weld):
        raise ValueError("16-bit vertex budget exceeded")
    # Compact the canonical handles. All incident triangles contribute across
    # UV seams, which would otherwise cause discontinuous shape normals.
    _, one, weld = np.unique(weld, return_index=True, return_inverse=True)
    faces = weld[t]
    put(buffer, head, prim["indices"], t.reshape(-1, 1))
    for name, i in ids.items():
        v = interpolate(get(i), levels)
        if name == "NORMAL":
            v = unit(v)
            ns = v
        if name == "TANGENT":
            v[:, :3] = unit(v[:, :3])
        if name == "POSITION":
            base = v
        put(buffer, head, i, v)
    p = base[one].astype(float)
    n = ns[one].astype(float)
    ii, jj = faces.ravel(), np.roll(faces, -1, axis=1).ravel()
    degree = np.maximum(1, np.bincount(ii, minlength=len(p)))

    def mean(a):
        return np.bincount(ii, weights=a[jj], minlength=len(p)) / degree

    lengths = np.linalg.norm(p[ii] - p[jj], axis=1)
    spacing = np.bincount(ii, weights=lengths, minlength=len(p)) / degree
    allow = safe[one]
    fade = (
        allow * mean(allow) * smooth(-2.0, -0.39, p[:, 2]) * smooth(0.13, 0.56, n[:, 2])
    )
    fade *= smooth(0.205, 0.115, spacing)
    extra = np.zeros_like(p)
    for name, target in zip(mesh["extras"]["targetNames"], prim["targets"]):
        dp = interpolate(get(target["POSITION"]), levels)
        dn = interpolate(get(target["NORMAL"]), levels)
        if name.startswith("sculpt_"):
            h = field(name, p, spacing) * fade
            h = (0.925 * h + 0.075 * mean(h)) * fade
            h[np.abs(h) < 1e-5] = 0
            change = h[:, None] * n
            # Preserve the interpolated smooth normal of the coarse morph.
            # Only the change of the geometric normal from the fine fold is
            # added, avoiding low-poly shading on flat, subdivided triangles.
            coarse = p + dp[one]
            variation = normals(coarse + change, faces) - normals(coarse, faces)
            active = np.max(np.abs(variation), axis=1) > 1.0e-8
            nd = dn[one].astype(float)
            nd[active] = unit((n + nd + variation)[active]) - n[active]
            dp += change[weld].astype("f")
            dn = nd[weld].astype("f")
            extra += change
            print(
                f"{name:18} {np.count_nonzero(h):5} moved, {np.max(np.abs(h)) * 10:.3f} mm peak",
                flush=True,
            )
        put(buffer, head, target["POSITION"], dp)
        put(buffer, head, target["NORMAL"], dn)
    a = area(p, faces)
    b = area(p + extra * 1.4, faces)
    ratio = np.sum(a * b, axis=1) / np.maximum(1.0e-20, (a * a).sum(1))
    if ratio.min() <= 0:
        raise ValueError("Inverted triangle")
    print(
        f"{len(p)} welded vertices. Minimum signed area ratio at 1.4x fine folds: {ratio.min():.3f}"
    )


def main(project, out, budget=60000, source=None, weights=None):
    source = source or project / "Assets/GNM.glb"
    weights = (
        weights
        or project
        / "Source/Adaptive/Conversion/weights/gnm-v4/v4_0/gnm_openxr_head.npz"
    )
    if not 20000 <= budget <= 65000 or source.resolve() == out.resolve():
        raise ValueError("Use a distinct output file and a budget from 20000 to 65000")
    out.parent.mkdir(exist_ok=True, parents=True)
    # Source attributes and targets are interpolated one at a time. Stream
    # the binary chunk to disk until final JSON offsets and bounds are known.
    with source.open("rb") as stream, tempfile.TemporaryFile(dir=out.parent) as buffer:
        src, start = read_header(stream)
        h = copy.deepcopy(src)
        mesh = h["meshes"][0]
        details(mesh, h, src, stream, buffer, start, weights, budget)
        size = buffer.tell()
        h["buffers"][0]["byteLength"] = size
        data = json.dumps(h, separators=(",", ":")).encode()
        data += b" " * (-len(data) % 4)
        with out.open("wb") as f:
            f.write(
                struct.pack(
                    "<4s4I", b"glTF", 2, 28 + size + len(data), len(data), 0x4E4F534A
                )
            )
            f.write(data)
            f.write(struct.pack("<II", size, 0x004E4942))
            buffer.seek(0)
            shutil.copyfileobj(buffer, f, 1024 * 1024)
    print(len(mesh["weights"]), "morphs written to", out)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--project", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--budget", type=int, default=60000)
    cli.add_argument("--source", type=Path)
    cli.add_argument("--weights", type=Path)
    main(**vars(cli.parse_args()))
