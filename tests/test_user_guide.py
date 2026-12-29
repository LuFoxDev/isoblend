"""
docs/USER_GUIDE.md agrees with the help texts of the GUI and with the config
schema (no Qt needed). If a test fails, bring the guide up to date by hand.
"""

from __future__ import annotations

import dataclasses
import json
import re
import typing
from pathlib import Path

import pytest

from isoblend import help as help_texts
from isoblend.config import _dataclass_in, config_from_dict
from isoblend.config.schema import Config
from isoblend.materials import GEOMETRY_PRESETS, PARAMETERS, PRESETS

GUIDE = Path(__file__).parents[1] / "docs" / "USER_GUIDE.md"
TEXT = GUIDE.read_text(encoding="utf-8")
HELP = help_texts.load()
CONFIG_ONLY = "Only in the config: "
BOUNDARY = "geometry.boundaries.<name>"
# one entry in the guide for all keys below it
SUMMARISED = {"geometry.step[].bodies"}


def split(text: str, level: int) -> dict[str, str]:
    """{heading: text below it} for the headings of one level; "" is the text before the first one."""
    parts = re.split(rf"^{'#' * level} (.+)$", text, flags=re.M)
    assert len(set(parts[1::2])) == len(parts[1::2]), f"a heading appears twice: {parts[1::2]}"
    return {"": parts[0], **dict(zip(parts[1::2], parts[2::2], strict=True))}


CHAPTERS = {t: body for t, body in split(TEXT, 2).items() if re.match(r"\d+\. ", t)}
SECTIONS = {(chapter.split(" ", 1)[1], title.split(" ", 1)[1]): body
            for chapter, text in CHAPTERS.items() for title, body in split(text, 3).items() if title}


def explained(text: str) -> set[str]:
    """Lines of a text; a table row | **label** | config | meaning | counts as "- **label**: meaning"."""
    lines = set()
    for line in text.splitlines():
        cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line)]
        lines.add(f"- {cells[1]}: {cells[3]}" if len(cells) == 5 else line.strip())
    return lines


def schema_keys(cls=Config, prefix: str = "") -> dict[str, object]:
    """{key as written in the guide: default} for the whole config."""
    out: dict[str, object] = {}
    hints = typing.get_type_hints(cls)
    for f in dataclasses.fields(cls):
        key, tp = prefix + f.name, hints[f.name]
        value = f.default_factory() if f.default is dataclasses.MISSING else f.default
        inner = _dataclass_in(tp)
        if inner is None or value is None:
            out[key] = value
        if inner is not None:
            out.update(schema_keys(inner, key + "."))
        elif key not in SUMMARISED:
            args = typing.get_args(tp)
            if args and dataclasses.is_dataclass(args[-1]):
                entry = "[]." if typing.get_origin(tp) is list else ".<name>."
                out.update(schema_keys(args[-1], key + entry))
    return out


def load_example(raw: dict) -> None:
    """Load a part of a config; required entries are filled in."""
    sources = raw.setdefault("sources", {"main": {}})
    for source in sources.values():
        source.setdefault("path", "data.xmf")
    for layer in raw.setdefault("isosurfaces", [{}]):
        layer.setdefault("field", "ux")
        if layer.get("source") not in sources:
            assert "source" not in layer or len(sources) == 1
            layer["source"] = next(iter(sources))
    for step in raw.get("geometry", {}).get("step", []):
        step.setdefault("path", "body.step")
    if raw.get("coordinates", {}).get("system") == "cartesian2d":
        raw["coordinates"].setdefault("wavenumber", 1.0)
    config_from_dict(raw)


def test_same_chapters_and_sections():
    expected = [(s.page, s.title) for s in HELP.values()]
    assert list(SECTIONS) == expected


