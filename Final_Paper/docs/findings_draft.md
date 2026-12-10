# Findings and Paper Plan (draft, 2026-12-09)

Working notes for the final paper. Every number comes from files in this repository:

- `results/step2_label_summary_v2.json` and `data/processed/step2_labeled_v2.csv` (LLM labels);
- `results/validation_analysis.json` and `results/validation_tables.xlsx` (human validation);
- `docs/experiment_log.md` (pipeline facts).

Square brackets are 95% bootstrap confidence intervals, resampling reviews.

---

## Part 1. Human validation: analysis

### 1.1 Data

- 9 Prolific participants, 3 per form. One more visitor declined consent and is excluded.
- 48 reviews from 4 games (The Last of Us Part II Remastered, Dragon Age: The Veilguard, Borderlands 3, Final Fantasy XV), each judged by 3 people: 144 judgements per question.
- Every form has one review from each game × recommendation × model-confidence cell:
  - low confidence: min(weight, reason confidence) ≤ 6;
  - high confidence: ≥ 8.
- All participants passed both attention checks, and no answers are missing.
- Annotators saw the review text and the Steam recommendation. They did not see the game, the model's labels or its confidence.
- Two participant comments are worth quoting: "a very challenging study", and that several reasons often apply to one review.

### 1.2 Agreement among humans, and between the AI and humans

| Question | Human–human pairs agree | AI–human pairs agree | Difference (AI − human) | Human Krippendorff's α |
|---|---|---|---|---|
| Story opinion opposes the recommendation (yes/no) | 90% [83, 96] | 87% [79, 94] | −3.5 pts [−12, +3.5] | 0.64 [0.37, 0.84] |
| Main reason (7 + Other) | 42% [33, 53] | 49% [40, 58] | +6.9 pts [−2, +15] | 0.23 [0.11, 0.34] |
| Story share 1–10, within 1 point | 48% [40, 56] | 52% [42, 63] | +4.4 pts [−8, +16] | 0.31 [0.11, 0.50] (interval) |
| Story share, mean absolute difference | 2.56 points | 2.46 points | −0.10 [−0.59, +0.40] | |

- **AI–human vs human–human.** The AI agrees with a human as often as two humans agree with each other, on every question. No difference is statistically distinguishable from zero.
- **The AI as a fourth judge.** Adding the AI's labels changes α as follows:
  - reason: 0.23 → 0.27;
  - story share: 0.31 → 0.36;
  - opposed: 0.64 → 0.53.

  The AI's opposed labels diverge from humans mainly on reviews that humans misread (see 1.3).
- **AI vs the human majority (2 of 3):**
  - Opposed: 88% (42 of 48) [77, 96].
  - Reason: 59% [43, 76] of the 37 reviews with a majority. On 11 reviews all three humans chose different reasons; on 12 all three agreed.
- **Story share:**
  - The AI's score correlates with the human mean at Spearman 0.58 [0.35, 0.75] (44 reviews; the model gave −1 instead of a score for 4).
  - Leave-one-out: the AI is 2.21 points from the other two humans' mean, and a human is 2.34.
  - The AI scores 0.5 points higher than the human mean on average [−0.2, +1.3].

### 1.3 Quality of the human labels

**One rater likely reversed the scale.**
- Rater A1's story shares correlate negatively with both other Form A raters (Spearman −0.54 and −0.31) and with the AI (−0.68).
- Rule, fixed before recomputing: flag a rater whose shares correlate negatively with every other rater on the form. Only A1 is flagged.
- Without A1's shares:
  - human α rises from 0.31 to 0.49 [0.27, 0.67];
  - within-1 agreement is 54% for human pairs vs 56% for AI–human pairs;
  - the AI–human Spearman rises from 0.58 to 0.70 [0.49, 0.84].
- A1's other answers are kept. Report both versions.

**Raters use the scale at different levels.**
- Mean story share per rater ranges from 2.3 to 7.1.
- Removing each judge's own average does not raise α (0.27 with all raters, 0.50 without A1). Raters disagree about which reviews are more story-focused, not only about where they sit on the scale.

**The opposed question was misread.**
- The AI and the human majority disagree on the opposed question for 6 reviews.
- In 3 of them (C07, C12, C15), a reviewer who does not recommend the game also criticises its story. By the definition that is *not* opposed, yet 2–3 humans said it was.
- Form C raters answered "opposed" for 19–31% of reviews, against 6–12% on forms A and B.
- The question wording ("go against their recommendation") is ambiguous to lay annotators.

