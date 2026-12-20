"""Check the translated subtitles against the English files of SudekiFix.

    python tools/check_subtitles.py "<game>/SudekiFix/subtitles"

Every file must have the same entries: the line above the times (a number, or
the name of a voice) and the times themselves are copied, only the text differs.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUBTITLES = ROOT / "locales" / "zh-CN" / "subtitles"
END = "。！？…，：；”"


def read(path: Path) -> list[tuple[str, str, str]]:
    blocks = re.split(r"\n\s*\n", path.read_text(encoding="utf-8-sig").strip())
    return [tuple((b.split("\n", 2) + ["", ""])[:3]) for b in blocks]


def main() -> int:
    english = Path(sys.argv[1])
    names = {p.name for p in english.glob("*.srt")}
    bad = total = 0
    for name in sorted(names | {p.name for p in SUBTITLES.glob("*.srt")}):
        if name not in names or not (SUBTITLES / name).exists():
            bad += 1
            print("ONLY ON ONE SIDE", name)
            continue
        en, zh = read(english / name), read(SUBTITLES / name)
        total += len(zh)
        if [e[:2] for e in en] != [z[:2] for z in zh]:
            bad += 1
            print("ENTRIES DIFFER", name)
        for id_, _, text in zh:
            if not re.search(r"[\u4e00-\u9fff]", text) or text[-1] not in END:
                bad += 1
                print("CHECK TEXT", name, id_, text)
    print(f"subtitles: {len(names)} files, {total} entries, problems {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
