"""Line-break encoding for Chinese text.

The engine's text layout breaks lines only at U+0020. The localized fonts
give U+0020 zero advance, so the build inserts U+0020 wherever a Chinese
line may break and turns the translator's visible spaces into U+00A0
followed by a break opportunity.
Markup tags (``<colour=...>``, ``<img ...>``, ``</colour>``) and entities
are copied unchanged; their inner spaces belong to the tag grammar.
"""
from __future__ import annotations

import re

from .font import is_wide

TOKEN = re.compile(r"<[^<>]*>|&[a-zA-Z]+;|&#\d+;")

# no break before these
CLOSE = set("，。、；：？！）》」』】〕〉”’…—·%）,.;:?!)]}")
# no break after these
OPEN = set("（《「『【〔〈“‘([{")


def _breakable(prev: str, cur: str) -> bool:
    if not (is_wide(prev) or is_wide(cur)):
        return False
    if cur in CLOSE or prev in OPEN:
        return False
    if prev == "—" and cur == "—" or prev == "…" and cur == "…":
        return False
    return True


def encode(text: str) -> str:
    out: list[str] = []
    prev = ""  # last visible character; tags are transparent
    pos = 0
    for m in TOKEN.finditer(text):
        prev = _encode_run(text[pos:m.start()], out, prev)
        out.append(m.group(0))
        if m.group(0).startswith("&"):
            prev = "&"
        pos = m.end()
    _encode_run(text[pos:], out, prev)
    return "".join(out)


def _encode_run(run: str, out: list[str], prev: str) -> str:
    for ch in run:
        if ch == " ":
            out.append(" ")
            prev = " "
            continue
        if prev == " " and ch not in CLOSE or prev not in ("", " ") and _breakable(prev, ch):
            out.append(" ")
        out.append(ch)
        prev = ch
    return prev


def decode(text: str) -> str:
    """Inverse of :func:`encode` outside markup (for checks)."""
    out = []
    pos = 0
    for m in TOKEN.finditer(text):
        out.append(text[pos:m.start()].replace(" ", "").replace(" ", " "))
        out.append(m.group(0))
        pos = m.end()
    out.append(text[pos:].replace(" ", "").replace(" ", " "))
    return "".join(out)
