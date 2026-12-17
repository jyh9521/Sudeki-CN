"""Sudeki raster fonts (``<NAME>.PDO`` + ``<NAME>-0.TGA``) and CJK atlas builder.

PDO (type 1, TrueType-derived raster font):

* 0x00 u32 type (1), 0x04 0x48-byte LOGFONT-like block (height, weight, face),
  0x3c..0x47 line metrics, 0x48 u16, 0x4a u16 (unused by lookup),
  0x4c u16 glyph count, 0x4e u16 kerning count, 0x50 u8 page count + 3 bytes.
* 0x54 kerning pairs ``(u16 left, u16 right, s16 adjust)``.
* glyphs, 14 bytes: ``u16 char, u8 page, u8 pad, u16 x, u16 y, u8 w, u8 h,
  s8 a, s8 b, u8 c, s8 d``.

The atlas is twice the display size: the engine halves w, h, a, b, c, d on
load and samples a ``2*(w//2) x 2*(h//2)`` rectangle at (x, y). Advance at
atlas scale is ``w + b + d`` (matches Verdana's hmtx for 276 of 311 glyphs);
``c`` is always ``w + 2``. Only page 0 is drawn (VA 0x5f7530 skips other
pages), so every glyph must sit on one texture.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, replace

from PIL import Image, ImageDraw, ImageFilter, ImageFont

GLYPH = struct.Struct("<HBBHHBBbbBb")


@dataclass(frozen=True)
class Glyph:
    char: int
    page: int
    pad: int
    x: int
    y: int
    w: int
    h: int
    a: int
    b: int
    c: int
    d: int


@dataclass
class Pdo:
    head: bytes  # 0x00..0x4b
    kerning: bytes
    glyphs: list[Glyph]
    tail4: bytes  # 0x50..0x53

    @classmethod
    def parse(cls, b: bytes) -> "Pdo":
        ng, nk = struct.unpack_from("<HH", b, 0x4C)
        k0 = 0x54
        g0 = k0 + 6 * nk
        glyphs = [Glyph(*GLYPH.unpack_from(b, g0 + 14 * i)) for i in range(ng)]
        if g0 + 14 * ng != len(b):
            raise ValueError("unexpected PDO size")
        return cls(b[:0x4C], b[k0:g0], glyphs, b[0x50:0x54])

    def build(self) -> bytes:
        out = bytearray(self.head)
        out += struct.pack("<HH", len(self.glyphs), len(self.kerning) // 6)
        out += self.tail4
        out += self.kerning
        for g in self.glyphs:
            out += GLYPH.pack(g.char, g.page, g.pad, g.x, g.y, g.w, g.h, g.a, g.b, g.c, g.d)
        return bytes(out)


# --------------------------------------------------------------------- TGA
def read_tga(b: bytes) -> tuple[Image.Image, int]:
    idlen, cmap, itype = b[0], b[1], b[2]
    w, h, bpp, desc = struct.unpack_from("<HHBB", b, 12)
    if itype != 2 or cmap or bpp != 32:
        raise ValueError("only uncompressed 32-bit TGA supported")
    o = 18 + idlen
    im = Image.frombytes("RGBA", (w, h), b[o:o + w * h * 4], "raw", "BGRA")
    if not desc & 0x20:
        im = im.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    return im, desc


def write_tga(im: Image.Image, desc: int) -> bytes:
    im = im.convert("RGBA")
    if not desc & 0x20:
        im = im.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    head = struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, im.width, im.height, 32, desc)
    footer = struct.pack("<II", 0, 0) + b"TRUEVISION-XFILE.\0"
    return head + im.tobytes("raw", "BGRA") + footer


# ---------------------------------------------------------------- builder
@dataclass(frozen=True)
class CjkStyle:
    em: int  # CJK em size at atlas scale, even
    baseline: int  # baseline row inside the cell
    cell: int  # cell height (glyph h)


SUPERSAMPLE = 4
FILL = 234
OUTLINE = 32


def render_cjk(font: ImageFont.FreeTypeFont, ch: str, st: CjkStyle) -> Image.Image:
    """Render one glyph in the original look: light fill, 1px dark outline,
    binary alpha (the shipped atlases use only alpha 0/255)."""
    w = st.em + 2
    scale = SUPERSAMPLE
    big = Image.new("L", (w * scale, st.cell * scale), 0)
    ImageDraw.Draw(big).text((scale, st.baseline * scale), ch, font=font, fill=255, anchor="ls")
    cov = big.resize((w, st.cell), Image.Resampling.BOX)
    solid = cov.point(lambda v: 255 if v >= 90 else 0)
    ring = solid.filter(ImageFilter.MaxFilter(3))
    tone = cov.point(lambda v: OUTLINE + (FILL - OUTLINE) * min(v, 200) // 200)
    rgb = Image.merge("RGB", (tone, tone, tone))
    out = Image.new("RGBA", (w, st.cell), (0, 0, 0, 0))
    out.paste(Image.new("RGBA", (w, st.cell), (OUTLINE, OUTLINE, OUTLINE, 255)), mask=ring)
    out.paste(rgb, mask=solid)
    return out


def is_wide(ch: str) -> bool:
    o = ord(ch)
    return (
        0x2E80 <= o <= 0x9FFF
        or 0xF900 <= o <= 0xFAFF
        or 0xFF00 <= o <= 0xFF60
        or 0x3000 <= o <= 0x303F
        or o in (0x2014, 0x2026, 0x201C, 0x201D, 0x2018, 0x2019, 0x00B7)
    )


def build_font(
    pdo: Pdo,
    atlas: Image.Image,
    chars: set[str],
    font_path: str,
    st: CjkStyle,
    size: tuple[int, int] = (2048, 2048),
    zero_space: bool = True,
) -> tuple[Pdo, Image.Image, dict]:
    """Return a new single-page font with the original Latin glyphs plus
    ``chars`` rendered from ``font_path``.

    With ``zero_space`` the U+0020 glyph gets zero advance so the engine's
    space-only line breaker can wrap CJK text at inserted spaces; U+00A0
    takes the original space metrics for visible spaces.
    """
    face = ImageFont.truetype(font_path, st.em * SUPERSAMPLE)
    have = {g.char for g in pdo.glyphs}
    new_chars = sorted(c for c in chars if ord(c) not in have and ord(c) > 0x20)
    cells: list[tuple[Glyph, Image.Image]] = []
    space = next(g for g in pdo.glyphs if g.char == 0x20)
    for g in pdo.glyphs:
        img = atlas.crop((g.x, g.y, g.x + g.w, g.y + g.h))
        if g.char == 0x20 and zero_space:
            cells.append((replace(g, w=0, b=0, c=2, d=0), Image.new("RGBA", (2, 2))))
            continue
        cells.append((g, img))
    if zero_space and 0xA0 not in have:
        cells.append((replace(space, char=0xA0), atlas.crop((space.x, space.y, space.x + space.w, space.y + space.h))))
    missing = []
    for ch in new_chars:
        if not is_wide(ch):
            missing.append(ch)
            continue
        img = render_cjk(face, ch, st)
        w = img.width
        cells.append((Glyph(ord(ch), 0, 0, 0, 0, w, st.cell, 0, 0, w + 2, st.em - w), img))
    # row packer
    W, H = size
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    x = y = 2
    row_h = 0
    placed = []
    for g, img in cells:
        gw, gh = max(img.width, 1), max(img.height, 1)
        if x + gw + 2 > W:
            x, y = 2, y + row_h + 2
            row_h = 0
        if y + gh + 2 > H:
            raise ValueError(f"atlas {W}x{H} full after {len(placed)} glyphs")
        out.paste(img, (x, y))
        placed.append(replace(g, x=x, y=y, page=0))
        x += gw + 2
        row_h = max(row_h, gh)
    placed.sort(key=lambda g: g.char)
    info = {"glyphs": len(placed), "added": len(new_chars) - len(missing), "unsupported": missing, "used_height": y + row_h}
    return Pdo(pdo.head, pdo.kerning, placed, pdo.tail4), out, info
