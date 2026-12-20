"""Reader and in-place writer for ``.SQX`` textures.

Pixels of all mip levels come first, largest level first. Format 0x0B adds a
palette of 256 BGRA entries. The file is padded to 0x800 and its last dword is
the texture format word: bits 8-15 format, 16-19 mip levels, 20-23 and 24-27
log2 of width and height. Rows are linear.
"""
from __future__ import annotations

import struct

import numpy as np

PALETTE = 0x0B
BGRA = 0x06


class Sqx:
    def __init__(self, data: bytes):
        self.data = bytearray(data)
        (word,) = struct.unpack("<I", data[-4:])
        self.format = word >> 8 & 0xFF
        self.mips = word >> 16 & 15
        self.width = 1 << (word >> 20 & 15)
        self.height = 1 << (word >> 24 & 15)
        if self.format not in (PALETTE, BGRA):
            raise ValueError(f"texture format {self.format:#x} is not supported")
        self.bpp = 1 if self.format == PALETTE else 4
        self.levels = []  # (offset, width, height)
        o = 0
        for i in range(self.mips):
            w, h = max(1, self.width >> i), max(1, self.height >> i)
            self.levels.append((o, w, h))
            o += w * h * self.bpp
        self.palette_offset = o
        if o + (1024 if self.format == PALETTE else 0) + 4 > len(data):
            raise ValueError("texture data is too short")

    def _palette(self) -> np.ndarray:
        p = np.frombuffer(bytes(self.data[self.palette_offset:self.palette_offset + 1024]), np.uint8)
        return p.reshape(256, 4)[:, [2, 1, 0, 3]]

    def pixels(self, level: int = 0) -> np.ndarray:
        """RGBA array (height, width, 4)."""
        o, w, h = self.levels[level]
        raw = np.frombuffer(bytes(self.data[o:o + w * h * self.bpp]), np.uint8)
        if self.format == PALETTE:
            return self._palette()[raw].reshape(h, w, 4)
        return raw.reshape(h, w, 4)[:, :, [2, 1, 0, 3]]

    def _store(self, level: int, rgba: np.ndarray) -> None:
        o, w, h = self.levels[level]
        if self.format == BGRA:
            self.data[o:o + w * h * 4] = rgba[:, :, [2, 1, 0, 3]].tobytes()
            return
        raw = np.frombuffer(bytes(self.data[o:o + w * h]), np.uint8).reshape(h, w).copy()
        changed = (self.pixels(level) != rgba).any(axis=2)
        if changed.any():
            pal = self._palette().astype(np.int32)
            px = rgba[changed].astype(np.int32)
            # colour counts as far as the pixel is visible
            a = px[:, None, 3:] / 255.0
            d = ((px[:, None, :3] * a - pal[None, :, :3] * (pal[None, :, 3:] / 255.0)) ** 2).sum(2)
            d += 3 * (px[:, None, 3] - pal[None, :, 3]) ** 2
            raw[changed] = d.argmin(1)
        self.data[o:o + w * h] = raw.tobytes()

    def replace(self, rgba: np.ndarray) -> None:
        """Store a new image and rebuild every mip level. The palette stays;
        unchanged pixels of a palette texture keep their index."""
        if rgba.shape != (self.height, self.width, 4):
            raise ValueError(f"image is {rgba.shape}, texture is {self.width}x{self.height}")
        self._store(0, rgba)
        level = rgba.astype(np.float64)
        level[:, :, :3] *= level[:, :, 3:] / 255.0
        for i in range(1, self.mips):
            h, w = level.shape[:2]
            level = level.reshape(h // 2, 2, w // 2, 2, 4).mean(axis=(1, 3))
            a = level[:, :, 3:]
            colour = np.divide(level[:, :, :3] * 255.0, a, out=np.zeros_like(level[:, :, :3]), where=a > 0)
            self._store(i, np.clip(np.rint(np.concatenate([colour, a], axis=2)), 0, 255).astype(np.uint8))

    def set_palette(self, colours: np.ndarray) -> None:
        """Replace the palette with up to 256 RGBA colours. Stored pixels keep
        their index, so a full ``replace`` has to follow."""
        pal = np.zeros((256, 4), np.uint8)
        pal[:len(colours)] = colours[:, [2, 1, 0, 3]]
        self.data[self.palette_offset:self.palette_offset + 1024] = pal.tobytes()

    def build(self) -> bytes:
        return bytes(self.data)
