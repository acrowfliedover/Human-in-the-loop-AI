"""Clean each game's collected reviews and select the reviews to label.

    python scripts/preprocess_sample.py                       # every game in the config's `games`
    python scripts/preprocess_sample.py --games far_cry_5     # some games (name, slug or appid)
    python scripts/preprocess_sample.py --method random --n-positive 500 --n-negative 500 --seed 1

Steps, for each game (counts at each step are saved to results/sample_flow.json):
  1. load data/raw/<game>_{positive,negative}.jsonl; drop copies listed under the wrong
     recommendation (reviews edited after posting), non-English reviews and duplicate IDs
  2. drop empty, received-for-free, early-access, short (< min_words) and
     long (> max_chars characters) reviews
  3. select n_positive / n_negative per recommendation, by sampling.method:
       top_helpful: the most helpful reviews, ranked by `rank_by` (default votes_up,
                    Steam's "people found this helpful" count), then weighted_vote_score;
                    exact ties are broken in a fixed random order (seed)
       random:      uniformly at random (fixed seed)
Output: data/processed/pools/<game>.csv     cleaned pool per game (step 2)
        data/processed/sample.csv           selected reviews of all chosen games, with `game`
        data/processed/sample_review.xlsx   the same for reading: one sheet per game
        results/sample_flow.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.config import load_config, pick_games, project_path, raw_file, slug  # noqa: E402


def word_count(text: str) -> int:
    return len(str(text).split())


def counts(d: pd.DataFrame) -> dict[str, int]:
    return {"positive": int((d["voted_up"] == True).sum()),  # noqa: E712
            "negative": int((d["voted_up"] == False).sum()),  # noqa: E712
            "total": int(len(d))}


def clean(cfg: dict, game: dict, min_words: int,
          max_chars: int | None) -> tuple[pd.DataFrame, dict]:
    pcfg = cfg["preprocess"]
    frames = []
    for t in ("positive", "negative"):
        p = raw_file(cfg, game["name"], t)
        if not p.exists():
            sys.exit(f"Missing {p}. Run scripts/collect_reviews.py --games {slug(game['name'])}")
        d = pd.read_json(p, lines=True, dtype={"review_id": str})
        d["review_type_requested"] = t
        frames.append(d)
    df = pd.concat(frames, ignore_index=True)

    flow = {"collected": counts(df)}
    # A review's real label is voted_up; drop copies listed under the other type before
    # de-duplicating, so the right copy survives.
    df = df[df["voted_up"] == (df["review_type_requested"] == "positive")]
    df = df[df["language"] == "english"]
    df = df.drop_duplicates("review_id")
    flow["deduplicated"] = counts(df)
    df = df.assign(review=df["review"].fillna("").astype(str))
    df["word_count"] = df["review"].map(word_count)
    df = df[df["word_count"] > 0]
    flow["non_empty"] = counts(df)
    if pcfg["drop_received_for_free"]:
        df = df[df["received_for_free"] != True]  # noqa: E712
        flow["not_received_for_free"] = counts(df)
    if pcfg["drop_early_access"]:
        df = df[df["written_during_early_access"] != True]  # noqa: E712
        flow["not_early_access"] = counts(df)
    df = df[df["word_count"] >= min_words]
    flow[f"at_least_{min_words}_words"] = counts(df)
    if max_chars:
        df = df.assign(char_count=df["review"].str.len())
        df = df[df["char_count"] <= max_chars]
        flow[f"at_most_{max_chars}_chars"] = counts(df)
    df.insert(0, "game", game["name"])
    return df, flow


def select(df: pd.DataFrame, n_pos: int, n_neg: int, method: str, rank_by: str,
           seed: int, game_name: str) -> tuple[pd.DataFrame, dict]:
    parts, selection = [], {}
    for voted_up, n in ((True, n_pos), (False, n_neg)):
        side = "positive" if voted_up else "negative"
        sub = df[df["voted_up"] == voted_up]
        if len(sub) < n:
            print(f"WARNING: {game_name}: only {len(sub)} {side} reviews available; "
                  f"taking all of them instead of {n}.")
            n = len(sub)
        if method == "top_helpful":
            rng = np.random.default_rng(seed)
            ranked = sub.assign(_tie=rng.permutation(len(sub)),
                                weighted_vote_score=pd.to_numeric(sub["weighted_vote_score"]))
            other = "weighted_vote_score" if rank_by != "weighted_vote_score" else "votes_up"
            ranked = ranked.sort_values([rank_by, other, "_tie"],
                                        ascending=[False, False, True]).drop(columns="_tie")
            ranked.insert(1, "helpful_rank", range(1, len(ranked) + 1))
            chosen = ranked.head(n)
            cutoff = chosen[rank_by].min() if n else None
            selection[side] = {
                "pool": int(len(sub)), "selected": int(n),
                f"{rank_by}_cutoff": None if cutoff is None else float(cutoff),
                f"pool_with_{rank_by}_at_cutoff": int((sub[rank_by] == cutoff).sum()) if n else 0,
                f"selected_with_{rank_by}_at_cutoff":
                    int((chosen[rank_by] == cutoff).sum()) if n else 0,
                "selected_with_0_votes_up": int((chosen["votes_up"] == 0).sum()),
                "votes_up_median_selected": float(chosen["votes_up"].median()) if n else None,
            }
        else:
            chosen = sub.sample(n=n, random_state=seed)
            selection[side] = {"pool": int(len(sub)), "selected": int(n)}
        parts.append(chosen)
    sort_cols = ["voted_up", "helpful_rank"] if method == "top_helpful" else ["voted_up", "review_id"]
    return pd.concat(parts).sort_values(sort_cols, ascending=[False, True]), selection


def write_review_workbook(sample: pd.DataFrame, path: Path) -> None:
    """One sheet per game with the columns needed to read and judge the reviews."""
    try:
        from openpyxl.styles import Alignment
    except ImportError:
        print("openpyxl not installed; skipping", path.name)
        return
    illegal = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")  # characters Excel files can't hold
    view = pd.DataFrame({
        "sample_id": sample["sample_id"],
        "recommendation": sample["voted_up"].map({True: "positive", False: "negative"}),
        "helpful_rank": sample.get("helpful_rank"),
        "votes_up": sample["votes_up"],
        "weighted_vote_score": pd.to_numeric(sample["weighted_vote_score"]).round(3),
        "word_count": sample["word_count"],
        "date": pd.to_datetime(sample["timestamp_created"], unit="s").dt.date,
        "playtime_at_review_h": (sample["author_playtime_at_review"] / 60).round(1),
        "review": sample["review"].map(lambda s: illegal.sub("", str(s))),
        "review_id": sample["review_id"],
    })
    widths = [10, 14, 8, 9, 10, 8, 11, 10, 100, 12]
    with pd.ExcelWriter(path, engine="openpyxl") as w:
        for game, part in view.groupby(sample["game"], sort=False):
            sheet = re.sub(r"[\[\]:*?/\\]", "", game)[:31]
            part.to_excel(w, sheet_name=sheet, index=False)
            ws = w.sheets[sheet]
            for i, width in enumerate(widths):
                ws.column_dimensions[chr(ord("A") + i)].width = width
            for c in ws["I"][1:]:
                c.alignment = Alignment(wrap_text=True, vertical="top")
            ws.freeze_panes = "A2"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=None)
    ap.add_argument("--games", nargs="+", help="games by name, slug or appid (default: all)")
    ap.add_argument("--n-positive", type=int)
    ap.add_argument("--n-negative", type=int)
    ap.add_argument("--seed", type=int)
    ap.add_argument("--min-words", type=int)
    ap.add_argument("--max-chars", type=int, help="0 = no limit")
    ap.add_argument("--method", choices=["top_helpful", "random"])
    args = ap.parse_args()

    cfg = load_config(args.config)
    pcfg, scfg = cfg["preprocess"], cfg["sampling"]
    games = pick_games(cfg, args.games, default_all=True)
    n_pos = args.n_positive if args.n_positive is not None else scfg["n_positive"]
    n_neg = args.n_negative if args.n_negative is not None else scfg["n_negative"]
    seed = args.seed if args.seed is not None else scfg["seed"]
    min_words = args.min_words if args.min_words is not None else pcfg["min_words"]
    max_chars = args.max_chars if args.max_chars is not None else pcfg.get("max_chars")
    method = args.method or scfg.get("method", "random")
    rank_by = scfg.get("rank_by", "votes_up")

    proc_dir = project_path(cfg["paths"]["processed_dir"])
    pool_dir = proc_dir / "pools"
    res_dir = project_path(cfg["paths"]["results_dir"])
    for d in (pool_dir, res_dir):
        d.mkdir(parents=True, exist_ok=True)

    samples, per_game = [], {}
    for game in games:
        df, flow = clean(cfg, game, min_words, max_chars)
        pool_counts = counts(df)
        df.to_csv(pool_dir / f"{slug(game['name'])}.csv", index=False)
        chosen, selection = select(df, n_pos, n_neg, method, rank_by, seed, game["name"])
        flow["sampled"] = counts(chosen)
        per_game[game["name"]] = {"appid": game["appid"], "flow": flow, "selection": selection}
        samples.append(chosen)
        print(f"{game['name']}: pool {pool_counts}, selected {flow['sampled']}")

    sample = pd.concat(samples, ignore_index=True)
    sample.insert(0, "sample_id", [f"S{i:05d}" for i in range(1, len(sample) + 1)])
    sample.to_csv(proc_dir / "sample.csv", index=False)
    write_review_workbook(sample, proc_dir / "sample_review.xlsx")

    meta = {"method": method, "rank_by": rank_by if method == "top_helpful" else None,
            "seed": seed, "min_words": min_words, "max_chars": max_chars or None, "n_positive": n_pos, "n_negative": n_neg,
            "drop_received_for_free": pcfg["drop_received_for_free"],
            "drop_early_access": pcfg["drop_early_access"],
            "games": per_game,
            "total_sampled": counts(sample)}
    (res_dir / "sample_flow.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"Wrote {len(sample)} reviews from {len(games)} games to {proc_dir / 'sample.csv'}")


if __name__ == "__main__":
    main()
