"""Chinese lettering for the textures that contain text, and button icons
sized for running text.

``locales/zh-CN/images.json`` lists each texture with its text, style and
position. The images are drawn from the original texture of the user's own
install at build time; no artwork is stored in the repository.
"""
from __future__ import annotations

from typing import Callable

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .sqx import PALETTE, Sqx

SS = 4  # supersampling


def _mask(shape, font: str, item: dict, grow: float = 0.0) -> np.ndarray:
    """Coverage (0..1) of the text, outlined by ``grow`` pixels."""
    h, w = shape
    im = Image.new("L", (w * SS, h * SS), 0)
    d = ImageDraw.Draw(im)
    for part in item["parts"]:
        f = ImageFont.truetype(font, int(part["size"] * SS))
        gap = part.get("spacing", 0) * SS
        widths = [f.getlength(c) for c in part["text"]]
        x = part["x"] * SS
        if part.get("anchor", "center") == "center":
            x -= (sum(widths) + gap * (len(widths) - 1)) / 2
        for c, cw in zip(part["text"], widths):
            d.text((x, part["y"] * SS), c, font=f, fill=255, anchor="lm", stroke_width=max(0, round((item.get("weight", 0) + grow) * SS)))
            x += cw + gap
    return np.asarray(im.resize((w, h), Image.BOX), np.float64) / 255.0


def _blur(a: np.ndarray, sigma: float) -> np.ndarray:
    n = int(np.ceil(3 * sigma))
    k = np.exp(-0.5 * (np.arange(-n, n + 1) / sigma) ** 2)
    k /= k.sum()
    for axis in (0, 1):
        a = sum(w * np.roll(a, i - n, axis) for i, w in enumerate(k))
    return a


def _rgba(rgb, alpha) -> np.ndarray:
    out = np.zeros((*alpha.shape, 4))
    out[:, :, :3] = rgb
    out[:, :, 3] = alpha * 255.0
    return np.clip(np.rint(out), 0, 255).astype(np.uint8)


def _over(base: np.ndarray, rgb, a: np.ndarray) -> np.ndarray:
    a = np.clip(a, 0, 1)[:, :, None]
    return base * (1 - a) + np.asarray(rgb, np.float64) * a


def _grey(v: np.ndarray) -> np.ndarray:
    return np.repeat(v[:, :, None], 3, axis=2)


# ------------------------------------------------------------------ styles
def menu(tex: Sqx, font: str, item: dict, _load) -> np.ndarray:
    """White letters with a hard black outline (title menu)."""
    shape = (tex.height, tex.width)
    k = item.get("opacity", 1.0)  # the greyed-out variant is darker and half transparent
    return _rgba(_grey(255 * k * _mask(shape, font, item)), _mask(shape, font, item, 4) * k)


def glow(tex: Sqx, font: str, item: dict, _load) -> np.ndarray:
    """Plain letters on a soft dark halo."""
    shape = (tex.height, tex.width)
    m = _mask(shape, font, item)
    halo = np.clip(_blur(_mask(shape, font, item, 3), item.get("halo", 2.5)) * 1.1, 0, 1)
    colour = np.asarray(item.get("colour", [255, 255, 255]), np.float64)
    return _rgba(m[:, :, None] * colour, np.maximum(m, halo * 0.92))


def number(tex: Sqx, font: str, item: dict, _load) -> np.ndarray:
    """White letters with a grey rim and a thin dark edge (battle numbers)."""
    shape = (tex.height, tex.width)
    core, rim, edge = (_mask(shape, font, item, g) for g in (0, 0.6, 1.5))
    v = 115 * rim + 140 * core
    return _rgba(_grey(np.clip(v, 0, 255)), np.maximum(rim, edge * 0.8))


def banner(tex: Sqx, font: str, item: dict, load) -> np.ndarray:
    """Glowing letters on a parchment strip. The old name is covered with
    the mirrored parchment from both of its sides."""
    px = (load(item["plate"]) if "plate" in item else tex).pixels()
    x0, x1 = item["clear"]
    plate = px.astype(np.float64)
    xs = np.arange(x0, x1)
    t = np.clip((xs - x0) / (x1 - x0) * 3 - 1, 0, 1)[None, :, None]
    left = plate[:, _bounce(x0 - 1 - (xs - x0), 24, x0)]
    right = plate[:, _bounce(x1 + (x1 - 1 - xs), x1, tex.width - 24)]
    plate[:, x0:x1] = left * (1 - t) + right * t
    shape = px.shape[:2]
    rgb = plate[:, :, :3]
    rgb = _over(rgb, (214, 84, 20), _blur(_mask(shape, font, item, 5), 4) * 0.95)
    rgb = _over(rgb, (30, 6, 2), _blur(_mask(shape, font, item, 2.2), 0.8))
    part = item["parts"][0]
    k = np.clip((np.arange(shape[0]) - (part["y"] - part["size"] * 0.42)) / (part["size"] * 0.84), 0, 1)[:, None, None]
    fill = np.array([255.0, 84, 22]) * (1 - k) + np.array([255.0, 222, 150]) * k
    rgb = _over(rgb, np.broadcast_to(fill, rgb.shape), _mask(shape, font, item))
    # the strip's own edge and shadow stay as they are
    a = plate[:, :, 3]
    return np.clip(np.rint(np.dstack([rgb, a])), 0, 255).astype(np.uint8)


