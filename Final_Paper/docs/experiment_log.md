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