**Reason categories are used differently.**
- The AI picked "values" for 10 of 48 reviews; the human majority picked it for 2. Humans file many of these under "craft".
- Humans chose "Other" 5 times out of 144:
  - "No mention of the story" (2);
  - "short length and pacing";
  - two notes that the review mixes craft, values and emotional reasons.

**Implication.** The majority human label is a noisy reference, not ground truth. The fair comparison is the AI against the same yardstick as a human annotator.

### 1.4 Model confidence

**Agreement by confidence half** (24 reviews each):

| | Low confidence | High confidence | High − low |
|---|---|---|---|
| AI–human, reason | 44% | 54% | +9.7 pts [−9, +27] |
| AI–human, opposed | 83% | 90% | +6.9 pts [−9, +24] |
| AI–human, share within 1 | 45% | 60% | +15.4 pts [−4, +36] |
| Human–human, reason | 39% | 46% | +6.9 pts [−14, +27] |
| Human–human, opposed | 89% | 92% | +2.8 pts [−11, +16] |
| Human–human, share within 1 | 50% | 46% | −4.2 pts [−20, +11] |

- **Direction.** The AI agrees with humans more often on every question when it is confident. Each difference alone is within noise at n = 24.
- **Human difficulty.** Human–human agreement hardly changes between the halves. Low model confidence marks reviews where *the model* may be off, not reviews that humans find harder.
- **Field-level confidence is weak:**
  - reason confidence vs AI–human reason agreement: Spearman 0.20;
  - weight confidence vs AI–human weight difference: −0.10.

**Routing simulation.** Rank the 48 reviews by model confidence, least confident first, and send the first k to humans. Ties are broken at random, averaged over 200 orders.

| What counts as an AI error (vs the human majority) | Errors | Found in the least confident 24 | Random expectation | p (hypergeometric) |
|---|---|---|---|---|
| Any question | 27 | 18 (67%) | 13.5 | 0.01 |
| Reason | 15 | 10 | 7.5 | 0.11 |
| Story share (> 1 point from the human median) | 17 | 11 | 8.5 | 0.11 |
| Opposed | 6 | 4 | 3 | 0.33 |

- **Overall result:** sending the least confident half to humans finds two thirds of the reviews where the AI disagrees with people, against half by random selection.
- **Caveats:**
  1. The sample was stratified 50/50 by confidence. In the full 7,200 reviews, low confidence covers 21% (1,501), high 38% (2,735) and the middle (7) 41%. Rates for the full set would need reweighting.
  2. "Error" means disagreement with a noisy human majority.
  3. The per-question gains are not significant on their own.

### 1.5 By game

| Game | AI–human reason | Human–human reason | AI–human opposed | Human–human opposed | AI share − human mean |
|---|---|---|---|---|---|
| Borderlands 3 | 69% | 61% | 81% | 83% | +2.0 |
| Dragon Age: The Veilguard | 42% | 33% | 92% | 100% | +0.2 |
| Final Fantasy XV | 50% | 47% | 83% | 89% | −0.8 |
| The Last of Us Part II | 36% | 28% | 92% | 89% | +1.2 |

The reason is hardest to agree on for the most divisive, theme-heavy game (The Last of Us Part II), for humans as well as for the AI.

Figures:
- `results/figures/validation_agreement.png`: agreement, human pairs vs AI–human pairs.
- `results/figures/validation_routing.png`: routing curve.

---

## Part 2. Findings by research question

The research questions follow `docs/paper_outline.md`. RQ1–RQ3 come from the LLM labels of 7,200 story-related reviews (8 games × 450 per side). Each section states how far the human validation supports it.

### RQ1: How much of a story-related review is about the story?

- **Negative vs positive reviews:**
  - Story weight is higher in negative reviews: mean 5.54 vs 4.67 on the 1–10 share scale, among reviews whose story opinion does not oppose the recommendation (Mann–Whitney p < 10⁻⁴⁰).
  - The story is at least half the review (weight ≥ 6) in 44.8% of negative vs 30.5% of positive reviews.
- **By game:**
  - Negative-review means range from 3.9 (Forspoken) to 7.6 (The Last of Us Part II).
  - The most story-focused games are The Last of Us Part II and Detroit: Become Human (negative 7.6 / 6.8; positive 6.0 / 7.0).
