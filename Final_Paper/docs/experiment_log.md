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

## 2026-12-06: step 2 labeling prepared (not yet run)
- Decision (author): fewer, quantifiable fields. Per review:
  1. `story_weight`: integer 1-10 for how much the story drives the review (anchors 1 passing
     remark, 3 minor point, 5 one of the main points, 7 biggest single point, 10 entirely story),
     or -1 when the reviewer's story opinion clearly opposes their recommendation (recommends but
     criticises the story, or doesn't recommend but praises it). Mixed story opinions are not -1.
  2. `story_reason`: one main reason (craft, agency, emotional, expectations, completeness,
     values, other); single choice for easier analysis and human annotation.
  3. `evidence`: exact quote, at most 20 words.
  4. `weight_confidence`, `reason_confidence`: integers 1-10, for fields 1 and 2 only.
- Because -1 depends on the recommendation, the model now sees the Steam recommendation
  ("recommended" / "not recommended") with the ID and text. It still sees no game name,
  playtime or votes. Human annotators will need the recommendation too.
- Prompt `prompts/story_label_v1.txt`; script `scripts/label_step2.py` (same safeguards as
  step 1: strict JSON schema with enums, exact-ID check, range check, split-and-retry,
  single-review recheck when the evidence is not in the review, resumable batches).
  Config `step2`: gpt-6-luna, effort medium, 20 reviews per request, fixed shuffle (seed).
  Pilot = first 100 of the shuffled step 2 set; keep these out of the human validation sample.
- Offline checks: 12 unit tests pass; dry run with a stand-in model on the real data (100
  reviews, 8 games) caught a planted wrong quote and skipped finished batches on rerun.
- Decision (author): the model may give its own reason. New field `reason_other` (at most 6 words
  in the prompt, 8 accepted by the check): filled only when story_reason is "other", "" otherwise;
  the prompt asks to prefer a listed reason when one fits. The summary lists the most common
  "other" reasons, to spot a missing category. 13 tests pass; dry run with a stand-in model OK.

