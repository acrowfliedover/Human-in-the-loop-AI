# Story in Steam Reviews: pilot pipeline

The 1,000 most helpful positive and 1,000 most helpful negative English Steam reviews of each of
13 story-driven games (26,000 reviews; games listed in `configs/experiment.yaml`), labeled by an
LLM (Claude Haiku) as story-related or not.

## Setup (once)

```
cd E:\Human-in-the-loop-AI\Final_Paper
pip install -r requirements.txt
```

## Steps

| # | Command | What it does | Output |
|---|---|---|---|
| 1 | `python scripts\collect_reviews.py` (add `--all-games` for every game in the config) | Downloads all English positive and negative reviews (resumable; just rerun if interrupted) | `data/raw/<game>_<positive\|negative>.jsonl` |
| 2 | `python scripts\preprocess_sample.py` | For every game: drops duplicates, free-copy, early-access, <15-word and >2,000-character reviews; keeps the 1,000 most helpful positive + 1,000 most helpful negative (or a random sample: `--method random`) | `data/processed/pools/<game>.csv`, `data/processed/sample.csv` (with a `game` column), `data/processed/sample_review.xlsx` (one sheet per game), `results/sample_flow.json` |
| 3 | `python scripts\make_label_batches.py` | Splits the sample into batches of ID + text only (no recommendation, playtime or votes) | `data/label_batches/` |
| 4 | Labeling (see below) | Haiku labels each review with `prompts/story_relevance_v1.txt` | `data/labels/` |
| 5 | `python scripts\merge_labels.py` | Validates labels, joins them to the sample, writes summary tables | `data/processed/sample_labeled.csv`, `results/` |

Step 1 is the only one that has to run on your computer (Claude's workspace cannot reach Steam).

**Labeling options**
- In a Claude chat: Claude runs Haiku on each batch file and writes `data/labels/batch_XXX.labels.jsonl`.
- Through the API (reproducible, pay per token): set `ANTHROPIC_API_KEY`, `pip install anthropic`, run `python scripts\label_with_api.py`.

## Configuration

Everything is in `configs/experiment.yaml` (games, appids, counts, seed, word minimum, model, batch size).
`games` lists every game; collection (`--all-games`) and preprocessing use all of them by default
(pick some with `--games <name|slug|appid>`).
Raw files are named after the game, e.g. `data/raw/far_cry_5_negative.jsonl`.
Most values can also be overridden on the command line; run any script with `--help`.

## Sampling notes (for the paper)

- Source: Steam Web API `IUserReviewsService/GetAppReviews/v1` (no key). Valve retired the older
  `store.steampowered.com/appreviews/<appid>?json=1` endpoint in late October 2026; it now
  redirects to the store homepage, and the collector stops with a clear error if that happens.
- The API pages through reviews newest-first (`filter=recent`, code 1). The collector walks the
  **whole** list, and the selection is then made locally from that full pool.
- **Helpfulness ranking is done locally**, not by Steam: reviews are ranked by `votes_up` (the
  "N people found this review helpful" count), then by Steam's `weighted_vote_score`, then in a
  fixed random order (seed) for exact ties. Steam's own sort orders were not used because the
  default helpfulness order covers only a recent window (at most 100 negatives here), and the
  all-time "most helpful" order (`filter=3`) stopped after 1,209 of ~3,350 English negatives and
  is not monotone in either vote measure. `results/sample_flow.json` reports the vote count at the
  cutoff and how many selected reviews are tied there.
- `purchase_type=all` (code 1; Steam's default counts only Steam purchases).
  `filter_offtopic_activity=0` is still sent, but its effect could not be verified with the new API.
- The API silently ignores filter values it doesn't understand, so the collector checks that every
  review it receives has the requested recommendation and language, and stops if one doesn't.
- Author Steam IDs are never saved. Playtime and review counts are kept for analysis only.

## Tests

`python -m pytest tests`
