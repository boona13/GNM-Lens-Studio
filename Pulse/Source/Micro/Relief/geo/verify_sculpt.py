"""Check preserved source bytes and face geometry on the patched GLB."""

from pathlib import Path
import argparse
import numpy as np

from sculpt import accessor, mesh_info, normals, read_glb


def main(project, output, weights):
    head, blob = read_glb(output)
    before, old = read_glb(project / "Assets/GNM.glb")
    mesh = head["meshes"][0]
    previous = before["meshes"][0]
    prim = mesh["primitives"][0]
    original = previous["primitives"][0]
    n = len(previous["weights"])
    assert blob[: len(old)] == old
    for k in ("bufferViews", "accessors"):
        assert head[k][: len(before[k])] == before[k]
    for k in ("indices", "attributes", "mode"):
        assert prim[k] == original[k]
    assert mesh["weights"] == previous["weights"] + [0] * 11
    assert mesh["extras"]["targetNames"][:n] == previous["extras"]["targetNames"]
    assert prim["targets"][:n] == original["targets"]
    assert len(prim["targets"]) == n + 11
    v, g, q, weld, faces = mesh_info(head, blob, weights)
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
    safe = ~blocked
    safe[faces[blocked[faces].any(1)].ravel()] = False
    normal = normals(v, faces)

    def get(i, k):
        split = accessor(head, blob, prim["targets"][i][k])
        full = np.zeros_like(v)
        full[weld] = split
        assert np.array_equal(full[weld], split)
        return full

    dp = np.zeros_like(v)
    dn = np.zeros_like(v)
    abs_bounds = np.zeros(len(v))
    for i in range(n, n + 11):
        p = get(i, "POSITION")
        d = get(i, "NORMAL")
        assert not p[~safe].any() and not d[blocked].any()
        assert np.isfinite(p).all() and np.isfinite(d).all()
        assert np.max(abs(normals(v + p, faces) - normal - d)) < 1e-6
        length = np.linalg.norm(p, axis=1)
        assert 0.02 < length.max() < 0.11
        dp += p
        dn += d
        abs_bounds += length

    def areas(where):
        a, b, c = where[faces].transpose(1, 0, 2)
        return np.cross(b - a, c - a)

    def deformation_ratio(base, change):
        a = areas(base)
        b = areas(base + change)
        return np.sum(a * b, axis=1) / np.maximum(1.0e-15, np.sum(a * a, axis=1))

    # Deliberately abuse the rig by maxing every expression correction, even
    # physiologically opposing ones. Also check two pre-deformed bases.
    names = mesh["extras"]["targetNames"]
    tests = {
        "neutral": {},
        "grin": {"fittedMouth9": 1.0, "lip_corner_puller_l": 0.9, "lip_corner_puller_r": 0.9},
        "squint": {
            "cheek_raiser_l": 0.85,
            "cheek_raiser_r": 0.85,
            "eyes_closed_l": 0.65,
            "eyes_closed_r": 0.65,
        },
    }
    for label, pose in tests.items():
        base = v.copy()
        for key, w in pose.items():
            base += w * get(names.index(key), "POSITION")
        ratios = deformation_ratio(base, 1.4 * dp)
        assert ratios.min() > 0.2, (label, ratios.min())
        print(f"{label} at 1.4x, no flipped triangles. Min signed area ratio {ratios.min():.3f}")
    print(
        f"{np.count_nonzero(abs_bounds)} unique skin vertices. Worst-case displacement bound {abs_bounds.max() * 10:.3f} mm at 1x."
    )
    print(
        "Pass: intact source, unchanged topology, welded normals, protected eye and mouth surfaces"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--project", type=Path, required=True)
    p.add_argument("--glb", type=Path, required=True)
    p.add_argument("--weights", type=Path)
    a = p.parse_args()
    main(
        a.project,
        a.glb,
        a.weights or a.project / "Conversion/weights/gnm-v4/v4_0/gnm_openxr_head.npz",
    )
