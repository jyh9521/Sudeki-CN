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

import math
import struct
from dataclasses import dataclass, replace

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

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
# Texels per PDO unit. The engine samples a 2*(w//2) x 2*(h//2) rectangle, so
# stock fonts have one texel per unit. The mod's plugin (plugin/zhcn.cpp)
# doubles that rectangle, which lets the atlas hold twice the detail while
# w, h and the bearings, and therefore the layout, keep their meaning.
DENSITY = 2
GRID = 2 * DENSITY  # the engine halves the units, so boxes are even-sized
SUPERSAMPLE = 4
GAP = 1  # texels between atlas boxes
OUTLINE_RGB = (26, 22, 30)
SAMPLE = (
    "塔尔：公主，哈斯基利亚的光明水晶正在衰弱。",
    "“泰苏在上！”布琪握紧利爪，“跟我来……”——",
    "灵魂一击\u00a0技能攻击\u00a0120\u00a0HP\u00a0340/SP\u00a095\u00a0Lv.12",
    "万灵药：恢复全部生命值，并解除中毒、诅咒与缓慢。",
    "Windows\u00a0Guten\u00a0Tag\u00a0SPACE\u00a0LCTRL\u00a01920x1080\u00a0Mk.XIV",
)


@dataclass(frozen=True)
class FontStyle:
    em: int  # em size in PDO units, even
    baseline: int  # baseline row inside the cell
    cell: int  # cell height (glyph h of the stock font)
    outline: float = 2.0  # outline width in texels
    embolden: float = 0.3  # extra stroke weight in texels
    side: float = 0.05  # side bearing of proportional Latin letters, in em
    fill_top: int = 255
    fill_bottom: int = 222


def is_wide(ch: str) -> bool:
    o = ord(ch)
    return (
        0x2E80 <= o <= 0x9FFF
        or 0xF900 <= o <= 0xFAFF
        or 0xFF00 <= o <= 0xFF60
        or 0x3000 <= o <= 0x303F
        or o in (0x2014, 0x2026, 0x201C, 0x201D, 0x2018, 0x2019, 0x00B7)
    )


def _even(v: float) -> int:
    return 2 * round(v / 2)


