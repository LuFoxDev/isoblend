"""Structured sampling grids. Volume arrays are indexed [i0, i1, i2] along the grid axes."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


def _index_to_coord(idx: np.ndarray, axis: np.ndarray) -> np.ndarray:
    return np.interp(idx, np.arange(len(axis), dtype=float), axis)


@dataclass
class CartesianGrid:
    """Axes x, y, z (physical coordinates of the data)."""

    x: np.ndarray
    y: np.ndarray
    z: np.ndarray

    kind = "cartesian"

    @property
    def axes(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        return self.x, self.y, self.z

    @property
    def shape(self) -> tuple[int, int, int]:
        return len(self.x), len(self.y), len(self.z)

    @property
    def spacing(self) -> np.ndarray:
        return np.array([(a[-1] - a[0]) / max(len(a) - 1, 1) for a in self.axes], dtype=float)

    def to_world(self, idx: np.ndarray) -> np.ndarray:
        """Fractional grid indices (n, 3) → physical (x, y, z)."""
        return np.column_stack([_index_to_coord(idx[:, i], a) for i, a in enumerate(self.axes)])

    def points(self) -> np.ndarray:
        X, Y, Z = np.meshgrid(*self.axes, indexing="ij")
        return np.column_stack([X.ravel(), Y.ravel(), Z.ravel()])


@dataclass
class CylindricalGrid:
    """
    Axes x (axis of revolution), r >= 0 and theta [rad].
    Physical position: (x, r cos θ, r sin θ).
    """

    x: np.ndarray
    r: np.ndarray
    theta: np.ndarray

    kind = "cylindrical"

    @property
    def axes(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        return self.x, self.r, self.theta

    @property
    def shape(self) -> tuple[int, int, int]:
        return len(self.x), len(self.r), len(self.theta)

    @property
    def full_turn(self) -> bool:
        return abs(abs(self.theta[-1] - self.theta[0]) - 2.0 * np.pi) < 1e-9

    def to_world(self, idx: np.ndarray) -> np.ndarray:
        x = _index_to_coord(idx[:, 0], self.x)
        r = _index_to_coord(idx[:, 1], self.r)
        th = _index_to_coord(idx[:, 2], self.theta)
        return np.column_stack([x, r * np.cos(th), r * np.sin(th)])
