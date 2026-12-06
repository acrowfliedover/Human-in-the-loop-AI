"""Clean the collected pool and select the reviews to label.

    python scripts/preprocess_sample.py
    python scripts/preprocess_sample.py --method random --n-positive 500 --n-negative 500 --seed 1

Steps (counts at each step are saved to results/sample_flow.json):
  1. load data/raw/<appid>_{positive,negative}.jsonl, drop duplicate review IDs
  2. drop empty, received-for-free, early-access and short (< min_words) reviews
  3. select n_positive / n_negative per recommendation, by sampling.method:
       top_helpful: the most helpful reviews, ranked by `rank_by` (default votes_up,
                    Steam's "people found this helpful" count), then weighted_vote_score;
                    exact ties are broken in a fixed random order (seed)
       random:      uniformly at random (fixed seed)
Output: data/processed/pool_clean.csv, data/processed/sample.csv
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.config import load_config, project_path  # noqa: E402


def word_count(text: str) -> int:
    return len(str(text).split())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=None)
    ap.add_argument("--n-positive", type=int)
    ap.add_argument("--n-negative", type=int)
    ap.add_argument("--seed", type=int)
    ap.add_argument("--min-words", type=int)
    ap.add_argument("--method", choices=["top_helpful", "random"])
    args = ap.parse_args()

    cfg = load_config(args.config)
    pcfg, scfg = cfg["preprocess"], cfg["sampling"]
    appid = cfg["game"]["appid"]
    n_pos = args.n_positive if args.n_positive is not None else scfg["n_positive"]
    n_neg = args.n_negative if args.n_negative is not None else scfg["n_negative"]
    seed = args.seed if args.seed is not None else scfg["seed"]
    min_words = args.min_words if args.min_words is not None else pcfg["min_words"]
    method = args.method or scfg.get("method", "random")
    rank_by = scfg.get("rank_by", "votes_up")

    raw_dir = project_path(cfg["paths"]["raw_dir"])
    proc_dir = project_path(cfg["paths"]["processed_dir"])
    res_dir = project_path(cfg["paths"]["results_dir"])
    proc_dir.mkdir(parents=True, exist_ok=True)
    res_dir.mkdir(parents=True, exist_ok=True)

    frames = []
    for t in ("positive", "negative"):
        p = raw_dir / f"{appid}_{t}.jsonl"
        if not p.exists():
            sys.exit(f"Missing {p}. Run scripts/collect_reviews.py first.")
        df = pd.read_json(p, lines=True, dtype={"review_id": str})
        df["review_type_requested"] = t
        frames.append(df)
    df = pd.concat(frames, ignore_index=True)

    flow: dict[str, dict[str, int]] = {}

    def record(step: str, d: pd.DataFrame) -> None:
        flow[step] = {"positive": int((d["voted_up"] == True).sum()),  # noqa: E712
                      "negative": int((d["voted_up"] == False).sum()),  # noqa: E712
                      "total": int(len(d))}

    record("collected", df)
    df = df.drop_duplicates("review_id")
    # A review's real label is voted_up; drop any that disagree with the requested type.
    df = df[(df["voted_up"] == (df["review_type_requested"] == "positive"))]
    record("deduplicated", df)
    df["review"] = df["review"].fillna("").astype(str)
    df["word_count"] = df["review"].map(word_count)
    df = df[df["word_count"] > 0]
    record("non_empty", df)
    if pcfg["drop_received_for_free"]:
        df = df[df["received_for_free"] != True]  # noqa: E712
        record("not_received_for_free", df)
    if pcfg["drop_early_access"]:
        df = df[df["written_during_early_access"] != True]  # noqa: E712
        record("not_early_access", df)
    df = df[df["word_count"] >= min_words]
    record(f"at_least_{min_words}_words", df)

    df.to_csv(proc_dir / "pool_clean.csv", index=False)

    parts, selection = [], {}
    for voted_up, n in ((True, n_pos), (False, n_neg)):
        side = "positive" if voted_up else "negative"
        sub = df[df["voted_up"] == voted_up]
        if len(sub) < n:
            print(f"WARNING: only {len(sub)} {side} reviews available; "
                  f"taking all of them instead of {n}.")
            n = len(sub)
        if method == "top_helpful":
            rng = np.random.default_rng(seed)
            ranked = sub.assign(_tie=rng.permutation(len(sub)),
                                weighted_vote_score=pd.to_numeric(sub["weighted_vote_score"]))
            other = "weighted_vote_score" if rank_by != "weighted_vote_score" else "votes_up"
            ranked = ranked.sort_values([rank_by, other, "_tie"],
                                        ascending=[False, False, True]).drop(columns="_tie")
            ranked.insert(0, "helpful_rank", range(1, len(ranked) + 1))
            chosen = ranked.head(n)
            cutoff = chosen[rank_by].min() if n else None
            selection[side] = {
                "pool": int(len(sub)), "selected": int(n),
                f"{rank_by}_cutoff": None if cutoff is None else float(cutoff),
                f"pool_with_{rank_by}_at_cutoff": int((sub[rank_by] == cutoff).sum()) if n else 0,
                f"selected_with_{rank_by}_at_cutoff": int((chosen[rank_by] == cutoff).sum()) if n else 0,
                "selected_with_0_votes_up": int((chosen["votes_up"] == 0).sum()),
                "votes_up_median_selected": float(chosen["votes_up"].median()) if n else None,
            }
        else:
            chosen = sub.sample(n=n, random_state=seed)
        parts.append(chosen)
    sort_cols = (["voted_up", "helpful_rank"] if method == "top_helpful" else ["voted_up", "review_id"])
    sample = pd.concat(parts).sort_values(sort_cols, ascending=[False, True])
    sample.insert(0, "sample_id", [f"S{i:05d}" for i in range(1, len(sample) + 1)])
    sample.to_csv(proc_dir / "sample.csv", index=False)
    record("sampled", sample)

    meta = {"appid": appid, "method": method, "seed": seed, "min_words": min_words,
            "flow": flow}
    if method == "top_helpful":
        meta["rank_by"] = rank_by
        meta["selection"] = selection
    (res_dir / "sample_flow.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
