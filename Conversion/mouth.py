"""Build a generic, two-axis GNM mouth rig. No subject or recorded sequence is required."""

import json
import numpy as np
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh

PAIRS = [[226, 233], [227, 234], [597, 603], [229, 236], [599, 605], [231, 238], [601, 607]]


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def oral_mask(v, g):
    x, y, z = v.T
    # Keep the lip rings contiguous. Feather into cheeks, nose and chin.
    r = np.sqrt((x / 4.2) ** 2 + ((y + 7.18) / 2.92) ** 2)
    region = smooth((1.43 - r) / 0.68) * smooth((z + 1.85) / 2.65)
    # Keep the full mobile chin on the same jaw. Put the transition below
    # the mandible, along the cheeks and near the back of the neck.
    jaw = (
        smooth((-y - 3.7) / 3.3)
        * smooth((7.45 - np.abs(x)) / 3.4)
        * smooth((z + 8.8) / 6.5)
        * smooth((y + 16.2) / 4.1)
    )
    region = np.maximum(region, jaw)
    inside = (
        g["mouth_sock"] + g["tongue"] + g["gums"] + g["teeth"] + g["upper_lip"] + g["lower_lip"]
    ) > 0.5
    return np.where(inside, 1, region).astype("f")


# Three authored, symmetric GNM lower-face directions. These are expression
# controls in the public basis, never head identity, camera or motion data.
# The coefficients approximate small, medium and wide opening silhouettes.
DIRECTIONS = np.float32(
    [
        [
            -0.2,
            -0.2,
            0,
            -0.4,
            -0.5,
            0,
            0.2,
            0.6,
            0.6,
            0.2,
            0.6,
            0.2,
            0,
            0.3,
            0.4,
            -0.6,
            -0.1,
            0.4,
            0,
            0.1,
            0,
            -0.6,
            -0.6,
            -1.2,
            -0.3,
        ],
        [
            -0.6,
            -0.4,
            -0.3,
            -1.1,
            -2,
            -0.9,
            1,
            0.7,
            2.5,
            1.6,
            0.5,
            -1.7,
            0,
            -1.5,
            1.3,
            -1.7,
            -1,
            1.4,
            -0.3,
            0.3,
            -0.3,
            -1.9,
            -1,
            0.9,
            -0.2,
        ],
        [
            -2.6,
            1.4,
            -0.4,
            -2.2,
            -4.3,
            -0.8,
            1,
            1.4,
            4.5,
            3.3,
            -2.2,
            -4.9,
            0,
            -3.7,
            2.8,
            -1.5,
            -3.6,
            2.3,
            -0.9,
            -0.5,
            -0.7,
            -2.5,
            1,
            1.5,
            -0.8,
        ],
    ]
)


def samples(std, xr, meta, base):
    ids = np.array(
        json.loads(meta.read_text())["signatures"][0]["tasks"][0]["landmarks"]["landmark_indices"]
    )
    basis = std["expression_basis"] * 100
    assert list(std["expression_names"][200:225]) == [
        "lower_face_region_%03d" % i for i in range(25)
    ]
    a, b, c = np.einsum("fi,ijk->fjk", DIRECTIONS, basis[200:225])
    # Ease the tongue back a little at maximum opening.
    c += -0.12 * basis[350] - 0.17 * basis[352] + 0.55 * basis[353] + 0.34 * basis[354]
    expr = dict(zip(xr["expression_names"], xr["expression_basis"] * 100))
    smile = expr["lip_corner_puller_l"] + expr["lip_corner_puller_r"]
    jaw = expr["jaw_drop"]
    mirror = std["mirror_indices"]

    def symmetric(x):
        return 0.5 * (x + x[mirror] * np.float32([-1, 1, 1]))

    def gap(v):
        return v[ids[226], 1] - v[ids[233], 1]

    jaw = symmetric(jaw)
    closed = min(0.0, float(gap(base)))
    neutral = [0 * jaw, a, 0.62 * jaw + 0.10 * b, 0.75 * jaw + 0.22 * c, 0.82 * jaw + 0.33 * c]
    broad = [0.86 * smile, 0.61 * smile + a, b, 0.51 * b + 0.49 * c, c]
    poses = []
    for row in (neutral, broad):
        for target, delta in zip([closed, 0.46, 1.08, 2.1, 3.22], row):
            pose = symmetric(delta)
            pose += jaw * ((target - gap(base + pose)) / gap(jaw))
            poses.append(pose)
    poses = np.asarray(poses, dtype="f")
    key = base[ids] + poses[:, ids]
    gaps = np.stack([key[:, a, 1] - key[:, b, 1] for a, b in PAIRS], 1)
    width = key[:, 232, 0] - key[:, 602, 0]
    lift = key[:, [232, 602], 1].mean(1) - key[:, [226, 233], 1].mean(1)
    features = np.column_stack([gaps, width, lift])
    assert np.all(np.diff(features[:, 0].reshape(2, -1), axis=1) > 0)
    assert np.all(width[5:] > width[:5]) and np.all(np.isfinite(features))
    return poses, features.astype(float).round(5).tolist()