def _bounce(i: np.ndarray, lo: int, hi: int) -> np.ndarray:
    """Reflect indices into [lo, hi)."""
    n = hi - lo
    i = np.mod(i - lo, 2 * n)
    return lo + np.where(i < n, i, 2 * n - 1 - i)


def portrait(tex: Sqx, font: str, item: dict, load) -> np.ndarray:
    """Name at the lower left of a start-up portrait. The old name is bright
    on a black band, so it is replaced by its darker surroundings."""
    px = tex.pixels().astype(np.float64)
    x0, y0, x1, y1 = item["clear"]
    rgb = px[:, :, :3]
    if "plate" in item:  # language variant with the name elsewhere
        rgb[y0:y1, x0:x1] = load(item["plate"]).pixels()[y0:y1, x0:x1, :3]
    else:
        line = range(*item["line"])
        bright = np.zeros(px.shape[:2], bool)
        bright[y0:y1, x0:x1] = rgb[y0:y1, x0:x1].min(axis=2) > item["threshold"]
        grown = np.asarray(Image.fromarray(bright).convert("L").filter(ImageFilter.MaxFilter(9))) > 0
        for y in range(y0, y1):
            keep = [x for x in range(x0 - 8, x1 + 8) if not grown[y, x] and x not in line]
            for x in np.nonzero(grown[y])[0]:
                if x not in line:
                    rgb[y, x] = [np.interp(x, keep, rgb[y, keep, c]) for c in range(3)]
        for x in line:  # frame edge, runs vertically
            keep = [y for y in range(y0 - 8, y1 + 8) if not grown[y, x]]
            for y in np.nonzero(grown[:, x])[0]:
                rgb[y, x] = [np.interp(y, keep, rgb[keep, x, c]) for c in range(3)]
    shape = px.shape[:2]
    rgb = _over(rgb, (0, 0, 0), _blur(_mask(shape, font, item, 2), 2.0) * 0.8)
    rgb = _over(rgb, (178, 178, 178), _mask(shape, font, item))
    return _rgba(rgb, px[:, :, 3] / 255.0)


def steel(tex: Sqx, font: str, item: dict, load) -> np.ndarray:
    """Bevelled metal letters over the red streak of the game-over screen.
    The ornament is recovered from the other language variants."""
    base = tex.pixels()[:, :, :3].astype(np.float64)
    ref = base.sum(2)
    y0 = item["align_below"]
    stack = [base]
    for name in item["plates"]:
        other = load(name).pixels()[:, :, :3].astype(np.float64)
        s = other.sum(2)
        shifts = range(-24, 25)
        best = min(shifts, key=lambda k: np.abs(np.roll(s, k, 1)[y0:] - ref[y0:]).sum())
        stack.append(np.roll(other, best, 1))
    cx0, cy0, cx1, cy1 = item["clear"]
    layers = np.stack(stack)[:, cy0:cy1, cx0:cx1]
    # the letters are the only bright neutral pixels: take the second darkest
    order = np.argsort(layers.sum(3), axis=0)[1]
    rgb = base.copy()
    rgb[cy0:cy1, cx0:cx1] = np.take_along_axis(layers, order[None, :, :, None], axis=0)[0]
    # traces of the old words remain in the streak; outside the ornament only
    # its red is kept, smeared along the row
    ox0, ox1 = item["ornament"]
    red = rgb[cy0:cy1, cx0:cx1, 0]
    n = np.arange(-45, 46)
    k = np.exp(-0.5 * (n / 15.0) ** 2)
    red = sum(w * np.roll(red, i, 1) for i, w in zip(n, k / k.sum()))
    side = np.ones(cx1 - cx0)
    side[ox0 - cx0:ox1 - cx0] = 0
    side = np.clip(np.convolve(side, np.ones(17) / 17, "same"), 0, 1)[None, :, None]
    side[:, :9] = side[:, -9:] = 1
    streak = np.clip(red - 10, 0, None)[:, :, None] * np.array([1.0, 0.05, 0.04]) + 2
    rgb[cy0:cy1, cx0:cx1] = rgb[cy0:cy1, cx0:cx1] * (1 - side) + streak * side
    shape = ref.shape
    m = _mask(shape, font, item)
    rgb = _over(rgb, (120, 8, 4), _blur(_mask(shape, font, item, 8), 7) * 0.75)
    rgb = _over(rgb, (0, 0, 0), _blur(_mask(shape, font, item, 2.5), 1.6))
    height = _blur(m, 1.6)
    gy, gx = np.gradient(height)
    light = np.clip(0.60 - (gx + gy) * 2.1, 0.12, 1.0)
    metal = light[:, :, None] * np.array([232.0, 228, 230])
    return _rgba(_over(rgb, metal, m), np.ones(shape))