## 2026-12-06: step 2 labeling run (story_label_v1, all 7,200)
- Run without a pilot (author's decision). 7,200/7,200 labeled, 0 failures, 549 requests,
  tokens in/out 1,954,746 / 1,185,913 (about $0.79 at $0.10 / $0.50 per 1M). Evidence check
  re-labeled 34 reviews; 2 quotes still not exact (the model censored a swear word).
- story_weight: -1 (story opinion opposes the recommendation) 1,160 (16.1%): recommended 22.7%,
  not recommended 9.5%. Mean of the 1-10 scores 5.65 (negative 6.15, positive 5.07). Scores
  cluster on the prompt's anchors (3: 1,371; 5: 1,119; 7: 777; 10: 742).
- story_reason: craft 4,304 (59.8%), emotional 942, values 580, expectations 547, agency 488,
  completeness 263, other 76 (1.1%; recurring: cutscene-heavy / movie-like format, lore and
  world-building, generic story enjoyment).
- Face validity by game: Borderlands 3 positive 74.9% opposed (likes game, dislikes story);
  Detroit negative 32.0% opposed (port problems, story praised); TLOU Part II highest weight
  (negative mean 8.06) and most values reasons (negative 30%); FFXV most completeness reasons
  (negative 19%); Detroit positive agency 43%.
- By-eye check of 24 random labels: weights plausible; reasons mostly plausible, but "craft"
  absorbs generic verdicts with no specific reason ("Rubbish story", "the story is amazing").
  Some reviews are not in English despite Steam's language tag (e.g. a Spanish one).
  Self-reported confidence is high overall (weight: 78% at 8-10); a joke review got 4.

## 2026-12-06: step 2 prompt v2 prepared (not yet run)
- Decision (author), after the v1 run: add a "general" reason, avoid score clusters on the anchor
  points, and judge confidence more harshly. Prompt `prompts/story_label_v2.txt`:
  - story_weight is now the estimated share of the review's content about the story, in tenths
    (1 = under 10% ... 10 = 90-100%), with every value defined and an instruction not to round
    towards particular values. The -1 rule is unchanged.
  - New reason "general": a verdict on the story with no specific reason ("great story",
    "the story sucks"). "craft" now requires the reviewer to name what is good or bad.
  - Confidence is defined as how many of 10 careful annotators would agree (weight: within 1
    point and the same -1 decision; reason: same reason), judged strictly ("give a high value only
    when you are genuinely sure, and do not default to high confidence"). Decision (author): no
    case-specific rules or target ranges, so confidence follows from the rest of the prompt
    (a draft with caps for sarcasm, non-English, close second reasons etc. was dropped before
    any run).
  - Evidence must not censor words (the 2 v1 mismatches were censored quotes).
- Output names now carry the prompt version: step2_labeled_v1.* and step2_label_summary_v1.json
  hold the first run; v2 writes *_v2.*. Config step2.prompt = story_label_v2. 13 tests pass;
  dry run with a stand-in model OK.

## 2026-12-06: step 2 labeling run (story_label_v2, all 7,200) and comparison with v1
- 7,200/7,200 labeled, 0 failures, 566 requests, tokens in/out 2,102,793 / 1,478,293 (about
  $0.95). Evidence check re-labeled 35 reviews; 3 quotes still not exact (small edits, no
  censoring).
- Score spread: the anchor clusters are gone. Counts 1-10: 192, 771, 1,173, 976, 712, 557, 377,
  407, 350, 667 (v1 had spikes on 3/5/7/10). The remaining bump at 10 is short reviews that are
  almost only about the story (median 42 words vs about 110 for other scores). Mean of the 1-10
  scores 5.14 (v1 5.65); v1 and v2 scores agree closely (Spearman 0.85, 73% within 1 point,
  v2 about 0.5 lower on average). Shorter reviews get higher weights (6.1 for under 44 words,
  4.7 for over 209).
- -1 (opposed): 1,018 (14.1%; v1 16.1%): recommended 20.3%, not recommended 8.0%. 876 reviews are
  -1 in both runs, 284 only in v1, 142 only in v2. By eye, the switches are borderline cases
  (a recommended review with a minor or mixed story complaint), and some v1 -1s were wrong (a
  negative review criticising the dialogue). Reviews that are recommended and contain an explicit
  "bad story" phrase are -1 in 72% of cases.
- story_reason: craft 3,290 (45.7%), general 1,349 (18.7%), emotional 699, values 574, agency
  513, expectations 482, completeness 245, other 48 (0.7%). "general" mostly takes v1 "craft"
  labels (1,100 of 1,349), as intended; when v2 is not "general", it gives the same reason as v1
  for 88% of reviews. "general" is more common in short reviews (28% under 44 words, 12-15% over
  128).
- Confidence: lower and wider than v1. Weight confidence at 8-10 is 45% (v1 78%), mean 7.43;
  reason confidence mean 7.81, still mostly 7-9. It is informative: agreement with the v1 label
  rises with v2 confidence (weight within 1 point and same -1 decision: 49% at confidence 5,
  64% at 6, 69% at 7, 76% at 8, 84% at 9, 92% at 10; same reason, excluding "general": 72% at 6,
  79% at 7, 92% at 8, 99% at 9). Weight confidence is U-shaped over the score: highest for
  -1 and the extremes (10: 8.8), lowest in the middle (5: 6.7). Caveat: v1-v2 agreement measures
  model self-consistency, not agreement with humans.
- By-game patterns hold from v1: Borderlands 3 positive 70.4% opposed; Detroit negative 29.3%
  opposed and positive agency 46%; TLOU Part II highest weight (negative 7.58) and values (negative
  29%), positive emotional 36%; FFXV completeness 18% / 13%, positive emotional 32%; ME Andromeda
  positive expectations 26%. "general" is most common in Far Cry 5 positive (38%) and Borderlands 3
  positive (28%).
- Limitation to note: -1 replaces the score, so opposed reviews have no story_weight.

## 2026-12-08: human validation sample and forms
- Decision (author): 12 reviews per game (96 in all), half low and half high model confidence,
  picked at random within each group; 3 forms, each with 4 reviews per game. The author will
  choose the number of raters per form. Annotators answer the step 2 questions, evidence included
  for now (the author may drop it later).
- Implementation (`scripts/make_validation_forms.py`, config `human_validation`):
  - confidence = min(weight_confidence, reason_confidence); low <= 6 (1,501 of 7,200), high >= 8
    (2,735); 7 is not drawn, so the groups are clearly apart. Sampled low reviews: mean weight
    confidence 6.1, reason 6.8; high: 8.5 / 8.6.
  - Each form gets one review from every game x recommendation x confidence cell (32 per form);
    seed 20261208; reviews that do not look English are excluded. In the sample the model gave
    -1 to 16.7%, and reasons craft 47, general 20, emotional 9, values 8, agency 6,
    completeness 4, other 1, expectations 1.
  - Annotators see the recommendation and the text (BBCode tags removed), not the game, model
    labels or confidence. The model's -1 is asked as its own yes/no question, and the 1-10 share
    is asked for every review. Item codes ([A01]...) link responses to
    `data/human/validation_key.csv`. Two instructed-response attention checks per form.
  - `forms/build_validation_forms.gs` (Google Apps Script) creates the forms, their response
    sheets and the Prolific URL with `{{%PROLIFIC_PID%}}` pre-filled. Checked with a mock of
    the Forms API in Node (no errors; 32 reviews, 2 attention checks per form). Not yet run in
    Google. Estimated 50 minutes per form (3,300-4,000 words of reviews).
  - 17 tests pass.
- Decision (author): no evidence question for annotators. Config `human_validation.ask_evidence:
  false` (true restores question 4); consent and instructions adapt. Estimated time per form drops
  from 50 to 40 minutes. Forms script regenerated (same sample); mock run: 3 questions per
  review, no evidence field. 17 tests pass.
- Decision (author): half the reviews by using 4 games instead of 8: The Last of Us Part II
  Remastered, Dragon Age: The Veilguard, Borderlands 3, Final Fantasy XV (author's choice from a
  pros/cons comparison; Veilguard replaced the suggested Detroit). Config `human_validation.games`.
  Same design and seed: 48 reviews, 3 forms x 16, each form one review per game x recommendation x
  confidence cell. Model labels in the sample: -1 for 4 of 48 (3 Borderlands 3, 1 Veilguard);
  reasons craft 20, general 10, values 10, emotional 3, expectations 3, completeness 2.
  Estimated 25 minutes per form.
- Prolific compliance (from Prolific's sensitive-content guidance, read 2026-12-08): added a
  debrief page before Submit; the consent page now says answers are compared with an AI model's
  labels (so no deception and no Deception filter), and carries a specific content warning.
  Content scan of the 48 reviews: profanity 3, LGBTQ+ comments 8 (one mocks transgender people,
  C03), Israel-Palestine / Holocaust references 1 (A09), plot violence 13, no slurs or sexual
  content. Prolific label: "Exposure to explicit or disturbing content" with keywords; Harmful
  Content filter on. Text for Prolific in docs/prolific_setup.md. 18 tests pass; mock run OK.

## 2026-12-09: human validation results (Prolific, 3 forms x 3 raters)
- Data: 9 participants, 3 per form (one more Form A visitor declined consent and is excluded),
  48 reviews x 3 judgements. All passed both attention checks; no missing answers. Prolific IDs
  are blank in the exports. Comments: "a very challenging study"; one noted that several
  reasons often apply to one review.
- `scripts/analyze_validation.py` (alpha implementation checked against Krippendorff's
  published example: nominal 0.743, interval 0.849) and `scripts/plot_validation.py`.
  95% bootstrap CIs resample reviews.
- Human-human reliability (Krippendorff's alpha): opposed 0.64 [0.37, 0.84]; story share 0.31
  [0.11, 0.50]; reason 0.23 [0.11, 0.34]. Raw pairwise agreement: opposed 90%, reason 42%,
  share within 1 point 48%.
- AI vs humans, same reviews: AI-human pairs agree as often as human-human pairs on every
  question (opposed 87% vs 90%, reason 49% vs 42%, share within 1: 52% vs 48%; all differences'
  CIs include 0). Adding the AI as a 4th judge raises alpha for reason (0.27) and share (0.36)
  and lowers it for opposed (0.53). AI vs human majority: opposed 88% (42/48); reason 59% of the
  37 reviews with a 2-of-3 majority (11 reviews had three different human reasons; 12 had all
  three the same). Share: Spearman AI vs human mean 0.58 [0.35, 0.75]; leave-one-out MAE vs the
  other humans: AI 2.21, human 2.34.
- Rater A1 (Form A) gave shares that correlate negatively with both other Form A raters
  (-0.54, -0.31) and the AI (-0.68): likely a reversed scale. Rule: flag a rater whose shares
  correlate negatively with every other rater of the form (only A1). Without A1's shares:
  human alpha 0.49 [0.27, 0.67], within 1 point human-human 54% vs AI-human 56%, Spearman AI vs
  human mean 0.70. Raters also differ in scale level (mean share 2.3 to 7.1).
- The opposed question was misread by some raters: in 3 of the 6 AI-majority disagreements,
  a negative review that also criticises the story (C07, C12, C15) was marked "opposed" by 2-3
  humans; by the definition it is not. Form C raters said "opposed" for 19-31% of reviews vs
  6-12% on forms A and B. Human labels are not a gold standard here.
- Reasons: the AI uses "values" more than humans (AI 10 of 48, human majority 2); humans use
  "craft" broadly. Human "Other" answers (5 of 144): "No mention of the story" (2), "short length
  and pacing", and two saying the review mixed craft/values/emotional.
- Confidence: on every question AI-human agreement is higher in the high-confidence half
  (reason 54% vs 44%, opposed 90% vs 83%, share within 1: 60% vs 45%), but each difference's CI
  includes 0. Human-human agreement barely differs between the halves, so low model confidence
  did not mark reviews that humans found harder. Routing: sending the 24 least confident labels
  to humans finds 18 of the 27 reviews where the AI disagrees with the humans on any question,
  vs 13.5 expected at random (hypergeometric p = 0.01); per question the gain is similar but not
  significant alone (reason 10/15, share 11/17, opposed 4/6).
- By game: reason agreement highest for Borderlands 3 (AI-human 69%, human-human 61%) and lowest
  for The Last of Us Part II (36% / 28%); the AI's share is higher than the human mean for
  Borderlands 3 (+2.0) and TLOU II (+1.2).