def visibility(vertices, triangles, active):
    # Integrate directional visibility at actual mouth vertices. This preserves
    # the shadow of lips on incisors and tongue as well as the dark lip seam.
    v = np.ascontiguousarray(vertices, dtype="f")
    t = np.ascontiguousarray(triangles, dtype="i")
    scene = EmbreeScene()
    _geom = TriangleMesh(scene, v, t)  # Retain mesh storage for the ray queries.
    a, b, c = v[t].transpose(1, 0, 2)
    n = np.zeros_like(v)
    area = np.cross(b - a, c - a)
    for side in t.T:
        np.add.at(n, side, area)
    n /= np.maximum(1e-8, np.linalg.norm(n, axis=1, keepdims=True))
    ids = np.where(active)[0]
    origins = v[ids] + n[ids] * 0.013
    normal = n[ids]
    total = np.zeros(len(ids))
    hits = total.copy()
    seq = np.arange(224) + 0.5
    y = 1 - 2 * seq / len(seq)
    radius = np.sqrt(1 - y * y)
    angle = 2.3999632297 * seq
    rays = np.float32(np.c_[radius * np.cos(angle), y, radius * np.sin(angle)])
    for direction in rays:
        sunlight = max(0, float(direction @ np.array([0.36, 0.24, 0.90])))
        w = np.maximum(0, normal @ direction) * (0.15 + sunlight**2)
        k = np.where(w > 0)[0]
        if len(k) == 0:
            continue
        d = np.broadcast_to(direction, (len(k), 3)).copy()
        free = scene.run(origins[k], d, query="OCCLUDED") < 0
        total[k] += w[k]
        hits[k] += w[k] * free
    out = np.ones(len(v), dtype="f")
    out[ids] = hits / np.maximum(1e-6, total)
    return out


def prepare(std, xr, metadata, v, g, idx, shapes):
    poses, features = samples(std, xr, metadata, v)
    mask = oral_mask(v, g)
    local = mask[idx, None]
    # Use a modest smile for the middle shadow sample and an open grin for
    # the last one. Keep shading continuously interpolable across both axes.
    light_samples = [(0.0, v), (1.59, v + 0.5 * (poses[7] + poses[8])), (3.22, v + poses[9])]
    split = []
    full_normal = {}
    for k, b in list(shapes.items()):
        part = b * local
        if np.max(np.abs(part)) < 0.004:
            continue
        full_normal[k] = (b, 1 - local)
        full_normal["oral_" + k] = (b, local)
        shapes[k] = b - part
        shapes["oral_" + k] = part
        split.append(k)
    for j, delta in enumerate(poses):
        full_normal["fittedMouth" + str(j)] = (delta[idx], local)
        shapes["fittedMouth" + str(j)] = delta[idx] * local
    # Bake independent illumination for open, part-open and closed geometry.
    ao = [visibility(pos, std["triangles"], mask > 0.001) for _, pos in light_samples]
    # Darken the root and distal molars. Distances follow the bind-pose dentition.
    dent = g["teeth"] > 0.5
    front = smooth((v[:, 2] - 0.25) / 1.85)
    top = g["upper_teeth_and_gums"] > 0.5
    root = smooth(np.where(top, (-v[:, 1] - 6.45) / 0.71, (v[:, 1] + 8.1) / 0.80))
    for value in ao:
        value[dent] *= (0.42 + 0.58 * front[dent]) * (0.17 + 0.83 * root[dent])
    color = np.clip(np.column_stack(ao + [mask]), 0, 1).astype("f")
    info = dict(
        features=features,
        channels=split,
        pairs=PAIRS,
        aperture=[float(gap) for gap, _ in light_samples],
    )
    print(
        "Mouth rig:",
        len(poses),
        "mouth shapes,",
        len(split),
        "local controls, shading apertures",
        info["aperture"],
    )
    return color[idx], info, full_normal