- **Length and playtime:**
  - Shorter reviews carry higher weights.
  - Playtime at the time of review is barely related to weight: Spearman −0.03 pooled, and between −0.18 (Borderlands 3) and 0.14 (Detroit) within games.
  - Note: `docs/paper_outline.md` says ρ ≤ 0.09, which is wrong for Borderlands 3 and Detroit; correct it when writing.
- **Validation:**
  - The AI's share correlates 0.58 with the human mean (0.70 without the reversed-scale rater).
  - It is as close to a human as humans are to each other.
  - Story share is the noisiest judgement even among people (α 0.31–0.49).
  - The *ordering* of games and sides is supported. Exact levels are not, since raters use the scale at different levels.

### RQ2: What reasons do reviewers give for their story opinions?

| Reason | Negative reviews | Positive reviews |
|---|---|---|
| craft | 55.1% | 36.3% |
| general verdict | 13.8% | 23.7% |
| values | 11.0% | 4.9% |
| agency | 6.0% | 8.2% |
| expectations | 5.7% | 7.7% |
| emotional | 4.3% | 15.1% |
| completeness | 3.3% | 3.5% |
| other | 0.8% | 0.6% |

- **Overall pattern:** negative story opinions centre on craft (plot, writing, characters). Positive ones more often give a plain verdict or name emotional impact.
- **Game profiles:**

  | Game | Notable reasons |
  |---|---|
  | The Last of Us Part II | values in 29% of negative reviews; emotional in 36% of positive |
  | Detroit | agency in 46% of positive reviews |
  | Final Fantasy XV | completeness in 18% of negative and 13% of positive; emotional in 32% of positive |
  | Mass Effect: Andromeda | expectations in 26% of positive reviews |
  | Forspoken | craft in 74% of negative reviews |
- **Validation:**
  - Reason is the hardest judgement for people: human α 0.23, and only 42% of human pairs agree.
  - The AI matches the human majority 59% of the time when a majority exists.
  - The AI over-assigns "values" relative to humans (10 vs 2 of 48). The values shares above, especially for The Last of Us Part II and Dragon Age: The Veilguard, are likely upper bounds.
  - The coarse contrast (craft dominates negatives; emotional and general are more common in positives) is the safest claim.

### RQ3: How often does the story opinion oppose the recommendation?

- **Overall:** 14.1% of story-related reviews (1,018 of 7,200): 20.3% of positive reviews (730 of 3,600) (recommend the game, criticise the story) vs 8.0% of negative ones (do not recommend, praise the story).
- **Concentrated in specific games:**
  - Borderlands 3 positive reviews: 70% ("great gameplay, bad story");
  - Detroit negative reviews: 29% (story praised, PC port or price criticised).
- **Validation:**
  - Opposed is the most reliable judgement (human α 0.64, pairwise agreement 90%).
  - The AI matches the human majority on 88% of reviews.
  - Some of the disagreement is human misreading of the question (1.3).
  - Only 4 of the 48 validation reviews were labelled opposed by the AI, so the check rests on few positive cases.

### RQ4: Can LLM labels stand in for human annotators, and does confidence direct human checks?

- **Agreement:** on all three questions the AI agrees with humans as often as humans agree with each other (1.2). Within the precision of a 48-review study, it behaves like an additional annotator.
- **Reliability is moderate, even among humans:**
  - the opposed decision is moderately reliable (α 0.64);
  - story share and reason are not (α 0.23–0.49).

  These label definitions are hard for crowd workers. A single human label is no more trustworthy than the AI's.
- **Confidence routing:** sending the least confident half of the AI's labels to humans finds 18 of the 27 reviews where it disagrees with the human majority, against 13.5 expected at random (p = 0.01). The per-question effects point the same way but are not significant alone. Confidence flags model-specific uncertainty, not reviews that humans also find hard.
- **Cost:** labeling 7,200 reviews cost about $0.95, and the step 1 screen of 26,000 about $0.82 (from token counts at $0.10 / $0.50 per 1M tokens). Human validation of 48 reviews needed 9 participants at about 25 minutes each.

---

## Part 3. How to write the paper (ASONAM short paper, LNCS, 8 pages including references)

### Framing

**Story.** LLMs can measure how players judge game stories at scale, and they disagree with people about as much as people disagree with each other. Model confidence helps decide where to spend scarce human checks.

