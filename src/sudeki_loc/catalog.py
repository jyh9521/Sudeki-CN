"""Translation catalogs (baseline data contract, schema version 1)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

LOCALE = "zh-CN"
NAMES = ("ui", "table", "layouts", "credits", "exe", "strings", "speech")


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def entry(id_: str, resource: str, context: str, role: str, source: str, keep: str = "") -> dict:
    """``keep`` is the reason why a source text stays as it is."""
    empty = source == ""
    return {
        "id": id_,
        "resource": resource,
        "context": context,
        "text_role": role,
        "source": source,
        "source_sha256": sha(source),
        "target": "" if empty else source if keep else None,
        "disposition": "intentional_empty" if empty else "keep_source" if keep else "untranslated",
        "review": "draft",
        "review_source_sha256": None,
        "reason": "source is empty" if empty else keep,
    }


def merge(fresh: list[dict], old: dict | None) -> tuple[list[dict], dict]:
    """Keep existing work by stable id; flag changed sources for review."""
    stats = {"kept": 0, "changed": 0, "new": 0, "retired": 0}
    prev = {e["id"]: e for e in (old or {}).get("strings", [])}
    out = []
    for e in fresh:
        o = prev.pop(e["id"], None)
        if o is None:
            stats["new"] += 1
            out.append(e)
            continue
        keep = dict(o)
        keep["resource"] = e["resource"]
        if keep["review"] == "draft":
            keep["text_role"] = e["text_role"]
        if not keep.get("context"):
            keep["context"] = e["context"]
        if o["source_sha256"] != e["source_sha256"]:
            keep["source"] = e["source"]
            keep["source_sha256"] = e["source_sha256"]
            if keep["disposition"] != "untranslated":
                keep["review"] = "needs_review"
            stats["changed"] += 1
        else:
            stats["kept"] += 1
        out.append(keep)
    stats["retired"] = len(prev)
    return out, stats


def load(path: Path) -> dict | None:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def save(path: Path, revision: str, strings: list[dict]) -> None:
    data = {"schema_version": 1, "locale": LOCALE, "source_revision": revision, "strings": strings}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def targets(cat: dict) -> dict[str, str]:
    """Targets to ship: translated entries whose source still matches."""
    out = {}
    for e in cat["strings"]:
        if e["disposition"] == "translated" and e["source_sha256"] == sha(e["source"]):
            out[e["id"]] = e["target"]
    return out
