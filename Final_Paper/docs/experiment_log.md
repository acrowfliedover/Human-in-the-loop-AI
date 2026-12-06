# Experiment log

## 2026-12-05: pilot setup
- Scope: Detroit: Become Human (Steam appid 1222140, checked against the store name at collection time),
  English reviews, 1,000 positive + 1,000 negative.
- Label task v1 (`prompts/story_relevance_v1.txt`): story_related (yes / no / ambiguous),
  story_role (primary / secondary / none), story_valence, confidence, evidence excerpt.
- Model: Claude Haiku 5.5 (`claude-haiku-5-5`).
- Cleaning: drop duplicates, received-for-free, early-access, and reviews under 15 words.
- Sampling: full English pool collected, then uniform random sample per recommendation, seed 20261205.
- Note: Claude's cloud workspace cannot reach store.steampowered.com (blocked by its network proxy),
  so the collector is run locally.
- Pipeline tested end to end on synthetic data (deleted); offline unit tests pass.

## 2026-12-06: collector moved to the new Steam reviews API
- First collection run (2026-12-05) saved nothing: `store.steampowered.com/appreviews/<appid>?json=1`
  now answers every request with a 302 redirect to the store homepage (also in a normal browser).
  Developer reports date the retirement to about 2026-10-22; no Valve announcement found.
- Switched to `https://api.steampowered.com/IUserReviewsService/GetAppReviews/v1/` with
  arguments in `input_json`. Codes checked by hand against app 1222140:
  review_type 1 = positive, 2 = negative; filter 1 = newest by creation, 2 = by update;
  purchase_type 0 = Steam only, 1 = all, 2 = non-Steam; language via `languages: ["english"]`.
  Word values (e.g. `review_type: "negative"`) are silently ignored, so the collector now checks
  `voted_up` and `language` on every review and stops on a mismatch.
- Manual walk of English negatives (filter recent, purchase_type all): 35 pages, 3,352 unique reviews.
- New saved field: `refunded`.

## 2026-12-06: selection changed to most helpful reviews
- Decision (author): label the 1,000 most helpful positive and 1,000 most helpful negative reviews
  instead of a uniform random sample. `sampling.method: top_helpful` in the config; random sampling
  is still available with `--method random`.
- Ranking: `votes_up` desc, then `weighted_vote_score` desc, then seeded random order for ties,
  applied after cleaning (duplicates, free copies, early access, < 15 words removed).
- Why not Steam's sort: default order (filter 0) ranks by helpfulness only within a recent window
  (100 negatives max, `day_range` had no visible effect); filter 3 (all-time helpful) returned
  1,209 of ~3,350 English negatives, ordered by Steam's own unpublished ranking.
- Note for the paper: a helpfulness-ranked set is not representative of all reviews; it reflects
  what other players found useful and over-represents older, longer reviews.

## 2026-12-06: twelve more games collected
- Decision (author): choose games for having many story-related negative reviews, not by narrative
  award nominations. Games: Fallout 4 (377160), Far Cry 5 (552520), Dying Light 2 (534380),
  Borderlands 3 (397540), Metal Gear Solid V: The Phantom Pain (287700), Mass Effect Legendary
  Edition (1328670), Final Fantasy XV (637650), The Last of Us Part II Remastered (2531310),
  Mass Effect: Andromeda (1238000), Starfield (1716740), Forspoken (1680880),
  Dragon Age: The Veilguard (1845910). App IDs checked against store names before collecting.
- Note for the paper: games were selected on the presence of story complaints, so results describe
  story complaints within these games, not how common story complaints are in general.
- Raw files renamed from `<appid>_<type>` to `<game>_<type>` (e.g. `detroit_become_human_negative.jsonl`).
- Same collection settings as Detroit (all English reviews, newest first, all purchase types).
- Collection finished 2026-12-06 (UTC 10:51). English reviews saved (positive / negative):
  Fallout 4 211,023 / 52,444; Starfield 67,081 / 52,314; Dying Light 2 67,536 / 20,133;
  Borderlands 3 62,476 / 14,980; Far Cry 5 61,999 / 14,799; MGSV 56,329 / 5,139;
  Mass Effect LE 42,492 / 3,928; Dragon Age: The Veilguard 21,529 / 10,306;
  TLOU Part II Remastered 19,780 / 2,015; Final Fantasy XV 18,751 / 3,974;
  Mass Effect: Andromeda 8,292 / 3,091; Forspoken 3,068 / 1,643; Detroit 67,982 / 3,352.
  Total 896,456 (708,338 positive, 188,118 negative), 788 MB.
- 35 "stray" reviews (listed under the opposite recommendation, almost all edited after posting)
  were kept in the raw files and are removed in preprocessing.
- Interrupted runs: Borderlands 3 and Dying Light 2 lost one half-written page when the session
  ended; the collector now trims a partial last line and re-walks the list, so neither is missing reviews.

## 2026-12-06: samples built for all 13 games
- Rules unchanged (author confirmed): drop strays/non-English/duplicate IDs, empty, free copies,
  early access, < 15 words; then the 1,000 most helpful positive + 1,000 most helpful negative per
  game (votes_up, then weighted_vote_score, then seeded random). Seed 20261205.
- Result: 26,000 reviews (13 x 2,000) in `data/processed/sample.csv`; Detroit's 2,000 are identical
  to the earlier single-game run.
- Every game had at least 1,000 eligible reviews per side (tightest: Forspoken 1,131 negatives,
  TLOU Part II 1,390). Helpful-vote cutoff for negatives ranges from 1 (TLOU Part II) to 29
  (Fallout 4); see `results/sample_flow.json` for cutoffs and ties per game.
- 2,400 selected reviews exceed 3,000 characters and will be truncated for labeling (`max_chars`).

## 2026-12-06: maximum length added
- Decision (author): drop reviews over 2,000 characters (`preprocess.max_chars: 2000`), applied after
  the 15-word minimum and before selection, so no review needs truncating at labeling.
- Removed 12,194 negative and 16,334 positive reviews across the 13 games' cleaned pools.
- Every game still has at least 1,000 eligible reviews per side (tightest: Forspoken 1,038 negatives,
  TLOU Part II 1,269). Samples rebuilt: still 26,000 reviews; max length 2,000 chars, median 381.
- Forspoken's negative cutoff is now 0 helpful votes (96% of its eligible negatives are used).