**Lead with the human-in-the-loop contribution (RQ4)**, which suits the course and is the stronger methodological result. Use RQ1–RQ3 as the substantive case study, reported with the validation-adjusted caveats above.

### Section plan and page budget

| Section | Pages | Content |
|---|---|---|
| Abstract | ~0.2 | Problem, two-step LLM pipeline, 7,200 reviews, 48-review human check. Headline numbers: AI ≈ human agreement; opposed 20% of positive reviews; routing finds 2/3 of disagreements in half the reviews. |
| 1 Introduction | ~0.8 | Why story reception matters; why recommendations and keyword counts can't show it; LLM labeling needs validation and a way to target human checks. RQ1–RQ4. Three contributions (pipeline, descriptive evidence, validation and routing). Associations only. |
| 2 Background | ~0.8 | Steam and game-review studies; narrative engagement; LLMs as annotators and the need for validation; HITL routing and verbalized confidence. Each paragraph ends with the gap. References from `docs/paper_outline.md`. |
| 3 Method | ~1.6 | 3.1 Data and game selection (state the selection-on-outcome caveat). 3.2 Step 1 screen. 3.3 Step 2 labels (table of fields). 3.4 Human validation design: stratified sample, Prolific, blind to model output, attention checks, consent, warnings, debrief. 3.5 Measures: Krippendorff's α, pairwise agreement, majority, routing, bootstrap. |
| 4 Results | ~2.6 | 4.1 RQ4 first: Fig. 1 (agreement) and Fig. 2 (routing), plus the label-quality findings. 4.2 RQ1: weight by side and game (small table or dot plot). 4.3 RQ2: reasons table. 4.4 RQ3: opposed share by game. Each paragraph carries its validation caveat. |
| 5 Discussion and conclusion | ~0.9 | So what; recommendations for researchers (validate with a stratified sample, compare AI against human–human agreement, route by confidence, pilot the question wording); limitations; future work; positive close. |
| References | ~0.9 | About 15–20 entries. |

### Figures and tables (6 at most)

1. **Table 1:** games, sample counts and the step 2 fields. Combine to save space.
2. **Fig. 1:** `results/figures/validation_agreement.png` (exists).
3. **Fig. 2:** `results/figures/validation_routing.png` (exists).
4. **Table 2:** reasons by recommendation (Part 2, RQ2), plus one line per game's distinctive reason.
5. **Fig. 3 (to make):** story weight and opposed share by game × side. Two small panels, or one dot plot with both measures as separate panels (never a dual axis).
6. Optional **Table 3:** confidence halves (1.4).

### Limitations to state

1. **Game selection:** the games were chosen for many story complaints. Results describe story opinions within these games, not prevalence.
2. **Sample:** only the most helpful English Steam reviews, which skews toward older and longer reviews.
3. **Model and prompt:** one model family and one prompt, revised once after a full run on the same data.
4. **Validation size and quality:**
   - 48 reviews, 4 games and 9 lay raters give wide intervals;
   - one rater likely reversed the scale;
   - the opposed question was misread by some raters;
   - the human majority is not ground truth.
5. **Stratified validation sample:** routing figures need reweighting for the full population.
6. **The −1 design:** opposed reviews carry no story weight.
7. **Associations only:** no causal claims about player opinion.

### Future work

- Expert adjudication of the disputed reviews.
- Clearer wording of the opposed question, and a tested-and-refined reason taxonomy, e.g. merging general and craft.
- More models, and model disagreement as a second uncertainty signal.
- Games with praised narratives.
- Change over time, such as patches and review bombing.

### Optional analyses that would strengthen the paper (about 1 hour each)

1. **Adjudication.** The author labels the ~27 reviews where the AI and the humans disagree, as a tie-breaker. This gives a cleaner reference for the opposed question in particular.
2. **Coarser reasons.** Merge reason categories (e.g. general + craft, or a 4-way grouping) and recompute agreement. If agreement rises sharply, the taxonomy is too fine.
3. **Fig. 3** for RQ1/RQ3 from the 7,200 labels.

### Remaining schedule (paper due Fri 12/11, 9 pm PST)

- **Wed 12/9:** fix the framing; make Fig. 3; optionally adjudicate.
- **Thu 12/10:** write Method and Results, then Introduction and Background.
- **Fri 12/11:** abstract, discussion, references, and a page-limit check in the LNCS template.
