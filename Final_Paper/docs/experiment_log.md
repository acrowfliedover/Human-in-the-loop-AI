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

## 2026-12-06: step 1 screen prepared (not yet run)
- Two-step labeling (author's decision): step 1 screens all 26,000 sampled reviews for any
  story / narrative / value content with a deliberately low threshold ("made me cry" counts);
  step 2 labels only the reviews that pass.
- Prompt `prompts/story_screen_v1.txt`; script `scripts/screen_with_api.py`.
  Model claude-haiku-5-5, effort low, structured JSON output (review_id, story_related, cue),
  50 reviews per request in a fixed shuffled order (games and recommendations mixed),
  input = review ID + text only. Replies are checked for exactly the requested IDs; failed
  requests are split and retried.
- SDK upgraded to anthropic 2.17.0 (sampling parameters such as temperature are no longer
  accepted; effort is the control).
- Waiting on API credentials on this machine.
- Provider switched to OpenAI (the author's organization does not allow Anthropic API keys yet).
  Model `gpt-6-luna` (OpenAI pricing page, 2026-12-06: $0.10 input / $0.50 output per 1M tokens,
  "most efficient model for focused, high-volume tasks"), Responses API with strict JSON-schema
  output, reasoning effort low. Same prompt and checks; labels saved under
  data/labels/story_screen_v1/gpt-6-luna/. The Anthropic path stays available (--provider anthropic).
- OpenAI SDK installed as 2.54.0 (litellm in this environment requires < 3).

## 2026-12-06: step 1 pilot (prompt v1) and stricter prompt v2
- Pilot v1: first 200 reviews of the shuffled sample, gpt-6-luna, effort low. 200/200 labeled,
  0 failures, 4 requests, tokens in/out 29,377 / 5,126 (projected about $0.72 for 26,000).
  Story-related 129/200 (64.5%): negative 52/91, positive 77/109. Every cue is an exact excerpt
  (one differs only by BBCode tags). Outputs: *_pilot_v1.* in data/processed and results.
- By-eye check: no clear misses among the 71 false labels (two borderline: voice acting alone;
  "lack of content in chapter 2"). About 6 of the 129 true labels were weak: memes and quoted
  lines, a joke about a character, a side quest mentioned without comment, story length stated
  neutrally, dialogue pauses, a creature-design reference.
- Decision (author): the story link was too weak and more reviews passed than expected, so the
  screen is tightened. Prompt `prompts/story_screen_v2.txt`: true only when the reviewer judges or
  reacts to the narrative itself (story, characters, writing, choices, emotional reaction to the
  story, themes/values, social messages, narrative-experience judgements, comparisons). Incidental
  mentions, memes/quotes/name-drops, quests judged only as gameplay, voice acting or cutscene
  presentation alone, design references, nostalgia or personal anecdotes, and generic praise
  without the story named as the reason are now false. Examples in the prompt are generic, not
  taken from the pilot reviews.
- `screen_with_api.py --prompt` selects the version (default story_screen_v2); pilots write
  *_pilot_<v1|v2>.* so both stay. Pilot v2 re-labels the same first 200 reviews for a direct
  comparison (note: v2 was written after reading these 200, so this check is in-sample).

## 2026-12-06: step 1 pilot v2 compared with v1 (same 200 reviews)
- Pilot v2: 200/200 labeled, 0 failures, 4 requests, tokens in/out 30,489 / 6,258.
  Story-related 107/200 (53.5%; v1 64.5%): negative 49/91 (v1 52), positive 58/109 (v1 77).
- Agreement: 176/200. 23 dropped (v1 true -> v2 false), 1 added.
- Dropped, by eye: about 19 correct drops (memes and quoted lines, song lyrics, character jokes,
  a side quest mentioned without comment, dialogue pauses, nostalgia/personal anecdote, generic
  "greatest trilogy", atmosphere/fear without story, "cut content" about the game in general).
  About 3-4 questionable: "nice nuggets of story ... very few dialogue options" (FFXV, neg);
  "I didn't pay $70 for a movie like game" after skipping many cutscenes (Forspoken, neg);
  "rushed and incomplete ... story may take 5 to 8 hours" (FFXV, neg); "Was Garrus your best bro
  and Tali your little sister?" (ME LE, pos).
- The one added review (Starfield, neg, 154476841) is a labeling error: its cue was copied from
  another review in the same request (Mass Effect: Andromeda, 78101330). The ID check confirms
  every ID comes back but not that each label belongs to its review. 3/107 v2 cues are not exact
  excerpts: this one, plus two harmless (an ellipsis paraphrase, a trailing-punctuation difference).
- Decision (author): prompt v2 is good enough; run it on all 26,000 reviews (no v3).
- Added a cue check to `screen_with_api.py` (prompt unchanged): after the batches, every true label
  whose cue is not in its own review (BBCode, curly quotes, '...' gaps and edge punctuation
  allowed) is labeled again in a request of its own; that answer replaces the batch answer and is
  saved in recheck.jsonl with the original batch label. `rechecked` column added to the outputs.
  Offline test on the pilot labels: flags only 154476841 in v2, none in v1.

## 2026-12-06: full step 1 screen (prompt v2) and game selection
- Full run: 26,000/26,000 labeled, 0 failures, 536 requests, tokens in/out 4,348,812 / 770,848.
  Cue check re-labeled 147 reviews one at a time: 10 became false, 137 stayed true.
  Story-related 13,845 (53.3%): negative 6,415/13,000, positive 7,430/13,000.
- Story-related per game (positive | negative, of 1,000 each): Detroit 808 | 497; DA Veilguard
  707 | 795; Forspoken 701 | 535; TLOU Part II 682 | 694; Borderlands 3 656 | 525; ME Andromeda
  645 | 582; FFXV 596 | 498; Far Cry 5 551 | 543; ME Legendary 500 | 58; Dying Light 2 477 | 435;
  MGSV 415 | 499; Fallout 4 383 | 405; Starfield 309 | 349.
- Decision (author): keep only games with at least 450 story-related reviews on each side, and
  discard the rest. Excluded: Dying Light 2, MGSV, Starfield, Fallout 4, ME Legendary Edition.
  Their raw files, pools and logs (690 MB), the 13-game versions of the sample/screen files, and
  the v1/v2 pilot files were moved (author's choice: archive, not delete) to
  E:/Human-in-the-loop-AI_archive/Final_Paper (outside the repo; MANIFEST.json lists every file).
  The label batch files stay in data/labels as the record of the API run (they mix all 13 games).
- Project files now cover the 8 kept games: sample.csv 16,000 rows (the kept rows are identical to
  the original), sample_review.xlsx 8 sheets, sample_flow.json, config `games` (5 moved to
  `excluded_games`), screen outputs rebuilt with --merge-only (10,015 story-related).
- Decision (author): step 2 uses exactly 450 per game and side, the most helpful story-related
  reviews (lowest helpful_rank): `scripts/select_step2.py` -> data/processed/step2_reviews.csv,
  7,200 reviews. Helpful-rank cutoffs range from 556 (Detroit positive) to 912 (Detroit and FFXV
  negative).
