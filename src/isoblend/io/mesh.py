"""In-memory representation of a data source: points, point fields, cells, metadata."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class MeshData:
    """
    Point data read from a file.

    points   : float (N, dim), dim = 2 (x, y) or 3 (x, y, z)
    fields   : name -> (N,) or (N, k) array; complex for modes, float for real data
    cells    : cell type ("triangle", "tetra", ...) -> int (M, nodes) connectivity
    metadata : free-form, e.g. {"omega": complex, "format": "xdmf", "path": ...}
    """

    points: np.ndarray
    fields: dict[str, np.ndarray] = field(default_factory=dict)
    cells: dict[str, np.ndarray] = field(default_factory=dict)
    metadata: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.points = np.asarray(self.points, dtype=float)
        if self.points.ndim != 2 or self.points.shape[1] not in (2, 3):
            raise ValueError(f"points must have shape (N, 2) or (N, 3), got {self.points.shape}")

    @property
    def dim(self) -> int:
        return int(self.points.shape[1])

    @property
    def n_points(self) -> int:
        return int(self.points.shape[0])

    def bounds(self) -> list[tuple[float, float]]:
        return [(float(c.min()), float(c.max())) for c in self.points.T]

    def field_names(self) -> list[str]:
        return list(self.fields)

    def is_complex(self, name: str) -> bool:
        return np.iscomplexobj(self.fields[name])

    def select(self, name: str, component: int | str | None = None) -> np.ndarray:
        """
        One scalar field as a (N,) array.

        component: None for scalar fields; an index for vector fields; "magnitude"
        for the Euclidean norm of a *real* vector field (the norm of a complex
        vector is not a harmonic quantity, so it is refused).
        """
        if name not in self.fields:
            raise KeyError(f"Field {name!r} not found. Available: {self.field_names()}")
        arr = self.fields[name]
        if arr.ndim == 1:
            if component not in (None, 0):
                raise ValueError(f"Field {name!r} is scalar; component {component!r} is not valid")
            return arr
        if component is None:
            raise ValueError(f"Field {name!r} has {arr.shape[1]} components; set 'component' "
                             f"(0..{arr.shape[1] - 1} or 'magnitude')")
        if component == "magnitude":
            if np.iscomplexobj(arr):
                raise ValueError(f"'magnitude' of the complex vector field {name!r} is not supported; "
                                 f"pick a component")
            return np.linalg.norm(arr, axis=1)
        return arr[:, int(component)]
