#!/usr/bin/env python3
"""Sudeki zh-CN tools: manifest, extract, build.

    python tools/sudeki.py manifest --game "C:/Program Files/GOG Galaxy/Games/Sudeki"
    python tools/sudeki.py extract  --game ...
    python tools/sudeki.py import   locales/zh-CN/seeds/ui.json
    python tools/sudeki.py build    --game ... [--out build/package]
    python tools/sudeki.py export

The game directory is only read. Build output goes to build/ (ignored) as a
SudekiFix mod (SudekiFix/mods/zh-CN); original game files are not replaced.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sudeki_loc import art, catalog as cat  # noqa: E402
from sudeki_loc import game as G  # noqa: E402
from sudeki_loc import wrap  # noqa: E402
from sudeki_loc.font import FontStyle, Pdo, build_font, preview_text, read_tga, write_tga  # noqa: E402
from sudeki_loc.sqx import Sqx  # noqa: E402
from sudeki_loc.texts import Credits, LayoutFile, SpeechFile, StringBank, UiStrings, UiTable  # noqa: E402

CATALOGS = ROOT / "locales" / "zh-CN" / "catalogs"
SEEDS = ROOT / "locales" / "zh-CN" / "seeds"
MANIFEST = ROOT / "docs" / "input-manifest.json"
FONT_SPEC = ROOT / "locales" / "zh-CN" / "font.json"
SUBTITLES = ROOT / "locales" / "zh-CN" / "subtitles"
IMAGES = ROOT / "locales" / "zh-CN" / "images.json"
MENU_TEXT = ROOT / "locales" / "zh-CN" / "sudekifix-menu.json"
MOD_DIR = "SudekiFix/mods/zh-CN"
PLUGIN = ROOT / "build" / "plugin" / "zhcn.dll"
PLAIN_TEXT = ("Quit.", "Quick.", "Font")  # drawn with a Windows font, where wrap points would show as spaces
MENU_INI = "sudekifix_lang.ini"  # texts of SudekiFix's own option pages

# Letters, scripture and spoken placeholders outside the speech file.
STORY = {"str:1:5646", "str:1:5781", "str:1:5782", "str:37:6507", "str:37:6516", "str:37:9315"}
DIALOGUE = {"str:1:4557"}
# Shown during scripted scenes. The game scripts (Data/SOLWORLDM.gex) pass
# these ids to the subtitle box or to labels while a scene plays.
CUTSCENE = {
    4456, 4462, 4471, 4475, 4476, 4518, 4524, 4536, 4548, 4563, 4565, 4567, 4582, 4603, 4641, 4649, 4650, 4651, 4652,
    4658, 4659, 4772, 4773, 4774, 4775, 4776, 4777, 5821, 5828, 6854, 6855, 6961, 6969, 6970, 6971, 6972, 7093, 7096,
    7216, 7217, 7218, 7219, 7220, 8180, 8182, 9073, 9074, 9075,
}

# Table values the engine uses as resource names, never shown as text
RESOURCE_NAME = re.compile(r"(SUI|Page_turn)_\w+|SUI_W%03d_Full")
KEEP_TABLE = {"SpSlash": "separator glyph", "IWantToDeleteThis": "developer placeholder"}
CREDIT_HEADING = re.compile(r"<colour='\w+'>.*</colour>")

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


def string_role(gid: int, sid: int, text: str) -> str:
    """Group 1 mixes subtitles (with a coloured speaker name), quoted diary
    and book pages, and plain prompts, place names and inspection notes."""
    id_ = f"str:{gid}:{sid}"
    if id_ in STORY:
        return "story"
    if id_ in DIALOGUE or gid == 1 and sid in CUTSCENE or gid == 1 and text.startswith("<colour='F0DC96'>"):
        return "dialogue"
    return "other"


def menu_ini(menu: dict[str, str]) -> bytes:
    lines = ["[Menu]"] + [f"{k}={t if k.startswith(PLAIN_TEXT) else _encode(t)}" for k, t in menu.items()]
    return b"\xff\xfe" + ("\r\n".join(lines) + "\r\n").encode("utf-16-le")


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


def _keep(key: str, text: str) -> str:
    return "resource name used by the engine" if RESOURCE_NAME.fullmatch(text) else KEEP_TABLE.get(key, "")


def extract_all(game: Path) -> dict[str, list[dict]]:
    fonts = G.read_fonts_baf(game)
    out: dict[str, list[dict]] = {}
    ui = UiStrings.parse(G.read_soldata_entry(game, G.UI_EN))
    out["ui"] = [
        cat.entry(f"ui:{i:03d}", f"{G.SOLDATA_BAF}:{G.UI_EN}#{i}", "UI string (menus, prompts)", "other", s)
        for i, s in enumerate(ui.strings)
    ]
    out["table"] = [
        cat.entry(f"tab:{key}", f"{G.FONTS_BAF}:{G.UI_TABLE:#x}#{key}", "keyed UI text", "other", row[0], _keep(key, row[0]))
        for _flag, key, row in UiTable.parse(fonts.get(G.UI_TABLE)).items
    ]
    out["layouts"] = [
        cat.entry(f"ly:{m}:{o:x}", f"{G.SOLDATA_BAF}:{G.layout_name(m)}@{o:#x}", f"text in the {m} screen, at most 511 characters", "other", s, _keep("", s))
        for m in G.LAYOUTS
        for o, s in LayoutFile(G.read_soldata_entry(game, G.layout_name(m))).slots.items()
    ]
    out["credits"] = [
        cat.entry(f"cr:{i:03d}", f"{G.FONTS_BAF}:{G.CREDITS}#{i}", "credits line", "other", s,
                  "" if CREDIT_HEADING.fullmatch(s) or s.startswith("Uses ") else "name of a person")
        for i, s in enumerate(Credits(fonts.get(G.CREDITS)).lines)
    ]
    out["exe"] = [cat.entry("exe:quit_prompt", f"SUDEKI.exe@rva {G.QUIT_PROMPT_RVA:#x}", "title screen quit question", "other", G.read_exe_text(game, G.QUIT_PROMPT_RVA))]
    sb = StringBank.parse(fonts.get(G.STRINGS_EN))
    out["strings"] = [
        cat.entry(
            f"str:{gid}:{sid}",
            f"{G.FONTS_BAF}:{G.STRINGS_EN}#{gid}/{sid}",
            GROUP_CONTEXT.get(gid, ""),
            string_role(gid, sid, text),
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


def cmd_export(a) -> None:
    """Write the translations as one seed file per catalog (no English text)."""
    for name in cat.NAMES:
        c = cat.load(CATALOGS / f"{name}.json")
        seed = {e["id"]: e["target"] for e in c["strings"] if e["disposition"] == "translated"}
        (SEEDS / f"{name}.json").write_text(json.dumps(seed, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(f"{name}: {len(seed)} targets")


def cmd_import(a) -> None:
    """Fill targets from a JSON object {id: target}; marks them draft."""
    seed = json.loads(Path(a.file).read_text(encoding="utf-8"))
    left = dict(seed)
    for name in cat.NAMES:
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


def save_image_previews(game: Path, fonts, images: dict, folder: Path) -> None:
    """Original (left) and localized texture (right), every mip level."""
    from PIL import Image

    folder.mkdir(parents=True, exist_ok=True)
    for name in images:
        pair = [Sqx(G.read_soldata_entry(game, name)), Sqx(fonts.get(name))]
        w, h = pair[0].width, sum(lv[2] for lv in pair[0].levels)
        sheet = Image.new("RGB", (2 * w + 8, h), (70, 90, 120))
        for i, tex in enumerate(pair):
            y = 0
            for lv in range(tex.mips):
                im = Image.fromarray(tex.pixels(lv).copy(), "RGBA")
                sheet.paste(im, (i * (w + 8), y), im)
                y += im.height
        sheet.save(folder / f"{Path(name).stem}.png")


def cmd_build(a) -> None:
    game = Path(a.game)
    out = Path(a.out)
    spec = json.loads(FONT_SPEC.read_text(encoding="utf-8"))
    cats = {n: cat.load(CATALOGS / f"{n}.json") for n in cat.NAMES}
    tr = {n: cat.targets(c) for n, c in cats.items()}
    fonts = G.read_fonts_baf(game)

    ui = UiStrings.parse(G.read_soldata_entry(game, G.UI_EN))
    n_ui = 0
    for i in range(len(ui.strings)):
        t = tr["ui"].get(f"ui:{i:03d}")
        if t is not None:
            ui.strings[i] = _encode(t)
            n_ui += 1
    fonts.put(G.UI_EN, ui.build())

    # U+0020 has no width in the localized fonts, so texts that stay English
    # go through the same encoding as translations.
    def final(name: str, id_: str, source: str) -> str:
        return _encode(tr[name].get(id_, source))

    table = UiTable.parse(fonts.get(G.UI_TABLE))
    for _flag, key, row in table.items:
        row[0] = final("table", f"tab:{key}", row[0])
    fonts.put(G.UI_TABLE, table.build())
    for menu in G.LAYOUTS:
        layout = LayoutFile(G.read_soldata_entry(game, G.layout_name(menu)))
        for o, s in list(layout.slots.items()):
            layout.put(o, final("layouts", f"ly:{menu}:{o:x}", s))
        fonts.put(G.layout_name(menu), layout.build())
    credit = Credits(fonts.get(G.CREDITS))
    credit.lines = [final("credits", f"cr:{i:03d}", s) for i, s in enumerate(credit.lines)]
    fonts.put(G.CREDITS, credit.build())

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
    chars |= collect_chars(e["source"] for c in cats.values() for e in c["strings"] if e["disposition"] == "keep_source")
    menu = json.loads(MENU_TEXT.read_text(encoding="utf-8"))
    chars |= collect_chars(menu.values())
    chars.update(spec.get("extra_chars", ""))
    font_path = ROOT / spec["font_file"]
    if G.sha256_file(font_path) != spec["font_sha256"]:
        raise SystemExit(f"{spec['font_file']} is not the pinned font version")
    if not PLUGIN.is_file():
        raise SystemExit("run tools/build-plugin.ps1 first")
    report = {**{n: len(tr[n]) for n in cat.NAMES}, "strings": n_str, "speech": n_sp, "menu": len(menu), "chars": len(chars), "fonts": {}}
    for name in G.FONTS:
        st = spec["styles"][name]
        pdo = Pdo.parse(fonts.get(f"{name}.PDO"))
        atlas, desc = read_tga(fonts.get(f"{name}-0.TGA"))
        npdo, nimg, info = build_font(pdo, atlas, chars, str(font_path), FontStyle(**st), tuple(spec["atlas_size"]))
        if info["unsupported"]:
            raise SystemExit(f"{name}: characters with no glyph rule: {''.join(info['unsupported'])!r}")
        fonts.put(f"{name}.PDO", npdo.build())
        fonts.put(f"{name}-0.TGA", write_tga(nimg, desc))
        report["fonts"][name] = info
        if a.preview:
            nimg.crop((0, 0, nimg.width, min(nimg.height, info["used_height"] + 4))).save(out / f"preview-{name}.png")
            preview_text(npdo, nimg).save(out / f"sample-{name}.png")

    images = json.loads(IMAGES.read_text(encoding="utf-8"))
    for name, item in images.items():
        new = art.draw(G.read_soldata_entry(game, name), str(font_path), item, lambda n: Sqx(G.read_soldata_entry(game, n)))
        fonts.put(name, new)
    report["images"] = len(images)
    if a.preview:
        save_image_previews(game, fonts, images, out / "images")

    # SudekiFix mod layout: files mirror the game folder
    mod = out / MOD_DIR
    if mod.exists():
        shutil.rmtree(mod)
    (mod / "sound" / "Speech").mkdir(parents=True)
    (mod / G.FONTS_BAF).write_bytes(fonts.build())
    (mod / G.SPEECH_EN).write_bytes(sf.build())
    shutil.copyfile(ROOT / "mod" / "mod.ini", mod / "mod.ini")
    (mod / MENU_INI).write_bytes(menu_ini(menu))
    shutil.copytree(SUBTITLES, mod / "subtitles")
    shutil.copyfile(PLUGIN, mod / PLUGIN.name)
    shutil.copyfile(ROOT / spec["license_file"], mod / "FONT-LICENSE.txt")
    files = ["mod.ini", PLUGIN.name, "FONT-LICENSE.txt", MENU_INI, G.FONTS_BAF, G.SPEECH_EN, *(f"subtitles/{p.name}" for p in sorted(SUBTITLES.glob("*.srt")))]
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
    sub.add_parser("export", help="write locales/zh-CN/seeds from the catalogs")
    a = p.parse_args()
    if a.cmd == "build":
        Path(a.out).mkdir(parents=True, exist_ok=True)
    {"manifest": cmd_manifest, "extract": cmd_extract, "build": cmd_build, "import": cmd_import, "export": cmd_export}[a.cmd](a)


if __name__ == "__main__":
    main()
