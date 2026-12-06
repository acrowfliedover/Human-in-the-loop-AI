"""Pick the reviews for step 2 labeling from the step 1 screen.

A game is kept only if it has at least step2.min_story_per_side story-related reviews on each
side (positive and negative). From each kept game, the step2.n_per_side most helpful
story-related reviews per side are taken (lowest helpful_rank, i.e. Steam "helpful" votes, the
same ranking used to build the sample). This gives a balanced set: every game and side has the
same number of reviews.

    python scripts/select_step2.py

Input:  data/processed/story_reviews.csv      (from scripts/screen_with_api.py)
Output: data/processed/step2_reviews.csv      the selected reviews
        data/processed/step2_reviews.xlsx     same, one sheet per game, for reading
        results/step2_selection.json          counts, cutoffs and excluded games
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.config import load_config, project_path  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=None)
    args = ap.parse_args()
    cfg = load_config(args.config)
    need = int(cfg["step2"]["min_story_per_side"])
    n = int(cfg["step2"]["n_per_side"])
    if n > need:
        sys.exit("step2.n_per_side cannot exceed step2.min_story_per_side")

    proc = project_path(cfg["paths"]["processed_dir"])
    res = project_path(cfg["paths"]["results_dir"])
    story = pd.read_csv(proc / "story_reviews.csv", dtype={"review_id": str})
    story["recommendation"] = story["voted_up"].map({True: "positive", False: "negative"})
    counts = story.groupby(["game", "recommendation"]).size().unstack(fill_value=0)

    kept, excluded, report = [], {}, {}
    for game in [g["name"] for g in cfg["games"]]:
        pos = int(counts.loc[game, "positive"]) if game in counts.index else 0
        neg = int(counts.loc[game, "negative"]) if game in counts.index else 0
        if min(pos, neg) < need:
            excluded[game] = {"story_positive": pos, "story_negative": neg}
            continue
        report[game] = {}
        for rec in ("positive", "negative"):
            sub = story[(story.game == game) & (story.recommendation == rec)]
            top = sub.sort_values("helpful_rank").head(n)
            kept.append(top)
            report[game][rec] = {"story_related": int(len(sub)), "selected": int(len(top)),
                                 "max_helpful_rank": int(top["helpful_rank"].max()),
                                 "min_votes_up": int(top["votes_up"].min())}

    out = pd.concat(kept, ignore_index=True)
    out.to_csv(proc / "step2_reviews.csv", index=False)
    with pd.ExcelWriter(proc / "step2_reviews.xlsx", engine="openpyxl") as xw:
        cols = ["sample_id", "review_id", "recommendation", "helpful_rank", "votes_up", "cue",
                "review"]
        for game, g in out.groupby("game", sort=False):
            g[cols].to_excel(xw, sheet_name=re.sub(r"[:\\/?*\[\]]", "", game)[:31], index=False)

    summary = {"rule": f">= {need} story-related reviews per side; top {n} by helpful_rank per side",
               "source": "data/processed/story_reviews.csv",
               "n_games": len(report), "n_reviews": int(len(out)),
               "by_recommendation": out["recommendation"].value_counts().to_dict(),
               "games": report, "excluded_games": excluded}
    res.mkdir(parents=True, exist_ok=True)
    (res / "step2_selection.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(f"{len(out)} reviews from {len(report)} games ({n} per side)")
    for game, v in report.items():
        p, q = v["positive"], v["negative"]
        print(f"  {game:36s} pos {p['selected']}/{p['story_related']} (rank <= {p['max_helpful_rank']})"
              f"  neg {q['selected']}/{q['story_related']} (rank <= {q['max_helpful_rank']})")
    for game, v in excluded.items():
        print(f"  excluded: {game} {v}")


if __name__ == "__main__":
    main()
