# Final Paper: Discussion Notes and Planning Decisions

Reference notes from planning discussions with Claude (Dec 5, 2026). These notes record what was discussed and recommended. Items marked **OPEN** still need a decision.

---

## 1. Deadlines and deliverable format

- **Outline due:** Sun 12/6, 9:00 pm PST
- **Full paper due:** Fri 12/11, 9:00 pm PST
- **Target venue format (from proposal):** ASONAM Research Track short paper, Springer LNCS template, 8 pages max including references. This is a strong reason to keep the scope narrow.

### Required outline sections (from course instructions)

- **Abstract:** problem, method, findings
- **Introduction:** the research question and why it is important
- **Background:** what others have done relevant to the research question, and why it is insufficient
- **Methodology:** the method/approach used to contribute to the research question
- **Findings/results:** results of the analysis/data
- **Conclusions & Recommendations:** the "so what", limitations, future research; end with a positive statement
- **References**
- Style note: don't describe the journey of discovery; succinctly communicate repeatable research findings.

---

## 2. Two versions of the project (needs reconciling)

There are two different framings on file:

**A. Original proposal (Final_Project_Proposal.docx)**
- Research question: How much do story problems drive negative Steam reviews, and which kinds of story problems cause them?
- RQ1: What share of negative reviews for well-rated games is mainly about the story?
- RQ2: Which story problems (ending, plot holes, writing, characters, choices that don't matter) appear most often?
- H1: Games with publicly criticized stories have a higher share of story-based negative reviews than games with praised stories.
- H2: Story complaints come from players with more playtime than technical or price complaints do.
- Data: Steam public review endpoint (`store.steampowered.com/appreviews/<appid>`), English reviews, one CSV.
- Candidate games (not final): Fallout 4, Dying Light 2, Borderlands 3, Metal Gear Solid V, Mass Effect Legendary Edition, Far Cry 5, Final Fantasy XV, The Last of Us Part II Remastered.
- Sample: 2,000–3,000 negative + ~500 positive reviews per game (25k–35k total).
- Fields: review text, recommended or not, helpful votes, date, playtime at review, free-copy and early-access flags.
- Cleaning: drop reviews under 15 words, free-copy and early-access reviews, and author IDs.
- Labeling: LLM tags each review's main complaint and story problem type.

**B. Later "master implementation prompt" (see `master_implementation_prompt_v1.md`)**
- Topic: how players respond to *moral and social values* in game narratives (pilot: Detroit: Become Human).
- 1–5 scales for value focus and value-related sentiment; HITL experiment with 3–5 raters; confidence-based escalation.

**Recommendation:** Write one paper based on **A (the proposal)**, since the instructor feedback addresses it, and make the human-AI annotation workflow the methodological core. The values idea can survive as one narrative complaint category ("objects to the story's message/values/politics"). **OPEN: confirm.**

---

## 3. Instructor feedback (verbatim)

> The research question is interesting, and the Steam review dataset is practical. I recommend narrowing the scope to a smaller, clearly justified set of games and defining the annotation scheme before collecting tens of thousands of reviews. In particular, teasing apart reviews where the story is the main reason for a negative recommendation from reviews that just mentions a story issue alongside other complaints. Since an LLM will assign those labels, you should include a human-labeled validation sample and report the model's agreement or errors; otherwise the central percentages depend entirely on unverified classifications. Also define in advance what makes a game's story 'criticized' or 'praised' (is there a rotten tomatoes/metacritic equivalent for games?) so that this grouping is not chosen based on the outcomes you seek to explain. Frame the findings as associations in reviews rather than causal drivers of player opinions.

> This is a feasible computational social science project, but the paper needs to contribute more than a descriptive classification of game reviews. Establish objective criteria for selecting games with well-received and poorly received narratives before examining the review outcomes. Develop a reproducible taxonomy of narrative complaints and validate the LLM-generated labels against independent human annotations. Control for game genre, release date, playtime, and game-specific differences. Avoid interpreting associations between playtime and complaint categories as causal relationships. The most interesting contribution may be identifying systematic differences between narrative dissatisfaction and other forms of consumer dissatisfaction, particularly among highly engaged players.

### How the recommended plan responds to each point

| Feedback point | Response in the plan |
|---|---|
| Narrow scope; justified game set | ~6 games selected by pre-set rules; ~3k–6k reviews instead of 25k–35k |
| Define annotation scheme before collecting | Rubric v1 drafted and piloted before full collection/labeling |
| Story as main reason vs. mentioned alongside | "Story role" label: primary / secondary / not mentioned |
| Human-labeled validation sample | 100 reviews labeled by Prolific raters; report LLM vs. human agreement and errors |
| Define praised/criticized in advance | Award-nomination rule set before looking at reviews (Section 6) |
| Reproducible taxonomy of narrative complaints | Fixed category list with definitions, versioned prompt |
| Control for genre, release date, playtime, game | Game fixed effects; note genre/release date are absorbed with ~6 games |
| Associations, not causes | All findings worded as associations in reviews |
| Narrative vs. other dissatisfaction among engaged players | Made into a main research question (RQ3) |

### Feedback on the outline (verbatim, saved 2026-12-09)

> I’m interested in seeing your HITL additions! I think a small but well-documented human-coded sample with IAA and LLM–human comparisons is more valuable here than adding more games or statistical tests. You should also make the coding variables independent (a 1–10 story-share score should not also use −1 to represent that a story opinion opposes therec). Separately report how accurately the initial LLM screening assesses story related reviews, as errors at that stage affect every downstream result. For confidence-based routing, compare low-confidence selection against a random selection and avoid saying it works before human results are available. Since you deliberately selected games for story complaints and prioritized the most-helpful reviews, describe the findings as properties of this selected corpus.

---

## 4. Recommended narrowed paper

**Working title:** *Is it the story? Separating narrative dissatisfaction from other complaints in negative Steam reviews, using human-validated LLM annotation.*

- **RQ1:** Among negative reviews, how often is the story the *main* reason vs. *mentioned alongside* other complaints vs. *absent*?
- **RQ2:** Which narrative complaint types are most common (fixed, reproducible taxonomy)?
- **RQ3:** Does narrative dissatisfaction differ from technical/price/gameplay dissatisfaction in reviewer engagement (playtime at review), within the same game? (Association only; replaces proposal H2.)
- **RQ4 (HITL):** How well do LLM labels agree with Prolific raters, relative to human–human agreement? Does routing low-confidence cases to humans catch more errors than routing random cases?
- **H1 (optional):** Recognized-narrative games vs. comparison games differ in the share of story-primary negative reviews, using the objective rule in Section 6.

Dropped from earlier plans: temporal/review-bombing analysis (future work), 1–5 value scales, tens of thousands of reviews.

---

## 5. Annotation scheme (draft; same definitions for humans and LLM)

1. **Main complaint** (single choice): story/narrative · technical/performance · gameplay/design · price/value/monetization · developer/publisher conduct · other/unclear
2. **Story role:** primary · secondary · not mentioned
3. **Narrative complaint types** (multi-select; only if story is mentioned): ending · plot holes/coherence · writing/dialogue · characters · choices don't matter/agency · pacing/length · message/values/politics · breaks series canon/lore · other
4. **LLM only:** confidence (0–1) per label, short supporting excerpt

Rationale: categorical labels instead of 1–5 scales, because with ~2–3 lay raters per review, fine ordinal scales would likely give agreement too low to support conclusions. Annotators do not see Steam recommendation, playtime, helpfulness, or model labels.

---

## 6. Game selection: objective criteria

- No story-specific "Rotten Tomatoes" exists for games. Metacritic and OpenCritic aggregate critic scores for the *whole game*, not its narrative.
- **Inclusion rules (set before looking at reviews):** on Steam; single-player and narrative-driven; not Early Access; released before a fixed cutoff date; at least N English negative reviews (e.g., ≥1,000).
- **"Recognized narrative" group:** nominated for a narrative award (e.g., The Game Awards Best Narrative, BAFTA Games Narrative).
- **Comparison group:** narrative-driven games of similar genre/era that were not nominated.
- This is "recognized vs. not recognized" rather than "praised vs. criticized": weaker, but objective. State this openly. **OPEN: confirm this rule is acceptable.**
- Example tension worth noting: The Last of Us Part II won The Game Awards' Best Narrative and also drew heavy player backlash over its story, showing that critic recognition and player reception can diverge.
- Notes on proposal candidates:
  - Borderlands 3: reviews likely mixed up with the Epic Games Store exclusivity backlash. Useful as a non-story contrast case.
  - Mass Effect Legendary Edition: remaster-quality complaints mixed with complaints about the original ending.
- App IDs, availability and review counts still need to be verified.
- **Controls note:** with ~6 games, genre and release date are constant within each game, so they are absorbed by game fixed effects and can't be estimated separately. Report them descriptively; analyze playtime within games.
- **Sample:** ~500–1,000 negative reviews per game (~3k–6k total), drawn reproducibly from a collected pool. Don't assume Steam API ordering is random.

---

## 7. Human annotation (Prolific)

- Plan stated: ~100 reviews for human annotation, ~10 Prolific raters, ~25 reviews each, with overlap.
- 10 × 25 = 250 labels → only 2.5 labels per review on average. Options:
  - **12 raters:** 4 blocks of 25 reviews, 3 raters per block → every review gets 3 labels.
  - **10 raters:** add 5 shared "anchor" reviews to everyone (30 each) for rater-quality checks and a cleaner agreement estimate.
  - **OPEN: choose.**
- **Evaluation sample:** the 100 reviews drawn at random, stratified by game (keeps accuracy estimates unbiased).
- **Prompt development:** use the author's own labels on a separate ~40-review pilot, so the evaluation set stays held out.
- Screener question on gaming experience; 1–2 attention checks.
- **Precision:** with n = 100, an accuracy near 80% has a 95% CI of about ±8 points. Report it.
- **Agreement statistics:** Krippendorff's alpha (handles missing ratings); compare LLM–human agreement against human–human agreement.
- **Interface:** Prolific links out to an external survey. Google Forms or Qualtrics with a completion code is fastest.
- **Cost estimate (Claude's estimate):** ~30–35 min per rater. At the recommended $12/hr ≈ $7 per rater → 10 raters ≈ $70 + 33.3% academic platform fee ≈ **$90–95**. At the $8/hr minimum ≈ **$60**.
  - Prolific facts: minimum reward $8/hr, recommended ≥ $12/hr; platform fee 33.3% (academic/non-profit) or 42.8% (corporate).
- Check whether the course requires any ethics sign-off before launch.

---

## 8. HITL experiment design

- **A. LLM-only** labels on all reviews.
- **B. Human labels** on the 100-review evaluation set (reference; keep individual disagreements, don't treat consensus as perfect truth).
- **C. Hybrid:** simulate escalating the lowest-confidence 5/10/20/30% of the evaluation set to humans; plot quality vs. human workload.
- **Baseline:** random escalation at the same workloads.
- **Uncertainty signals to compare:** self-reported confidence; self-consistency (repeat runs); cross-model disagreement (Haiku vs. Sonnet).
- Don't claim improvement just because human answers replaced model answers with the reference answer; evaluate against independent reference labels.
- Self-reported LLM confidence is not automatically a calibrated probability; check calibration (error by confidence bin).

---

## 9. LLM provider and cost estimates

- Plan stated: Claude as provider, using the weekly subscription quota; ChatGPT as fallback.
- **Assumptions (Claude's estimate):** ~300 input + ~150 output tokens per review, rubric shared across a batch.

| Model | API list price (per 1M tokens, in / out) | Est. per 1,000 reviews | Est. ~5,000 reviews |
|---|---|---|---|
| Claude Haiku 5.5 | $0.10 / $0.50 (prompts ≤100K tokens) | ~$0.11 | ~$0.55 |
| Claude Sonnet 5.5 | $2 / $10 | ~$2.10 | ~$10.50 |
| Claude Opus 5.5 | $4 / $20 | ~$4.20 | ~$21 |
| GPT-5 nano | $0.05 / $0.40 | ~$0.08+ | ~$0.40+ |
| GPT-5 mini | $0.25 / $2.00 | ~$0.38+ | ~$1.90+ |

- Claude Batch API: 50% off input and output.
- "+" for GPT models: they are reasoning models; hidden reasoning tokens can multiply output cost.
- **Subscription quota:** Anthropic publishes relative plan ratios, not token counts, so the weekly quota can't be converted into a review count. Rough estimate for in-session annotation: ~0.5–1M tokens per 1,000 reviews including overhead. Building code and drafting the paper use the same quota.
- **How to measure:** label the 100-review pilot, then check how far the usage bar moved at claude.ai/settings/usage and extrapolate.
- **Recommendation:** Haiku for the full dataset; Sonnet as a second model on the 100-review evaluation set (also gives a disagreement signal); keep Opus out of bulk labeling. A small API credit (~$5) would be cheaper and more reproducible than in-chat labeling. ChatGPT copy-paste is hard to reproduce; last resort only.
- Record model IDs, prompt versions, dates, and token counts for reproducibility. **OPEN: subscription quota vs. small API budget.**

---

## 10. Potential conclusions (depending on results)

1. "Story was the main reason in X% of negative reviews and a secondary complaint in Y%" (reported with the human-validated error rate).
2. "Endings and choices that don't matter dominate narrative complaints" (or whatever the taxonomy shows).
3. "Reviewers citing narrative complaints had higher playtime than those citing technical or price complaints, within the same game" (association).
4. "LLM–human agreement on main complaint approached human–human agreement, but was lower for narrative subtypes."
5. "Escalating the lowest-confidence 20% to humans fixed Z% of errors vs. W% for random escalation," or the null result that confidence was no better than random.

**Cannot claim:** causal effects; players' general beliefs; generalization beyond English-language Steam reviewers.

---

## 11. Timeline

| Day | Work |
|---|---|
| Sat 12/5 | Confirm decisions; build Steam collector; pull reviews |
| Sun 12/6 | Pilot labeling; rubric v1; **outline due 9 pm** |
| Mon 12/7 | Freeze rubric; build survey; launch Prolific |
| Tue 12/8 | LLM labeling of full dataset; human labels arrive |
| Wed 12/9 | Evaluation, HITL simulation, statistics |
| Thu 12/10 | Figures, writing |
| Fri 12/11 | Final edits; **paper due 9 pm** |

---

## 12. Open decisions

1. Topic: story complaints in negative reviews (proposal), with values as one complaint category, vs. the moral-values version.
2. Game grouping rule: award-nominated vs. not.
3. Prolific design: 12 raters with full triple coverage, or 10 raters with anchor reviews.
4. LLM labeling: in-session on subscription quota (Haiku + Sonnet) vs. small API budget.

---

## 13. Earlier suggestions on the moral-values plan (first discussion, for the record)

Made before the proposal was shared; most carry over to the narrowed plan.

- Pick one main paper: HITL methods as the core, game reviews as the case study.
- Replace 1–5 scales with fewer levels or categories (e.g., "criticizes execution, not message" as its own category).
- Watch for low value-talk density in short Steam reviews; consider a minimum length filter while reporting unfiltered rates.
- External controversies (e.g., Dragon Age: The Veilguard) confound in-game content with real-world debates; include at most one such title on purpose.
- Use a random, stratified held-out evaluation set; simulate escalation within it; compare against random routing.
- Self-consistency and cross-model disagreement as uncertainty signals beside self-reported confidence.
- Run a calibration round with raters before freezing guidelines.
- Earlier course work to reuse: Module 7 worker instructions, Module 10 Krippendorff's alpha and label revision, Module 4 prompt optimization (GEPA).

---

## Sources

- Prolific pricing (platform fee): https://www.prolific.com/pricing
- Prolific minimum and recommended pay: https://participant-help.prolific.com/en/article/f66985
- Claude API pricing: https://platform.claude.com/docs/en/about-claude/pricing
- GPT-5 mini pricing: https://www.developersdigest.tech/models/gpt-5-mini
- GPT-5 nano pricing: https://www.economize.cloud/resources/open-ai/pricing/gpt-5-nano/
- Claude plan usage ratios: https://beginnersinai.org/?p=22817
- Claude usage bar location: https://allthings.how/claude-usage-limits-explained-plans-tokens-and-how-to-stretch-your-quota/
- Steam reviews endpoint: https://store.steampowered.com/appreviews/{appid} (documentation still to be verified)
