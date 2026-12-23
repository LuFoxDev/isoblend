"""Synthetic data files in FELiCS / VTU layouts."""

from __future__ import annotations

import os
from pathlib import Path

import h5py
import numpy as np
import pytest


def annulus_mesh(r_in=0.5, r_out=3.0, n_r=30, n_t=96):
    """2D points + triangles of an annulus (a 2D domain with a hole, like a cylinder wake)."""
    r = np.linspace(r_in, r_out, n_r)
    t = np.linspace(0, 2 * np.pi, n_t, endpoint=False)
    R, T = np.meshgrid(r, t, indexing="ij")
    pts = np.column_stack([(R * np.cos(T)).ravel(), (R * np.sin(T)).ravel()])
    idx = np.arange(n_r * n_t).reshape(n_r, n_t)
    tris = []
    for i in range(n_r - 1):
        for j in range(n_t):
            a, b = idx[i, j], idx[i, (j + 1) % n_t]
            c, d = idx[i + 1, j], idx[i + 1, (j + 1) % n_t]
            tris += [[a, b, d], [a, d, c]]
    return pts, np.array(tris)


def write_felics_xdmf(folder: Path, stem: str, points: np.ndarray, fields: dict, triangles=None,
                      mag_angle: bool = False) -> Path:
    """
    FELiCS-style output: mesh.h5 with coordinates (+ cells), <stem>.h5 with the
    field data, <stem>.xmf referencing both through Function DataItems.
    """
    folder.mkdir(parents=True, exist_ok=True)
    n = len(points)
    with h5py.File(folder / "mesh.h5", "w") as f:
        for i, c in enumerate("xyz"[: points.shape[1]]):
            f[f"/coordinates/{c}"] = points[:, i]
        if triangles is not None:
            f["/cells/triangles"] = np.asarray(triangles).ravel()
    with h5py.File(folder / f"{stem}.h5", "w") as f:
        for name, v in fields.items():
            if mag_angle:
                f[f"{name}_magnitude"] = np.abs(v)
                f[f"{name}_angle"] = np.angle(v)
            else:
                f[f"{name}_real"] = np.real(v)
                f[f"{name}_imag"] = np.imag(v)

    geo = "".join(
        f'<DataItem Format="HDF" Dimensions="{n}">mesh.h5:/coordinates/{c}</DataItem>\n'
        for c in "xyz"[: points.shape[1]])
    topo = ""
    if triangles is not None:
        m = len(triangles)
        topo = (f'<Topology Type="Triangle" NumberOfElements="{m}">'
                f'<DataItem ItemType="Function" Dimensions="{3 * m}" Function="$0 - 0">'
                f'<DataItem Format="HDF" DataType="Int" Dimensions="{3 * m}">mesh.h5:/cells/triangles'
                f'</DataItem></DataItem></Topology>\n')
    attrs = ""
    for name in fields:
        for part, trig in (("real", "cos"), ("imag", "sin")):
            if mag_angle:
                item = (f'<DataItem ItemType="Function" Dimensions="{n}" Function="$0*({trig}($1))">'
                        f'<DataItem Format="HDF" Dimensions="{n}">{stem}.h5:{name}_magnitude</DataItem>'
                        f'<DataItem Format="HDF" Dimensions="{n}">{stem}.h5:{name}_angle</DataItem>'
                        f'</DataItem>')
            else:
                item = (f'<DataItem ItemType="Function" Dimensions="{n}" Function="$0">'
                        f'<DataItem Format="HDF" Dimensions="{n}">{stem}.h5:{name}_{part}</DataItem>'
                        f'</DataItem>')
            attrs += (f'<Attribute Name="{name}_{part}" Center="Node" AttributeType="Scalar">'
                      f'{item}</Attribute>\n')
    gtype = "X_Y" if points.shape[1] == 2 else "X_Y_Z"
    xml = (f'<?xml version="1.0" ?>\n<Xdmf Version="2.0"><Domain><Grid Name="grid">\n{topo}'
           f'<Geometry Type="{gtype}">\n{geo}</Geometry>\n{attrs}</Grid></Domain></Xdmf>\n')
    path = folder / f"{stem}.xmf"
    path.write_text(xml)
    return path


@pytest.fixture
def annulus():
    return annulus_mesh()


@pytest.fixture
def felics_tests_dir():
    root = os.environ.get("ISOBLEND_FELICS_TESTS")
    if not root or not Path(root).is_dir():
        pytest.skip("set ISOBLEND_FELICS_TESTS to a felics-tests checkout")
    root = Path(root)
    return root / "cases" if (root / "cases").is_dir() else root
