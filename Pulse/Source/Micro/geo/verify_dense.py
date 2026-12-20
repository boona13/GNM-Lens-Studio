"""Validate a dense GNM GLB against its original GNM Relief weights and mesh."""

import argparse
from contextlib import ExitStack
from pathlib import Path

import numpy as np

from dense import (
    attr,
    area,
    interpolate,
    pair,
    read_header,
    refine,
    topology,
    unit,
)


def connectivity(p, t, weld):
    # Count edge incidence independently of rendering seams. Compare surface
    # topology, boundary positions and orientation to the original.
    faces = weld[t]
    i = faces.ravel()
    j = np.roll(faces, -1, axis=1).ravel()
    edges, inv, freq = np.unique(pair(i, j), return_inverse=True, return_counts=True)
    signs = np.bincount(inv, weights=np.sign(i - j))
    assert ((freq == 1) | ((freq == 2) & (signs == 0))).all()
    assert (np.linalg.norm(area(p, t), axis=1) > 1.0e-12).all()
    boundary = edges[freq == 1]
    return len(np.unique(weld)) - len(edges) + len(faces), boundary


def verify(project, dense, weights=None, budget=60000, source=None):
    source = source or project / "Assets/GNM.glb"
    weights = (
        weights
        or project
        / "Source/Adaptive/Conversion/weights/gnm-v4/v4_0/gnm_openxr_head.npz"
    )
    with ExitStack() as stack:

        def load(path):
            f = stack.enter_context(path.open("rb"))
            h, start = read_header(f)
            mesh = h["meshes"][0]
            assert path.stat().st_size == start + h["buffers"][0]["byteLength"]
            return mesh, mesh["primitives"][0], lambda i: attr(f, h, start, i)

        m0, prim0, src = load(source)
        mesh, prim, get = load(dense)
        names = mesh["extras"]["targetNames"]
        assert names == m0["extras"]["targetNames"] and len(names) == 190
        assert m0["weights"] == mesh["weights"]
        assert prim0["attributes"].keys() == prim["attributes"].keys()
        assert len(prim["targets"]) == len(prim0["targets"]) == len(names)
        p0 = src(prim0["attributes"]["POSITION"])
        v = get(prim["attributes"]["POSITION"])
        t0 = src(prim0["indices"]).reshape(-1, 3).astype("int64")
        t = get(prim["indices"]).reshape(-1, 3).astype("int64")
        assert (t >= 0).all() and t.max() < len(v) <= 65000
        assert np.array_equal(p0, v[: len(p0)])
        w0, initial_safe = topology(p0, t0, weights)
        with np.load(weights, allow_pickle=False) as d:
            group = dict(zip(d["vertex_group_names"], d["vertex_groups"] > 0.5))
        excluded = ~group["skin_exterior"]
        for name in (
            "eyes",
            "eye_sockets",
            "ears",
            "upper_lip",
            "lower_lip",
            "teeth",
            "tongue",
            "mouth_sock",
            "gums",
        ):
            excluded |= group[name]
        expected, weld, safe, levels = refine(p0, t0, w0, initial_safe, budget)
        assert np.array_equal(t, expected)
        assert np.array_equal(v, interpolate(p0, levels))
        old_euler, old_boundary = connectivity(p0, t0, w0)
        euler, boundary = connectivity(v, t, weld)
        assert old_euler == euler and np.array_equal(old_boundary, boundary)
        print(
            "Euler characteristic:",
            euler,
            "boundary edges:",
            len(boundary),
            "unchanged",
        )
        _, unique, inv = np.unique(weld, return_index=True, return_inverse=True)
        assert np.array_equal(v, v[unique][inv])
        for name, ix in prim["attributes"].items():
            base = interpolate(src(prim0["attributes"][name]), levels)
            if name in ("NORMAL", "TANGENT"):
                base[:, :3] = unit(base[:, :3])
            assert np.allclose(base, get(ix), rtol=0, atol=3.0e-7), name
        n = get(prim["attributes"]["NORMAL"])
        assert np.array_equal(n, n[unique][inv])
        assert np.max(abs(np.linalg.norm(n, axis=1) - 1)) < 1e-6
        base_dp = np.zeros_like(v)
        fine = np.zeros_like(v)
        changed = np.zeros(len(v), bool)
        peaks = []
        angles = []
        for i, name in enumerate(names):
            for channel in ("POSITION", "NORMAL"):
                base = interpolate(src(prim0["targets"][i][channel]), levels)
                actual = get(prim["targets"][i][channel])
                assert np.isfinite(actual).all()
                assert np.array_equal(actual, actual[unique][inv]), (
                    name,
                    channel,
                    "seam mismatch",
                )
                if not name.startswith("sculpt_"):
                    assert np.array_equal(base, actual), (name, channel)
                    continue
                delta = actual - base
                # The new geometry ends one triangle ring before protected
                # anatomy. The exterior halo shares neighboring face normals.
                assert not delta[: len(p0)][excluded[w0]].any(), (
                    name,
                    channel,
                    "protected anatomy",
                )
                if channel == "POSITION":
                    assert not delta[~safe].any(), (name, "position exclusion ring")
                    active = np.linalg.norm(delta, axis=1)
                    peaks.append(float(active.max() * 10))
                    assert active[len(p0) :].max() > 0
                    changed |= active > 0.0
                    fine += delta
                    base_dp += base
                else:
                    assert delta.any()
                    angles.append(
                        float(
                            np.degrees(
                                2 * np.arcsin(np.linalg.norm(delta, axis=1).max() / 2)
                            )
                        )
                    )
        print("Morphs verified:", len(names), "sculpts:", len(peaks))
        print("Maximum geometric additions by region (mm):", np.round(peaks, 3))
        print("Peak absolute normal differences (deg):", np.round(angles, 2))
        print(
            "Unique displaced vertices:",
            changed[unique].sum(),
            "peak combined mm:",
            10 * np.linalg.norm(fine, axis=1).max(),
        )
        poses = {
            "neutral": {},
            "squint": {
                "eyes_closed_l": 0.65,
                "eyes_closed_r": 0.65,
                "cheek_raiser_l": 0.85,
                "cheek_raiser_r": 0.85,
            },
            "smile": {
                "fittedMouth9": 1,
                "lip_corner_puller_l": 0.9,
                "lip_corner_puller_r": 0.9,
            },
            "brow": {
                "outer_brow_raiser_l": 0.8,
                "inner_brow_raiser_l": 0.7,
                "outer_brow_raiser_r": 0.8,
                "inner_brow_raiser_r": 0.7,
            },
        }
        for label, pose in poses.items():
            rest = v.astype(float)
            for key, w in pose.items():
                rest += w * get(prim["targets"][names.index(key)]["POSITION"])
            ref = area(rest, t)
            test = area(rest + 1.4 * (base_dp + fine), t)
            ratio = (ref * test).sum(1) / (ref * ref).sum(1)
            print(label, "all corrections 1.4x signed min ratio", float(ratio.min()))
            assert ratio.min() > 0
        print(
            "Verified original attributes, UV seams, protected skin, 190 morphs and pose topology"
        )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--dense", type=Path, required=True)
    ap.add_argument("--weights", type=Path)
    ap.add_argument("--source", type=Path)
    ap.add_argument("--budget", type=int, default=60000)
    verify(**vars(ap.parse_args()))
