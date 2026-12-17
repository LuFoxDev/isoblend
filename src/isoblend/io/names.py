"""
Metadata encoded in FELiCS output file names.

Known patterns (FELiCS 2.x and older):
    Mode_Modal_Direct_Omega_0.731+0.005j.xmf
    Mode_Resolvent_Response_Omega_0.700_GainNb_0.xmf
    Mode_Resolvent_Forcing_Omega_0.700_GainNb_0.xmf
    ModalSolution_Omega_Direct_(0.727+0.001j).xmf
    Resolvent_Omega0.7_Forcing_gain0.xmf
"""

from __future__ import annotations

import re
from pathlib import Path

_NUM = r"[+-]?\d+(?:\.\d*)?(?:[eE][+-]?\d+)?"
_OMEGA_RE = re.compile(
    rf"Omega_?(?:(?:Direct|Adjoint)_)?\(?\s*(?P<re>{_NUM})(?:\s*(?P<im>[+-]\s*\d+(?:\.\d*)?(?:[eE][+-]?\d+)?)j)?\s*\)?",
    re.IGNORECASE,
)
_GAIN_RE = re.compile(r"(?:GainNb_|gain)(?P<n>\d+)", re.IGNORECASE)
_KINDS = ("Response", "Forcing", "Direct", "Adjoint")


def parse_mode_name(path: str | Path) -> dict:
    """
    Return {"analysis", "kind", "omega", "gain_number"} parsed from a file name;
    entries that cannot be determined are None.
    analysis: "resolvent" | "modal";  kind: "response" | "forcing" | "direct" | "adjoint".
    """
    stem = Path(path).stem
    low = stem.lower()
    analysis = "resolvent" if "resolvent" in low else "modal" if "modal" in low else None
    kind = next((k.lower() for k in _KINDS if k.lower() in low), None)
    if analysis is None and kind in ("response", "forcing"):
        analysis = "resolvent"

    omega = None
    m = _OMEGA_RE.search(stem)
    if m:
        re_part = float(m.group("re"))
        im_part = float(m.group("im").replace(" ", "")) if m.group("im") else 0.0
        omega = complex(re_part, im_part)

    g = _GAIN_RE.search(stem)
    gain_number = int(g.group("n")) if g else None
    return {"analysis": analysis, "kind": kind, "omega": omega, "gain_number": gain_number}


def partner_path(path: str | Path, kind: str) -> Path:
    """
    The file of another kind for the same mode, e.g. the forcing of a resolvent
    response ("Response" → "Forcing" in the file name, case kept).
    """
    p = Path(path)
    current = parse_mode_name(p)["kind"]
    if current is None:
        raise ValueError(f"Cannot tell the kind (response/forcing/...) of {p.name}")
    name = re.sub(current, lambda m: kind.capitalize() if m.group(0)[0].isupper() else kind.lower(),
                  p.name, count=1, flags=re.IGNORECASE)
    return p.with_name(name)
