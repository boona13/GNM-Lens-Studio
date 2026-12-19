"""Convert Google GNM v4 OpenXR Head to a centimetre-space Lens Studio mesh."""

import numpy as np
import json
import struct
from pathlib import Path as P


def glb(path, positions, faces, shapes, colors, split, grid, indices, ao, full_normal):
    data = bytearray()
    views = []
    access = []

    def acc(a, idx=False):
        a = np.ascontiguousarray(a, dtype="<u2" if idx else "<f4")
        while len(data) % 4:
            data.append(0)
        views.append(
            dict(
                buffer=0,
                byteOffset=len(data),
                byteLength=a.nbytes,
                target=34963 if idx else 34962,
            )
        )
        data.extend(a.tobytes())
        node = dict(
            bufferView=len(views) - 1,
            componentType=5123 if idx else 5126,
            count=a.size if idx else len(a),
            type="SCALAR" if idx else "VEC" + str(a.shape[1]),
        )
        if not idx:
            node.update(min=a.min(0).tolist(), max=a.max(0).tolist())
        access.append(node)
        return len(access) - 1

    def normals(v):
        a, b, c = v[faces].transpose(1, 0, 2)
        n = np.zeros_like(v)
        area = np.cross(b - a, c - a)
        for axis in faces.T:
            np.add.at(n, axis, area)
        return n / np.maximum(1e-9, np.linalg.norm(n, axis=1, keepdims=True))

    normal = normals(positions)
    tangent = np.cross(np.float32([0, 1, 0]), normal)
    tangent /= np.maximum(1e-7, np.linalg.norm(tangent, axis=1, keepdims=True))
    attrib = dict(
        POSITION=acc(positions[split]),
        NORMAL=acc(normal[split]),
        TANGENT=acc(np.c_[tangent, np.ones(len(tangent))][split]),
        TEXCOORD_0=acc(colors[split]),
        TEXCOORD_1=acc(grid),
        COLOR_0=acc(ao[split]),
    )
    idx = acc(indices, True)
    # Compute normals before spatial feathering, then blend directions.
    # Differentiating the masked deltas independently creates false creases.
    targets = []
    for name, s in shapes.items():
        unmasked, weight = full_normal.get(name, (s, 1.0))
        dn = (normals(positions + unmasked) - normal) * weight
        targets.append(dict(POSITION=acc(s[split]), NORMAL=acc(dn[split])))
    prim = dict(attributes=attrib, indices=idx, mode=4, targets=targets)
    mesh = dict(
        name="GNM",
        primitives=[prim],
        weights=[0.0] * len(targets),
        extras={"targetNames": list(shapes)},
    )
    root = dict(
        asset={"version": "2.0", "generator": "GNM Adaptive / Google GNM v4 OpenXR head"},
        scene=0,
        scenes=[dict(nodes=[0])],
        nodes=[dict(mesh=0, name="GNM")],
        meshes=[mesh],
        bufferViews=views,
        buffers=[dict(byteLength=len(data))],
        accessors=access,
    )
    line = json.dumps(root, separators=(",", ":")).encode()
    line += b" " * (-len(line) % 4)
    data.extend(b"\0" * (-len(data) % 4))
    path.write_bytes(
        struct.pack("<4s4I", b"glTF", 2, len(data) + len(line) + 28, len(line), 0x4E4F534A)
        + line
        + struct.pack("<2I", len(data), 0x004E4942)
        + data
    )


def quad_grid(quads):
    # Cover each quad by the unit square. Choose rotations/reflections that reuse
    # neighbouring corner labels. Duplicate UV seams only, keeping normal continuity.
    from collections import defaultdict, deque

    adjacent = defaultdict(list)
    for j, face in enumerate(quads):
        for k in face:
            adjacent[k].append(j)
    opts = [tuple((i + d * k) % 4 for k in range(4)) for i in range(4) for d in (-1, 1)]
    assigned = {}
    pending = set(range(len(quads)))
    corners = np.zeros_like(quads)
    while pending:
        j = min(pending)
        pending.remove(j)
        todo = deque([j])
        while todo:
            j = todo.popleft()
            face = list(quads[j])
            choice = max(
                opts, key=lambda o: sum((k, corner) in assigned for k, corner in zip(face, o))
            )
            for a, (k, corner) in enumerate(zip(face, choice)):
                corners[j, a] = assigned.setdefault((k, corner), len(assigned))
                for neighbour in adjacent[k]:
                    if neighbour in pending:
                        pending.remove(neighbour)
                        todo.append(neighbour)
    pairs = np.array(list(assigned))
    grid = np.float32([[0, 0], [1, 0], [1, 1], [0, 1]])[pairs[:, 1]]
    assert len(grid) < 65536
    return pairs[:, 0], grid, np.vstack([corners[:, :3], corners[:, [2, 3, 0]]])


