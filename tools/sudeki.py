#!/usr/bin/env python3
"""Sudeki zh-CN tools: manifest, extract, build.

    python tools/sudeki.py manifest --game "C:/Program Files/GOG Galaxy/Games/Sudeki"
    python tools/sudeki.py extract  --game ...
    python tools/sudeki.py build    --game ... [--out build/package]

The game directory is only read. Build output goes to build/ (ignored) as a
SudekiFix mod (SudekiFix/mods/zh-CN); original game files are not replaced.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sudeki_loc import catalog as cat  # noqa: E402
from sudeki_loc import game as G  # noqa: E402
from sudeki_loc import wrap  # noqa: E402
from sudeki_loc.font import CjkStyle, Pdo, build_font, read_tga, write_tga  # noqa: E402
from sudeki_loc.texts import SpeechFile, StringBank, UiStrings  # noqa: E402

CATALOGS = ROOT / "locales" / "zh-CN" / "catalogs"
MANIFEST = ROOT / "docs" / "input-manifest.json"
FONT_SPEC = ROOT / "locales" / "zh-CN" / "font.json"
MOD_DIR = "SudekiFix/mods/zh-CN"

GROUP_CONTEXT = {
    1: "Tutorial prompts, place names, journal and misc. text (mixed, roles to split)",
    37: "Weapons, relics and items: name / description / pickup message",
    38: "Quests: title / description",
    39: "Enchantment runes: name / description",
    40: "Advancements: name / description",
    41: "Monster compendium: names and descriptions",
    42: "Skills: name / description",
    43: "Spirit Strikes: name / description",
    44: "Map and area names",
    45: "Help tips",
}


def cmd_manifest(a) -> None:
    game = Path(a.game)
    rows = []
    for rel in G.INPUTS:
        p = game / rel
        rows.append({"path": rel, "size": p.stat().st_size, "sha256": G.sha256_file(p)})
    MANIFEST.write_text(json.dumps({"game": "Sudeki (GOG, English install)", "files": rows}, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {MANIFEST.relative_to(ROOT)} ({len(rows)} files)")


def _revision(game: Path) -> str:
    m = json.loads(MANIFEST.read_text(encoding="utf-8"))
    return "gog:" + ",".join(f"{r['path']}={r['sha256'][:12]}" for r in m["files"] if r["path"] in (G.FONTS_BAF, G.SOLDATA_BAF, G.SPEECH_EN))


def extract_all(game: Path) -> dict[str, list[dict]]:
    fonts = G.read_fonts_baf(game)
    out: dict[str, list[dict]] = {}
    ui = UiStrings.parse(G.read_soldata_entry(game, G.UI_EN))
    out["ui"] = [
        cat.entry(f"ui:{i:03d}", f"{G.SOLDATA_BAF}:{G.UI_EN}#{i}", "UI string (menus, prompts)", "other", s)
        for i, s in enumerate(ui.strings)
    ]
    sb = StringBank.parse(fonts.get(G.STRINGS_EN))
    out["strings"] = [
        cat.entry(
            f"str:{gid}:{sid}",
            f"{G.FONTS_BAF}:{G.STRINGS_EN}#{gid}/{sid}",
            GROUP_CONTEXT.get(gid, ""),
            "unknown" if gid == 1 else "other",
            text,
        )
        for gid, sid, text in sb.items()
    ]
    sf = SpeechFile.parse(G.original(game, G.SPEECH_EN).read_bytes())
    sp = []
    for bid, lines, _tail in sf.blocks:
        for i, s in enumerate(lines):
            ctx = "spoken line" if i == 0 else f"reply choice {i} of block {bid}"
            if i == 0 and len(lines) > 1:
                ctx = f"spoken line, followed by {len(lines) - 1} reply choices"
            sp.append(cat.entry(f"sp:{bid}:{i}", f"{G.SPEECH_EN}#{bid}/{i}", ctx, "dialogue", s))
    out["speech"] = sp
    return out


def cmd_extract(a) -> None:
    game = Path(a.game)
    rev = _revision(game)
    for name, fresh in extract_all(game).items():
        path = CATALOGS / f"{name}.json"
        merged, stats = cat.merge(fresh, cat.load(path))
        cat.save(path, rev, merged)
        print(f"{name}: {len(merged)} entries {stats}")


def cmd_import(a) -> None:
    """Fill targets from a JSON object {id: target}; marks them draft."""
    seed = json.loads(Path(a.file).read_text(encoding="utf-8"))
    left = dict(seed)
    for name in ("ui", "strings", "speech"):
        path = CATALOGS / f"{name}.json"
        c = cat.load(path)
        n = 0
        for e in c["strings"]:
            if e["id"] in left:
                t = left.pop(e["id"])
                e["target"] = t
                e["disposition"] = "translated"
                e["review"] = "draft"
                e["review_source_sha256"] = None
                n += 1
        cat.save(path, c["source_revision"], c["strings"])
        print(f"{name}: {n} targets")
    if left:
        raise SystemExit(f"unknown ids: {sorted(left)}")


def _encode(t: str) -> str:
    return wrap.encode(t)


def collect_chars(texts) -> set[str]:
    s: set[str] = set()
    for t in texts:
        s.update(wrap.TOKEN.sub("", t))
    return s


def cmd_build(a) -> None:
    game = Path(a.game)
    out = Path(a.out)
    spec = json.loads(FONT_SPEC.read_text(encoding="utf-8"))
    cats = {n: cat.load(CATALOGS / f"{n}.json") for n in ("ui", "strings", "speech")}
    tr = {n: cat.targets(c) for n, c in cats.items() if c}
    fonts = G.read_fonts_baf(game)

    ui = UiStrings.parse(G.read_soldata_entry(game, G.UI_EN))
    n_ui = 0
    for i in range(len(ui.strings)):
        t = tr["ui"].get(f"ui:{i:03d}")
        if t is not None:
            ui.strings[i] = _encode(t)
            n_ui += 1
    fonts.put(G.UI_EN, ui.build())

    sb = StringBank.parse(fonts.get(G.STRINGS_EN))
    m = {}
    for k, t in tr["strings"].items():
        _, gid, sid = k.split(":")
        m[(int(gid), int(sid))] = _encode(t)
    n_str = sb.replace(m)
    fonts.put(G.STRINGS_EN, sb.build())

    sf = SpeechFile.parse(G.original(game, G.SPEECH_EN).read_bytes())
    m = {}
    for k, t in tr["speech"].items():
        _, bid, i = k.split(":")
        m[(int(bid), int(i))] = _encode(t)
    n_sp = sf.replace(m)

    chars = collect_chars(t for d in tr.values() for t in d.values())
    chars.update(spec.get("extra_chars", ""))
    font_path = ROOT / spec["font_file"]
    report = {"ui": n_ui, "strings": n_str, "speech": n_sp, "chars": len(chars), "fonts": {}}
    for name in G.FONTS:
        st = spec["styles"][name]
        pdo = Pdo.parse(fonts.get(f"{name}.PDO"))
        atlas, desc = read_tga(fonts.get(f"{name}-0.TGA"))
        npdo, nimg, info = build_font(pdo, atlas, chars, str(font_path), CjkStyle(st["em"], st["baseline"], st["cell"]), tuple(spec["atlas_size"]))
        if info["unsupported"]:
            raise SystemExit(f"{name}: characters with no glyph rule: {''.join(info['unsupported'])!r}")
        fonts.put(f"{name}.PDO", npdo.build())
        fonts.put(f"{name}-0.TGA", write_tga(nimg, desc))
        report["fonts"][name] = info
        if a.preview:
            nimg.crop((0, 0, nimg.width, min(nimg.height, info["used_height"] + 4))).save(out / f"preview-{name}.png")

    # SudekiFix mod layout: files mirror the game folder
    mod = out / MOD_DIR
    if mod.exists():
        shutil.rmtree(mod)
    (mod / "sound" / "Speech").mkdir(parents=True)
    (mod / G.FONTS_BAF).write_bytes(fonts.build())
    (mod / G.SPEECH_EN).write_bytes(sf.build())
    shutil.copyfile(ROOT / "mod" / "mod.ini", mod / "mod.ini")
    files = ["mod.ini", G.FONTS_BAF, G.SPEECH_EN]
    sums = [f"{G.sha256_file(mod / rel)}  {MOD_DIR}/{rel}" for rel in files]
    (out / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8", newline="\n")
    (out / "build-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if a.zip:
        dist = ROOT / "dist"
        dist.mkdir(exist_ok=True)
        zpath = dist / f"{a.zip}.zip"
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(out / "SHA256SUMS.txt", "SHA256SUMS.txt")
            for rel in files:
                z.write(mod / rel, f"{MOD_DIR}/{rel}")
        report["zip"] = str(zpath.relative_to(ROOT))
    print(json.dumps(report, ensure_ascii=False))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for n in ("manifest", "extract", "build"):
        s = sub.add_parser(n)
        s.add_argument("--game", required=True, help="Sudeki install directory (read only)")
        if n == "build":
            s.add_argument("--out", default=str(ROOT / "build" / "package"))
            s.add_argument("--preview", action="store_true", help="also save atlas previews")
            s.add_argument("--zip", metavar="NAME", help="also write dist/NAME.zip")
    s = sub.add_parser("import")
    s.add_argument("file", help="JSON object mapping catalog id to target")
    a = p.parse_args()
    if a.cmd == "build":
        Path(a.out).mkdir(parents=True, exist_ok=True)
    {"manifest": cmd_manifest, "extract": cmd_extract, "build": cmd_build, "import": cmd_import}[a.cmd](a)


if __name__ == "__main__":
    main()