def render(face: ImageFont.FreeTypeFont, ch: str, st: FontStyle) -> tuple[Glyph, Image.Image]:
    """Render one character: light fill with a slight vertical gradient and a
    soft dark outline, smooth alpha. Boxes are trimmed to the ink; the bottom
    edge stays on the cell bottom because the engine aligns glyphs there."""
    S = SUPERSAMPLE
    em = st.em * DENSITY * S
    adv = face.getlength(ch)
    # getbbox() of the font spans the whole advance; measure the ink instead
    probe = Image.new("L", (2 * em, 2 * em), 0)
    ImageDraw.Draw(probe).text((em // 2, em * 3 // 2), ch, font=face, fill=255, anchor="ls")
    ink_box = probe.getbbox()
    if ink_box is None:
        units = _even(adv / S / DENSITY)
        return Glyph(ord(ch), 0, 0, 0, 0, 2, 2, 0, 0, 4, units - 2), Image.new("RGBA", (GRID, GRID))
    l, r = ink_box[0] - em // 2, ink_box[2] - em // 2
    t, b = ink_box[1] - em * 3 // 2, ink_box[3] - em * 3 // 2
    shift = 0.0
    if not is_wide(ch) and not ch.isdigit():  # the font's Latin is monospaced
        side = st.side * em
        shift = side - l
        adv = (r - l) + 2 * side
    margin = st.outline + 0.5
    x0 = math.floor(((l + shift) / S - margin) / GRID) * GRID
    x1 = math.ceil(((r + shift) / S + margin) / GRID) * GRID
    bottom = (st.cell - st.baseline) * DENSITY
    # A few symbols and stacked accents do not fit the stock cell: nudge them.
    up = max(b / S + margin - bottom, 0.0)
    y0 = bottom - math.ceil((bottom - (t / S - up - margin)) / GRID) * GRID
    top_limit = bottom - st.cell * DENSITY
    if y0 < top_limit:
        if is_wide(ch):
            raise ValueError(f"{ch!r} does not fit the cell")
        y0 = top_limit
    w, h = x1 - x0, bottom - y0
    big = (w * S, h * S)
    org = (shift - x0 * S, (-y0 - up) * S)

    def mask(stroke: float) -> Image.Image:
        m = Image.new("L", big, 0)
        ImageDraw.Draw(m).text(org, ch, font=face, fill=255, anchor="ls", stroke_width=stroke)
        return m

    ink = mask(st.embolden * S).resize((w, h), Image.Resampling.BOX)
    ring = mask(st.outline * S).filter(ImageFilter.GaussianBlur(S * 0.5)).resize((w, h), Image.Resampling.BOX)
    grad = Image.new("L", (1, h))
    top, base = -0.88 * st.em * DENSITY, 0.12 * st.em * DENSITY
    for y in range(h):
        k = min(max((y0 + y - top) / (base - top), 0.0), 1.0)
        grad.putpixel((0, y), round(st.fill_top + (st.fill_bottom - st.fill_top) * k))
    grad = grad.resize((w, h))
    out = Image.new("RGB", (w, h), OUTLINE_RGB)
    out.paste(Image.merge("RGB", (grad, grad, grad)), mask=ink)
    out.putalpha(ImageChops.lighter(ink, ring))
    bu, wu = x0 // DENSITY, w // DENSITY
    total = _even(adv / S / DENSITY)
    return Glyph(ord(ch), 0, 0, 0, 0, wu, h // DENSITY, 0, bu, wu + 2, total - wu - bu), out


def build_font(
    pdo: Pdo, atlas: Image.Image, chars: set[str], font_path: str, st: FontStyle, size: tuple[int, int]
) -> tuple[Pdo, Image.Image, dict]:
    """Return a new single-page font: the stock Latin letters and
    punctuation plus ``chars``, all drawn from ``font_path``. Stock glyphs the font lacks are enlarged.

    U+0020 gets zero advance so the engine's space-only line breaker can wrap
    CJK text at inserted spaces; U+00A0 is the visible space.
    """
    from fontTools.ttLib import TTFont

    face = ImageFont.truetype(font_path, st.em * DENSITY * SUPERSAMPLE)
    cmap = TTFont(font_path, lazy=True).getBestCmap()
    stock = {g.char: g for g in pdo.glyphs}
    # Greek, Cyrillic and mathematical signs of the stock font are not used.
    latin = {o for o in stock if o < 0x180 or 0x2000 <= o < 0x2200}
    wanted = latin | {ord(c) for c in chars if ord(c) > 0x20} | {0x20, 0xA0}
    cells: list[tuple[Glyph, Image.Image]] = []
    missing, kept = [], []
    for o in sorted(wanted):
        if o == 0x20:
            cells.append((Glyph(0x20, 0, 0, 0, 0, 2, 2, 0, 0, 4, -2), Image.new("RGBA", (GRID, GRID))))
        elif o == 0xA0:
            units = _even(st.em * 0.3)
            cells.append((Glyph(0xA0, 0, 0, 0, 0, 2, 2, 0, 0, 4, units - 2), Image.new("RGBA", (GRID, GRID))))
        elif o in cmap:
            cells.append(render(face, chr(o), st))
        elif o in stock:
            g = stock[o]
            img = atlas.crop((g.x, g.y, g.x + g.w, g.y + g.h))
            cells.append((g, img.resize((max(g.w * DENSITY, 1), max(g.h * DENSITY, 1)), Image.Resampling.BICUBIC)))
            kept.append(chr(o))
        else:
            missing.append(chr(o))
    # shelf packer, tallest first
    W, H = size
    out = Image.new("RGBA", (W, H), (*OUTLINE_RGB, 0))
    x = y = GAP
    row_h = 0
    placed = []
    for g, img in sorted(cells, key=lambda c: (-c[1].height, c[0].char)):
        if x + img.width + GAP > W:
            x, y = GAP, y + row_h + GAP
            row_h = 0
        if y + img.height + GAP > H:
            raise ValueError(f"atlas {W}x{H} full after {len(placed)} glyphs")
        out.paste(img, (x, y))
        placed.append(replace(g, x=x, y=y, page=0))
        x += img.width + GAP
        row_h = max(row_h, img.height)
    placed.sort(key=lambda g: g.char)
    info = {"glyphs": len(placed), "stock_kept": "".join(kept), "unsupported": missing, "used_height": y + row_h}
    # The stock kerning pairs belong to Verdana; keep the table, zero its values.
    kern = b"".join(pdo.kerning[i:i + 4] + b"\0\0" for i in range(0, len(pdo.kerning), 6))
    return Pdo(pdo.head, kern, placed, pdo.tail4), out, info


def preview_text(pdo: Pdo, atlas: Image.Image, lines: tuple[str, ...] = SAMPLE, scale: float = 4.5) -> Image.Image:
    """Lay text out with the engine's rules: units are halved, the pen moves by
    w + b + d, and the box is drawn at pen + b. 4.5 is a 2160-line screen."""
    glyphs = {g.char: g for g in pdo.glyphs}
    line = round(max(g.h for g in pdo.glyphs) // 2 * scale)
    im = Image.new("RGBA", (1600, line * len(lines) + 20), (64, 88, 124, 255))
    for n, text in enumerate(lines):
        pen, bottom = 12.0, 10 + line * (n + 1)
        for ch in text:
            g = glyphs[ord(ch)]
            w, h, b, d = g.w // 2, g.h // 2, int(g.b / 2), int(g.d / 2)
            if w and h:
                box = atlas.crop((g.x, g.y, g.x + w * GRID, g.y + h * GRID))
                box = box.resize((max(round(w * scale), 1), max(round(h * scale), 1)), Image.Resampling.BILINEAR)
                im.alpha_composite(box, (max(round(pen + b * scale), 0), bottom - box.height))
            pen += (w + b + d) * scale
    return im
