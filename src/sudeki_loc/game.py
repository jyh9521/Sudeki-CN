"""Locations of the English-slot resources in the GOG install."""
from __future__ import annotations

import hashlib
import mmap
from pathlib import Path

from .baf import Baf

FONTS_BAF = "Fonts.baf"
SOLDATA_BAF = "SOLData.baf"
SPEECH_EN = "sound/Speech/speech.1.sf"
STRINGS_EN = "Strings.1.dat"  # in Fonts.baf, which overrides SOLData.baf
UI_EN = "UIStringDataENG.mao"  # only in SOLData.baf
UI_TABLE = 0x80B93434  # keyed UI texts; newer copy in Fonts.baf, name unknown
CREDITS = "Credits.Lst"  # newer copy in Fonts.baf
LAYOUTS = (  # menu screens, only in SOLData.baf
    "AdvancementMenu",
    "ArmourMenu",
    "BattleResults",
    "MapMenu",
    "OptionsMenu",
    "QuickMenu",
    "QuitMenu",
    "WeaponMenu",
)
QUIT_PROMPT_RVA = 0x2CB19C  # UTF-16 text in SUDEKI.exe, replaced by the plugin
FONTS = ("VERDANA_16", "VERDANA_18")

INPUTS = (
    "SUDEKI.exe",
    FONTS_BAF,
    SOLDATA_BAF,
    "controller.baf",
    SPEECH_EN,
    "launcherdata/Eng/UserStrings.xml",
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


MANIFEST = Path(__file__).resolve().parents[2] / "docs" / "input-manifest.json"
# copies kept by the PoC 001 installer before it replaced the originals
BACKUP_DIRS = ("", "_sudeki_cn_backup")
_verified: dict[str, Path] = {}


def original(game: Path, rel: str) -> Path:
    """Path of the unmodified input ``rel``, checked against the manifest.

    The game folder may hold modified copies (an older test install), so a
    file whose hash differs is never used as a build input.
    """
    import json

    key = f"{game}|{rel}"
    if key in _verified:
        return _verified[key]
    want = {r["path"]: r["sha256"] for r in json.loads(MANIFEST.read_text(encoding="utf-8"))["files"]}
    if rel not in want:
        raise KeyError(f"{rel} is not in the input manifest")
    for sub in BACKUP_DIRS:
        p = game / sub / rel
        if p.is_file() and sha256_file(p) == want[rel]:
            _verified[key] = p
            return p
    raise SystemExit(f"no unmodified {rel} under {game}; repair the game in GOG Galaxy")


def layout_name(menu: str) -> str:
    return f"UIICONGROUP{menu}ENG.UIDATA"


def read_exe_text(game: Path, rva: int) -> str:
    """UTF-16 text in the .rdata section of SUDEKI.exe (file offset = RVA
    mapped through the section table)."""
    import struct

    b = original(game, "SUDEKI.exe").read_bytes()
    pe = struct.unpack_from("<I", b, 0x3C)[0]
    count, opt = struct.unpack_from("<H", b, pe + 6)[0], struct.unpack_from("<H", b, pe + 20)[0]
    for i in range(count):
        vsize, va, rsize, raw = struct.unpack_from("<4I", b, pe + 24 + opt + 40 * i + 8)
        if va <= rva < va + max(vsize, rsize):
            o = raw + rva - va
            end = o
            while b[end:end + 2] != b"\0\0":
                end += 2
            return b[o:end].decode("utf-16le")
    raise ValueError(f"rva {rva:#x} is outside the image")


def read_fonts_baf(game: Path) -> Baf:
    return Baf.parse(original(game, FONTS_BAF).read_bytes())


def read_soldata_entry(game: Path, name: str | int) -> bytes:
    """Read one entry from the 800 MB SOLData.baf without loading it all."""
    import struct

    from .baf import TAIL, name_hash

    want = name if isinstance(name, int) else name_hash(name)
    with open(original(game, SOLDATA_BAF), "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as d:
        foot = len(d) - TAIL
        _magic, isz, _n = struct.unpack_from("<4sII", d, foot)
        o = foot - isz
        for _bucket in range(256):
            (cnt,) = struct.unpack_from("<I", d, o)
            o += 4
            for _ in range(cnt):
                off, size, h = struct.unpack_from("<III", d, o)
                o += 12
                if h == want:
                    return bytes(d[off:off + size])
    raise KeyError(name)
