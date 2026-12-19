"""Index the entire 729-point GLR metadata table on the matching GNM v4 topology."""

import numpy as np
import json


def table(model, metadata, modes):
    d = np.load(model)
    ind = np.array(
        json.loads(metadata.read_text())["signatures"][0]["tasks"][0]["landmarks"][
            "landmark_indices"
        ]
    )
    assert len(ind) == 729 and ind.min() >= 0 and ind.max() < len(d["template_vertex_positions"])
    v = (d["template_vertex_positions"] - d["template_joint_positions"][2:].mean(0)) * 100
    g = dict(zip(d["vertex_group_names"], d["vertex_groups"]))
    basis = (
        d["vertex_identity_basis"][:modes]
        - d["joint_identity_basis"][:modes, 2:].mean(1)[:, None]
    ) * 100
    exp = d["expression_basis"] * 100
    expr = list(d["expression_names"])
    data = []
    for i, j in enumerate(ind):
        terms = []
        for n, vec in enumerate(exp[:, j]):
            if not expr[n].startswith("tongue") and np.linalg.norm(vec) > 0.008:
                terms.extend([expr[n], *vec])
        neck = d["skinning_weights"][0, j]
        role = 0
        if g["ears"][j] > 0.5:
            role = 1
        elif neck > 0.3:
            role = 2
        elif g["skin_exterior"][j] < 0.5:
            role = 3
        elif abs(v[j, 0]) > 5.5 or v[j, 1] < -9.5:
            role = 4
        elif v[j, 2] < -5:
            role = 5
        data.append([i, *v[j], *basis[:, j].flatten(), terms, neck, role])
    return json.dumps(data, separators=(",", ":"), default=lambda x: round(float(x), 5))
