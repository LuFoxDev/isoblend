"""STEP / IGES / BREP import: tessellate per body with gmsh (OpenCASCADE). Optional: pip install gmsh."""

from __future__ import annotations

from pathlib import Path

import numpy as np


def gmsh_available() -> bool:
    try:
        import gmsh  # noqa: F401
    except ImportError:
        return False
    return True


def read_step(path: str | Path, scale: float = 1.0, offset=(0.0, 0.0, 0.0), mesh_size: float | None = None,
              curvature_points: int = 24) -> list[tuple[str, np.ndarray, np.ndarray]]:
    """
    [(body name, vertices (n, 3), triangles (k, 3))] in physical coordinates
    (file units × scale + offset). Bodies are the solids of the file; a file
    without solids gives one entry per surface (or one in total for many).
    """
    try:
        import gmsh
    except ImportError as exc:
        raise ImportError("STEP import needs gmsh: pip install isoblend[step]") from exc

    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(path)
    started = not gmsh.isInitialized()
    if started:
        gmsh.initialize(interruptible=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add(f"isoblend_{path.stem}")
        gmsh.model.occ.importShapes(str(path))
        gmsh.model.occ.synchronize()
        lo = np.array(gmsh.model.getBoundingBox(-1, -1)[:3])
        hi = np.array(gmsh.model.getBoundingBox(-1, -1)[3:])
        diag = float(np.linalg.norm(hi - lo)) or 1.0
        gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", curvature_points)
        gmsh.option.setNumber("Mesh.MeshSizeMax", mesh_size if mesh_size else diag / 40.0)
        gmsh.option.setNumber("Mesh.MeshSizeMin", (mesh_size if mesh_size else diag / 40.0) / 20.0)
        gmsh.model.mesh.generate(2)

        nodes, coords, _ = gmsh.model.mesh.getNodes()
        coords = np.asarray(coords, float).reshape(-1, 3)
        index = np.zeros(int(nodes.max()) + 1, dtype=np.int64)
        index[nodes.astype(np.int64)] = np.arange(len(nodes))

        def triangles(surface_tags):
            out = []
            for s in surface_tags:
                types, _, conn = gmsh.model.mesh.getElements(2, s)
                for t, c in zip(types, conn, strict=True):
                    if t == 2:       # 3-node triangle
                        out.append(index[np.asarray(c, np.int64)].reshape(-1, 3))
            return np.vstack(out) if out else np.zeros((0, 3), np.int64)

        groups: list[tuple[str, list[int]]] = []
        volumes = gmsh.model.getEntities(3)
        for i, (_, tag) in enumerate(volumes):
            name = (gmsh.model.getEntityName(3, tag) or "").split("/")[-1].strip()
            if not name or name.isdigit():
                name = f"body {i + 1}"
            surfs = [abs(s) for _, s in gmsh.model.getBoundary([(3, tag)], oriented=False, combined=False)]
            groups.append((name, surfs))
        if not groups:
            surfaces = [t for _, t in gmsh.model.getEntities(2)]
            if len(surfaces) <= 12:
                groups = [(gmsh.model.getEntityName(2, t) or f"surface {t}", [t]) for t in surfaces]
            else:
                groups = [(path.stem, surfaces)]

        result, seen = [], {}
        for name, surfs in groups:
            f = triangles(surfs)
            if len(f) == 0:
                continue
            used = np.unique(f)
            remap = np.full(len(coords), -1, np.int64)
            remap[used] = np.arange(len(used))
            v = coords[used] * float(scale) + np.asarray(offset, float)
            seen[name] = seen.get(name, 0) + 1
            result.append((name if seen[name] == 1 else f"{name} {seen[name]}", v, remap[f]))
        return result
    finally:
        gmsh.model.remove() if gmsh.isInitialized() and gmsh.model.list() else None
        if started:
            gmsh.finalize()
