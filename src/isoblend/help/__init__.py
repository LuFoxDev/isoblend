"""
Help texts of all settings, in one hand-editable Markdown file: options.md.

    # Page
    ## Card title {#key}
    text shown by the "?" button of that card

The file is plain Markdown, so a documentation page can use it as it is
({#key} is the usual heading-anchor syntax of MkDocs and Pandoc).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

HELP_FILE = Path(__file__).with_name("options.md")
_PAGE = re.compile(r"^# (?P<title>.+?)\s*$")
_SECTION = re.compile(r"^## (?P<title>.+?)\s*\{#(?P<key>[\w-]+)\}\s*$")


@dataclass
class HelpSection:
    key: str
    title: str
    page: str
    body: str          # Markdown


def parse(text: str) -> dict[str, HelpSection]:
    out: dict[str, HelpSection] = {}
    page, current, lines = "", None, []

    def close():
        if current is not None:
            current.body = "\n".join(lines).strip()

    for line in text.splitlines():
        if m := _PAGE.match(line):
            close()
            page, current, lines = m["title"], None, []
        elif m := _SECTION.match(line):
            close()
            if m["key"] in out:
                raise ValueError(f"help section {m['key']!r} appears twice")
            current, lines = HelpSection(m["key"], m["title"], page, ""), []
            out[current.key] = current
        else:
            lines.append(line)
    close()
    return out


def load() -> dict[str, HelpSection]:
    """All sections by key; read anew each time, so edits show up without a restart."""
    return parse(HELP_FILE.read_text(encoding="utf-8"))