@pytest.mark.parametrize("key", sorted(HELP))
def test_help_texts(key):
    """Every option of the help window is in the guide, with the same words."""
    section = HELP[key]
    guide, wanted = split(SECTIONS[section.page, section.title], 4), split(section.body, 3)
    options = [t for t in guide if not t.startswith(CONFIG_ONLY)]
    assert options == list(wanted), f"other options than in options.md, section {{#{key}}}"
    for option, body in wanted.items():
        found = explained(guide[option])
        missing = [ln for ln in map(str.strip, body.splitlines()) if ln and ln not in found]
        assert not missing, f"USER_GUIDE.md, {section.title!r} / {option!r}: text differs from options.md"


def test_every_option_shows_its_config_entry():
    missing = [(section, option) for (_, section), body in SECTIONS.items()
               for option, text in split(body, 4).items() if option and "> **Config:** " not in text]
    assert not missing


def test_every_config_key_is_explained():
    keys = set(schema_keys()) - {"schema_version"}
    for prefix, presets in (("isosurfaces[]", PRESETS), (BOUNDARY, GEOMETRY_PRESETS)):
        keys |= {f"{prefix}.material.{k}" for preset in presets.values() for k in preset}
    # free-form blocks, explained entry by entry
    keys -= {"isosurfaces[].material", "sampling.crop"}
    keys |= {"isosurfaces[].material.preset", *(f"sampling.crop.{k}" for k in "xyzr")}
    explained_keys = set(re.findall(r"^> \*\*Config:\*\* `([^`]+)`", TEXT, flags=re.M))
    missing, unknown = sorted(keys - explained_keys), sorted(explained_keys - keys)
    assert not missing, "config keys without an entry in USER_GUIDE.md"
    assert not unknown, "USER_GUIDE.md explains config keys that do not exist"


def test_defaults():
    defaults = schema_keys()
    checked = 0
    for key, value in re.findall(r"^> \*\*Config:\*\* `([^`]+)`.*, default `([^`]+)`$", TEXT, flags=re.M):
        assert json.loads(value) == json.loads(json.dumps(defaults[key])), key
        checked += 1
    assert checked > 80


@pytest.mark.parametrize("prefix, presets", [("isosurfaces[]", PRESETS), (BOUNDARY, GEOMETRY_PRESETS)])
def test_material_defaults(prefix, presets):
    for key in PARAMETERS:
        expected = {name: json.loads(json.dumps(p[key])) for name, p in presets.items() if key in p}
        if expected:
            start = f"> **Config:** `{prefix}.material.{key}`"
            line = next(ln for ln in TEXT.splitlines() if ln.startswith(start))
            found = {name: json.loads(v) for v, name in re.findall(r"`([^`]+)` for `(\w+)`", line)}
            assert found == expected, line


@pytest.mark.parametrize("example", re.findall(r"^```json\n(.*?)^```", TEXT, flags=re.M | re.S))
def test_examples_load(example):
    load_example(json.loads(example if example.startswith("{") else "{" + example + "}"))


def test_choices():
    """The config values in the tables are accepted for the key of the option."""
    checked = 0
    for section in SECTIONS.values():
        for text in split(section, 4).values():
            values = re.findall(r'^\| \*\*.+?\*\* \| `("\w+")` \|', text, flags=re.M)
            keys = re.findall(r"^> \*\*Config:\*\* `([^`]+)`, text", text, flags=re.M)
            for value in values:
                raw = json.loads(value)
                for part in reversed(re.findall(r"\w+|\[\]", keys[0])):       # <name> becomes "name"
                    raw = [raw] if part == "[]" else {part: raw}
                load_example(raw)
                checked += 1
    assert checked > 30


def test_links():
    titles = re.findall(r"^#+ (.+)$", TEXT, flags=re.M)
    anchors = {re.sub(r"[^\w\- ]", "", t.lower()).replace(" ", "-") for t in titles}
    links = re.findall(r"\]\(([^)]+)\)", TEXT)
    assert not [ln for ln in links if ln.startswith("#") and ln[1:] not in anchors]
    assert not [ln for ln in links if "#" not in ln and not (GUIDE.parent / ln).exists()]
