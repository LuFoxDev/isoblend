"""Every settings box of the GUI has a help text that covers its options (no Qt needed)."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

import isoblend
from isoblend import help as help_texts
from isoblend.materials import GEOMETRY_PARAMETERS, GEOMETRY_PRESETS, PARAMETERS, PRESETS

PAGES = Path(isoblend.__file__).parent / "gui" / "pages.py"
# row labels made of variables or shown under another name
RENAMED = {"Crop {}": "Crop x"}


def _text(node) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(v.value if isinstance(v, ast.Constant) else "{}" for v in node.values)
    return None


def cards() -> dict[str, list[str]]:
    """help key → labels of the rows and checkboxes of that card, from the source of pages.py."""
    calls = [n for n in ast.walk(ast.parse(PAGES.read_text(encoding="utf-8"))) if isinstance(n, ast.Call)]
    calls.sort(key=lambda n: (n.lineno, n.col_offset))
    out: dict[str, list[str]] = {}
    key = ""
    for c in calls:
        name = getattr(c.func, "id", getattr(c.func, "attr", ""))
        if name == "card":
            key = _text(c.args[1])
            assert key not in out, f"help key {key} used twice"
            out[key] = []
        elif name in ("addRow", "QCheckBox") and c.args and _text(c.args[0]):
            out[key].append(_text(c.args[0]))
    return out


def test_sections_match_the_cards():
    assert set(cards()) == set(help_texts.load())
    assert len(cards()) == 23


@pytest.mark.parametrize("key", sorted(cards()))
def test_every_option_is_explained(key):
    body = help_texts.load()[key].body
    headings = [ln[4:] for ln in body.splitlines() if ln.startswith("### ")]
    missing = [lab for lab in cards()[key] if RENAMED.get(lab, lab) not in headings]
    assert not missing, f"no '### ...' entry in section {{#{key}}} of options.md for {missing}"


def test_material_parameters():
    """Every parameter of a preset can be edited and is explained."""
    body = help_texts.load()["material-options"].body
    used = {k for p in PRESETS.values() for k in p}
    assert used | {k for p in GEOMETRY_PRESETS.values() for k in p} == set(PARAMETERS)
    assert not [k for k in used if f"### {PARAMETERS[k].label}\n" not in body]
    body = help_texts.load()["geometry-material"].body
    assert not [k for k in GEOMETRY_PARAMETERS if f"### {PARAMETERS[k].label}\n" not in body]


def test_parse_reports_duplicates():
    with pytest.raises(ValueError, match="twice"):
        help_texts.parse("# P\n## A {#a}\nx\n## B {#a}\ny\n")