def _membrane(a: np.ndarray) -> np.ndarray:
    """Smooth surface through the border of the patch."""
    h, w = a.shape[:2]
    y, x = np.mgrid[0:1:h * 1j, 0:1:w * 1j][:, :, :, None]
    out = (a[:, :1] * (1 - x) + a[:, -1:] * x + a[:1] * (1 - y) + a[-1:] * y) / 2
    for _ in range(600):
        out[1:-1, 1:-1] = (out[:-2, 1:-1] + out[2:, 1:-1] + out[1:-1, :-2] + out[1:-1, 2:]) / 4
        out[0], out[-1], out[:, 0], out[:, -1] = a[0], a[-1], a[:, 0], a[:, -1]
    return out


def chart(tex: Sqx, font: str, item: dict, _load) -> np.ndarray:
    """Labels on a drawn map. ``patches`` covers old labels with the surface
    around them, plus the grain found at an offset if one is given; ``erase`` empties
    transparent areas."""
    px = tex.pixels().astype(np.float64)
    src = px.copy()
    for x0, y0, x1, y1, *offset in item.get("patches", []):
        px[y0:y1, x0:x1] = _membrane(src[y0:y1, x0:x1])
        if offset:
            dx, dy = offset
            grain = src[y0 + dy:y1 + dy, x0 + dx:x1 + dx]
            px[y0:y1, x0:x1] += grain - _membrane(grain)
    for x0, y0, x1, y1 in item.get("erase", []):
        px[y0:y1, x0:x1] = 0
    rgb, alpha = np.clip(px[:, :, :3], 0, 255), px[:, :, 3] / 255.0
    shape = alpha.shape
    for part in item["parts"]:
        one = {**item, "parts": [part]}
        edge = np.clip(_blur(_mask(shape, font, one, item["edge"]), item.get("soft", 0.4)) * 1.15, 0, 1)
        m = _mask(shape, font, one)
        under = np.maximum(alpha, edge)
        k = np.where(under > 0, edge / np.maximum(under, 1e-6), 0)
        rgb = _over(_over(rgb, item["edge_colour"], k), part.get("colour", item["colour"]), m)
        alpha = np.maximum(under, m)
    return _rgba(rgb, alpha)


def icon(tex: Sqx, _font: str, item: dict, load) -> np.ndarray:
    """A button picture from another texture, scaled so that its longer side
    has ``size`` pixels and centred. Text draws icons at texture size, so the
    64x64 button textures do not fit into a line."""
    src = load(item["from"]).pixels().astype(np.float64)
    src[:, :, :3] *= src[:, :, 3:] / 255.0
    ys, xs = np.nonzero(src[:, :, 3] > 8)
    src = src[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    k = item["size"] / max(src.shape[:2])
    w, h = round(src.shape[1] * k), round(src.shape[0] * k)
    small = np.stack([np.asarray(Image.fromarray(src[:, :, c].astype(np.float32)).resize((w, h), Image.LANCZOS)) for c in range(4)], axis=2)
    a = np.clip(small[:, :, 3:], 0, 255)
    rgb = np.divide(small[:, :, :3] * 255.0, a, out=np.zeros_like(small[:, :, :3]), where=a > 0)
    out = np.zeros((tex.height, tex.width, 4), np.uint8)
    y, x = (tex.height - h) // 2, (tex.width - w) // 2
    out[y:y + h, x:x + w] = np.clip(np.rint(np.concatenate([rgb, a], axis=2)), 0, 255)
    out[out[:, :, 3] == 0] = 0
    if tex.format == PALETTE:
        colours = np.unique(out.reshape(-1, 4), axis=0)
        if len(colours) > 256:
            im = Image.fromarray(out, "RGBA").quantize(255, Image.Quantize.FASTOCTREE).convert("RGBA")
            colours = np.unique(np.concatenate([np.asarray(im).reshape(-1, 4), np.zeros((1, 4), np.uint8)]), axis=0)
        tex.set_palette(colours)
    return out


STYLES: dict[str, Callable] = {f.__name__: f for f in (menu, glow, number, banner, portrait, steel, chart, icon)}


def draw(data: bytes, font: str, item: dict, load: Callable[[str], Sqx]) -> bytes:
    tex = Sqx(data)
    tex.replace(STYLES[item["style"]](tex, font, item, load))
    return tex.build()
