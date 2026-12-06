"""Label schema and validation shared by the labeling and merge scripts."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

STORY_RELATED = {"yes", "no", "ambiguous"}
STORY_ROLE = {"primary", "secondary", "none"}
STORY_VALENCE = {"praise", "criticism", "mixed", "neutral", "none"}
FIELDS = ["review_id", "story_related", "story_role", "story_valence", "confidence", "evidence"]


def validate(label: dict[str, Any]) -> list[str]:
    """Return a list of problems (empty if the label is valid)."""
    errs = []
    for f in FIELDS:
        if f not in label:
            errs.append(f"missing {f}")
    if errs:
        return errs
    sr, role, val = label["story_related"], label["story_role"], label["story_valence"]
    if sr not in STORY_RELATED:
        errs.append(f"bad story_related {sr!r}")
    if role not in STORY_ROLE:
        errs.append(f"bad story_role {role!r}")
    if val not in STORY_VALENCE:
        errs.append(f"bad story_valence {val!r}")
    try:
        c = float(label["confidence"])
        if not 0 <= c <= 1:
            errs.append(f"confidence out of range {c}")
    except (TypeError, ValueError):
        errs.append(f"bad confidence {label['confidence']!r}")
    if sr == "no" and (role != "none" or val != "none"):
        errs.append("story_related=no requires role/valence none")
    if sr == "yes" and role not in {"primary", "secondary"}:
        errs.append("story_related=yes requires role primary/secondary")
    if sr == "ambiguous" and role == "primary":
        errs.append("story_related=ambiguous cannot be primary")
    return errs


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    with open(path, encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise ValueError(f"{path.name} line {i}: {e}") from e
    return rows