def build(source, dest, std, metadata, modes):
    import mouth

    d = np.load(source)
    center = d["template_joint_positions"][2:].mean(0)
    v = (d["template_vertex_positions"] - center) * 100
    pivot = (d["template_joint_positions"][1] - center) * 100
    g = dict(zip(d["vertex_group_names"], d["vertex_groups"]))
    q = d["quads"]
    # Preserve the full skin, neck, teeth, tongue and outer eyeballs.
    q = q[(g["eye_interiors"][q] < 0.5).all(1)]
    idx, q = np.unique(q.ravel(), return_inverse=True)
    q = q.reshape(-1, 4)
    t = np.vstack([q[:, :3], q[:, [2, 3, 0]]])
    split, grid, indices = quad_grid(q)
    w = d["skinning_weights"][0]
    # Google GNM Studio's cubic neck attenuation from the non-root weights.
    a = np.clip((d["skinning_weights"][1:].sum(0) - 0.01) / 0.27, 0, 1)
    fade = a * a * (3 - 2 * a)
    uv = np.zeros((len(v), 2), np.float32)
    # x stores scalp proximity, y stores neck opacity. Leave room for UV flips.
    uv[:, 0] = 0.035 + 0.18 * np.clip((v[:, 1] - 2.5) / 7.5, 0, 1)
    uv[:, 1] = 0.02 + 0.46 * fade
    for side, eye in [("left_eye", 2), ("right_eye", 3)]:
        take = g[side] > 0.5
        xy = (v[take] - (d["template_joint_positions"][eye] - center) * 100)[:, :2]
        uv[take, 0] = 0.5 + xy[:, 0] * 0.07
        uv[take, 1] = 0.2 + xy[:, 1] * 0.07
        uv[take, 0] += (v[take, 2] < 0) * 0.015
    # Keep the oral lining next to the skin range so it can never pass
    # through the iris shader when GL interpolates a shared edge.
    uv[g["upper_lip"] > 0.5, 0] = 0.006
    uv[g["lower_lip"] > 0.5, 0] = 0.014
    uv[g["mouth_sock"] > 0.5, 0] = -0.25
    uv[g["gums"] > 0.5, 0] = 0.705
    uv[g["tongue"] > 0.5, 0] = 0.79
    uv[g["teeth"] > 0.5, 0] = 0.91
    shapes = {
        str(k): x[idx] * 100
        for k, x in zip(d["expression_names"], d["expression_basis"])
        if not k.startswith("tongue")
    }
    ao, info, full_normal = mouth.prepare(std, d, metadata, v, g, idx, shapes)
    for i, x in enumerate(d["vertex_identity_basis"][:modes]):
        shapes["id%02d" % i] = (x - d["joint_identity_basis"][i, 2:].mean(0))[idx] * 100
    # Linear blend skinning B(v) = v + w*(R-I)*(v-head_joint).
    # Carry rotation entries and the independent lower-neck fit as native morphs.
    for r in range(3):
        for c in range(3):
            x = np.zeros_like(v)
            x[:, r] = w * (v[:, c] - pivot[c])
            shapes["neck%d%d" % (r, c)] = x[idx]
    for name, axis, field in [("neckX", 0, w), ("neckY", 1, w), ("neckWidth", 0, w * v[:, 0])]:
        x = np.zeros_like(v)
        x[:, axis] = field
        shapes[name] = x[idx]
    # A small surface allowance for the uncertainty of the silhouette.
    # Do not move the mouth, brows, lids or the ear canal.
    x, y, z = v.T
    side = np.clip((np.abs(x) - 4.8) / 2.3, 0, 1)
    outer = g["skin_exterior"]
    cover = np.zeros_like(v)
    cover[:, 0] = outer * x * (0.009 * side + 0.035 * g["ears"] + 0.052 * w)
    cover[:, 1] = outer * (0.085 * g["ears"] - 0.055 * g["chin_region"])
    cover[:, 2] = outer * (
        0.15 * np.clip((y - 1) / 3, 0, 1) + 0.145 * g["nose_region"] + 0.055 * side
    )
    shapes["contour"] = cover[idx]
    print(
        len(idx),
        "unique,",
        len(split),
        "render vertices,",
        len(t),
        "triangles,",
        len(shapes),
        "shapes",
        pivot,
    )
    glb(P(dest), v[idx], t, shapes, uv[idx], split, grid, indices, ao, full_normal)
    return info
