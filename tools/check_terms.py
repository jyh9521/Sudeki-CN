"""Check the catalogs against locales/zh-CN/glossary.json.

A translation whose English source names a glossary term must contain the
preferred Chinese form or one listed under "allow". Terms are matched as whole
words with their capitals; inside a longer term only the longer one counts.
Dashes (——) are reported as well: the style guide does without them.

    python tools/check_terms.py [--all]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sudeki_loc.catalog import NAMES  # noqa: E402

LOCALE = ROOT / "locales" / "zh-CN"
MARKUP = re.compile(r"<[^>]*>")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--all", action="store_true", help="show every line, not only three per term")
    a = p.parse_args()
    entries = json.loads((LOCALE / "glossary.json").read_text(encoding="utf-8"))["entries"]
    terms = {e["source"]: (e["preferred"], *e.get("allow", [])) for e in entries}
    alternatives = "|".join(re.escape(t) for t in sorted(terms, key=len, reverse=True))
    pattern = re.compile(rf"(?<![\w-])({alternatives})(?:e?s)?(?![\w-])")
    bad = defaultdict(list)
    uses = 0
    for name in NAMES:
        for e in json.loads((LOCALE / "catalogs" / f"{name}.json").read_text(encoding="utf-8"))["strings"]:
            if e["disposition"] != "translated" or e["source"] == e["target"]:
                continue
            target = MARKUP.sub("", e["target"])
            if "—" in target:
                bad["—"].append((e["id"], e["source"], e["target"]))
            for term in {m.group(1) for m in pattern.finditer(MARKUP.sub("", e["source"]))}:
                uses += 1
                if not any(form in target for form in terms[term]):
                    bad[term].append((e["id"], e["source"], e["target"]))
    for term, rows in sorted(bad.items(), key=lambda kv: -len(kv[1])):
        print(f"{term} = {terms.get(term, ('',))[0]}: {len(rows)}")
        for row in rows if a.all else rows[:3]:
            print("   ", " | ".join(x.replace("\n", " ")[:150] for x in row))
    print(f"terms {len(terms)}, uses {uses}, deviations {sum(map(len, bad.values()))}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
