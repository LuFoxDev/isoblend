"""Rendered quantities of q(x, t) = Re[Q e^{-iωt}], their normalisation and the phase reference."""

from __future__ import annotations

import numpy as np

PARTS = ("real", "imag", "abs", "phase", "cos_phase")
NORMALIZATIONS = ("max", "median")


def evaluate(values: np.ndarray, omega: float, t: float, part: str) -> np.ndarray:
    """Real 3D array of the requested part at time t (ω: real angular frequency)."""
    if part == "abs":
        return np.abs(values)
    z = values * np.exp(-1j * omega * t) if omega else values
    if part == "real":
        return z.real
    if part == "imag":
        return z.imag
    if part == "phase":
        return np.angle(z)
    if part == "cos_phase":
        return np.cos(np.angle(z))
    raise ValueError(f"part must be one of {PARTS}, got {part!r}")


def is_animated(part: str, omega: float) -> bool:
    return part != "abs" and bool(omega)


def normalization(values: np.ndarray, omega: float, part: str, method: str = "max",
                  inside: np.ndarray | None = None) -> float:
    """
    Denominator N of relative levels (level_abs = level × N).

    real/imag: the peak of |part| over a period, which is max|Q| for ω ≠ 0
    (max|Re Q| resp. max|Im Q| for a static field); abs: max|Q|;
    phase: π; cos_phase: 1. method "median" uses the median over the voxels
    inside the data instead of the maximum.
    """
    if part == "phase":
        return float(np.pi)
    if part == "cos_phase":
        return 1.0
    if part in ("real", "imag") and not omega:
        mag = np.abs(values.real if part == "real" else values.imag)
    else:
        mag = np.abs(values)
    if inside is not None and inside.any():
        mag = mag[inside]
    mag = mag[np.isfinite(mag)]
    if mag.size == 0:
        return 1.0
    if method == "max":
        n = float(mag.max())
    elif method == "median":
        n = float(np.median(mag))
    else:
        raise ValueError(f"normalization must be one of {NORMALIZATIONS}, got {method!r}")
    return n if n > 0.0 else 1.0


def reference_index(values: np.ndarray) -> tuple:
    """
    Index of the peak of |Q|. Ties within a relative 1e-9 (e.g. a travelling wave,
    whose |Q| is constant along z) resolve to the first index, so the choice does
    not depend on round-off and stays the same after a phase rotation.
    """
    mag = np.abs(values)
    mag = np.where(np.isfinite(mag), mag, -1.0)
    flat = np.flatnonzero(mag.ravel() >= mag.max() * (1.0 - 1e-9))
    return np.unravel_index(int(flat[0]), values.shape)


def reference_phase(values: np.ndarray) -> float:
    """arg Q at the peak of |Q|: rotating by e^{-iφ} makes the peak real and positive."""
    return float(np.angle(values[reference_index(values)]))
