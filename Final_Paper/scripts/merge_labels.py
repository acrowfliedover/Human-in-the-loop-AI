"""Validate LLM labels, join them to the sample, and write summary tables.

    python scripts/merge_labels.py
Output: data/processed/sample_labeled.csv
        results/label_summary.json, results/story_by_recommendation.csv,
        results/ambiguous_examples.csv, results/low_confidence_examples.csv
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.config import load_config, project_path  # noqa: E402
from src.labels import read_jsonl, validate  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=None)
    ap.add_argument("--low-confidence", type=float, default=0.7)
    args = ap.parse_args()

    cfg = load_config(args.config)
    proc = project_path(cfg["paths"]["processed_dir"])
    ldir = project_path(cfg["paths"]["labels_dir"])
    res = project_path(cfg["paths"]["results_dir"])
    res.mkdir(parents=True, exist_ok=True)

    sample = pd.read_csv(proc / "sample.csv", dtype={"review_id": str})
    labels, problems = [], []
    for p in sorted(ldir.glob("batch_*.labels.jsonl")):
        for x in read_jsonl(p):
            x["review_id"] = str(x.get("review_id"))
            errs = validate(x)
            if errs:
                problems.append({"file": p.name, "review_id": x["review_id"], "errors": errs})
            else:
                x["label_file"] = p.name
                labels.append(x)
    lab = pd.DataFrame(labels)
    dupes = lab[lab.duplicated("review_id", keep=False)] if len(lab) else lab
    lab = lab.drop_duplicates("review_id", keep="last") if len(lab) else lab
    unknown = sorted(set(lab["review_id"]) - set(sample["review_id"])) if len(lab) else []
    missing = sorted(set(sample["review_id"]) - set(lab["review_id"])) if len(lab) else \
        sorted(sample["review_id"])

    merged = sample.merge(lab, on="review_id", how="left")
    merged["recommendation"] = merged["voted_up"].map({True: "positive", False: "negative"})
    merged.to_csv(proc / "sample_labeled.csv", index=False)

    ok = merged.dropna(subset=["story_related"])
    tab = pd.crosstab(ok["story_related"], ok["recommendation"], margins=True)
    tab.to_csv(res / "story_by_recommendation.csv")

    def shares(col: str) -> dict:
        return {rec: ok[ok["recommendation"] == rec][col].value_counts().to_dict()
                for rec in ("positive", "negative")}

    summary = {
        "n_sample": int(len(sample)),
        "n_labeled_valid": int(len(ok)),
        "n_invalid": len(problems),
        "n_duplicate_rows": int(len(dupes)),
        "n_missing": len(missing),
        "n_unknown_ids": len(unknown),
        "story_related": shares("story_related"),
        "story_role": shares("story_role"),
        "story_valence": shares("story_valence"),
        "story_related_share_yes": {
            rec: round(float((ok[ok["recommendation"] == rec]["story_related"] == "yes").mean()), 4)
            for rec in ("positive", "negative")},
        "confidence_mean": round(float(ok["confidence"].astype(float).mean()), 3) if len(ok) else None,
        f"n_confidence_below_{args.low_confidence}":
            int((ok["confidence"].astype(float) < args.low_confidence).sum()),
        "invalid_examples": problems[:20],
        "missing_ids": missing[:50],
    }
    (res / "label_summary.json").write_text(json.dumps(summary, indent=2))

    cols = ["sample_id", "review_id", "recommendation", "story_related", "story_role",
            "story_valence", "confidence", "evidence", "review"]
    ok[ok["story_related"] == "ambiguous"][cols].to_csv(res / "ambiguous_examples.csv", index=False)
    ok[ok["confidence"].astype(float) < args.low_confidence][cols].to_csv(
        res / "low_confidence_examples.csv", index=False)

    print(json.dumps({k: v for k, v in summary.items()
                      if k not in ("invalid_examples", "missing_ids")}, indent=2))
    print(tab)


if __name__ == "__main__":
    main()
