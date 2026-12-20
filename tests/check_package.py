"""Offline check of a built package against the catalogs.

    python tests/check_package.py [build/package]
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import json  # noqa: E402

from sudeki_loc import catalog, wrap  # noqa: E402
from sudeki_loc import game as G  # noqa: E402
from sudeki_loc.baf import Baf  # noqa: E402
from sudeki_loc.font import Pdo  # noqa: E402
from sudeki_loc.sqx import Sqx  # noqa: E402
from sudeki_loc.texts import Credits, LayoutFile, SpeechFile, StringBank, UiStrings, UiTable  # noqa: E402


def main() -> int:
    pkg = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "build" / "package"
    mod = pkg / "SudekiFix" / "mods" / "zh-CN"
    b = Baf.parse((mod / "Fonts.baf").read_bytes())
    sf = SpeechFile.parse((mod / "sound" / "Speech" / "speech.1.sf").read_bytes())
    got = {f"ui:{i:03d}": s for i, s in enumerate(UiStrings.parse(b.get("UIStringDataENG.mao")).strings)}
    got.update({f"str:{g}:{s}": t for g, s, t in StringBank.parse(b.get("Strings.1.dat")).items()})
    got.update({f"sp:{k}:{i}": t for k, i, t in sf.items()})
    got.update({f"tab:{k}": row[0] for _f, k, row in UiTable.parse(b.get(G.UI_TABLE)).items})
    for m in G.LAYOUTS:
        layout = LayoutFile(b.get(G.layout_name(m)))
        got.update({f"ly:{m}:{o:x}": t for o, t in layout.slots.items()})
    got.update({f"cr:{i:03d}": t for i, t in enumerate(Credits(b.get(G.CREDITS)).lines)})
    plugin = (mod / "zhcn.dll").read_bytes()
    bad = n = shipped = 0
    for name in catalog.NAMES:
        for e in catalog.load(ROOT / "locales" / "zh-CN" / "catalogs" / f"{name}.json")["strings"]:
            n += 1
            if name == "exe":  # compiled into the plugin
                shipped += 1
                got[e["id"]] = wrap.encode(e["target"])
                if (got[e["id"]] + "\0").encode("utf-16-le") not in plugin:
                    bad += 1
                    print("MISMATCH", e["id"])
                continue
            g = got.get(e["id"])
            if e["disposition"] == "translated":
                shipped += 1
                ok = g is not None and wrap.decode(g) == e["target"] and g == wrap.encode(e["target"])
            else:
                ok = g == (wrap.encode(e["source"]) if name in ("table", "layouts", "credits") else e["source"])
            if not ok:
                bad += 1
                print("MISMATCH", e["id"])
    menu = json.loads((ROOT / "locales" / "zh-CN" / "sudekifix-menu.json").read_text(encoding="utf-8"))
    raw = (mod / "sudekifix_lang.ini").read_bytes()
    lines = raw[2:].decode("utf-16-le").splitlines()
    ini = dict(line.split("=", 1) for line in lines[1:])
    if raw[:2] != b"\xff\xfe" or lines[0] != "[Menu]" or {k: v if k.startswith(("Quit.", "Quick.", "Font")) else wrap.decode(v) for k, v in ini.items()} != menu:
        bad += 1
        print("MISMATCH sudekifix_lang.ini")
    if max(map(len, ini.values())) > 255:  # SudekiFix reads 255 characters
        bad += 1
        print("TOO LONG sudekifix_lang.ini")
    got.update({f"menu:{k}": v for k, v in ini.items()})
    # The longest stock text has 507 characters; stay below 512 in case the
    # engine copies texts through a buffer of that size.
    for k, t in got.items():
        if k.startswith(("ui:", "str:", "tab:", "ly:")) and len(t) > 507:
            bad += 1
            print(f"TOO LONG {k} {len(t)}")
    images = json.loads((ROOT / "locales" / "zh-CN" / "images.json").read_text(encoding="utf-8"))
    for name in images:
        if not b.has(name) or Sqx(b.get(name)).mips < 1:
            bad += 1
            print("MISSING", name)
    for p in (ROOT / "locales" / "zh-CN" / "subtitles").glob("*.srt"):
        q = mod / "subtitles" / p.name
        if not q.exists() or q.read_bytes() != p.read_bytes():
            bad += 1
            print("MISMATCH", p.name)
    missing = {}
    for font in ("VERDANA_16", "VERDANA_18"):
        have = {g.char for g in Pdo.parse(b.get(f"{font}.PDO")).glyphs}
        need = set()
        for t in got.values():
            need.update(wrap.TOKEN.sub("", t))
        # VERDANA_18 ships without "?" (U+003F) in the original game
        known = {"?"} if font == "VERDANA_18" else set()
        miss = sorted(c for c in need if ord(c) not in have and c not in known)
        if miss:
            missing[font] = "".join(miss)
    print(f"entries {n}, shipped translations {shipped}, images {len(images)}, mismatches {bad}")
    print(f"glyphs missing: {missing or 'none'}")
    return 1 if bad or missing else 0


if __name__ == "__main__":
    sys.exit(main())
