# Independent analysis and revised draft — 2026-12-10

## Scope and source
V2 is a separate manuscript on the existing paper-draft branch. The first draft is preserved. Inputs: data/human/validation_per_review.csv, results/validation_analysis.json, results/step2_label_summary_v2.json, scripts/analyze_validation.py, and the first LaTeX draft. The 48 rows and version-two aggregate counts were accessed through GitHub. The raw 7,200 annotated reviews were not reprocessed. No new model calls or human labels were collected.

## Validation audit
| Measure | Low confidence | High confidence |
|---|---:|---:|
| Any observable reference disagreement | 18/24 (75%) | 9/24 (37.5%) |
| Reason disagreement among majority-available reviews | 10/18 | 5/19 |
| Emphasis disagreement among numeric-available reviews | 11/23 | 6/21 |
| Opposition disagreement | 4/24 | 2/24 |
| All three comparisons available: any disagreement | 14/17 | 6/16 |

At a budget of 24 reviews, confidence-first finds 18 rather than the random expectation of 13.5, a 33.3% relative gain, or 66.7% vs 50% recall of flagged reviews. Yield ratio = 2; absolute yield difference = 37.5 percentage points. Exact uniform-selection hypergeometric tail: 0.0094651391.

### Matched analysis
Match on survey form, game and Steam recommendation. Each of 24 pairs has one low and one high review. Both flagged = 8; neither = 5; low only = 10; high only = 1. Under exchangeability within pairs, exact one-sided conditional binomial tail = 0.005859375 (10 or 11 of 11 discordant pairs). Two-sided symmetric tail = 0.01171875. This is post hoc; it shares observations with the uniform-selection test, and is not independent confirmation. Shared raters within forms and a deliberately selected extreme-confidence sample limit inference. Form-stratified random selection (eight of sixteen per form) gives a one-sided exact tail of 0.004157884, also exploratory.

| Subgroup | Low flagged | High flagged |
|---|---:|---:|
| Form A | 6/8 | 2/8 |
| Form B | 5/8 | 0/8 |
| Form C | 7/8 | 7/8 |
| Final Fantasy XV | 5/6 | 3/6 |
| The Last of Us Part II Remastered | 6/6 | 2/6 |
| Dragon Age: The Veilguard | 4/6 | 2/6 |
| Borderlands 3 | 3/6 | 2/6 |
| Recommended | 9/12 | 5/12 |
| Not recommended | 9/12 | 4/12 |

No subgroup significance claims: only descriptive, very small cell sizes. Form C shows no yield improvement. Missing reason majorities (6 low, 5 high) and unavailable numeric emphasis (1 low, 3 high) are not proof of agreement. Complete-case sensitivity may be selected and is not a replacement for the primary composite. The endpoint is observable disagreement, not known error or quality improvement.

## Descriptive corpus checks
From the aggregate summary: positive opposition 730/3600; negative opposition 288/3600. Seven of eight games show the same positive-higher direction; Detroit reverses it (4/450 positive vs 132/450 negative). Borderlands 3 accounts for 317/730 of positive opposition labels. Excluding Borderlands, 413/3150 positive vs 277/3150 negative (13.11% vs 8.79%). This is a model-coded selected sample, not the prevalence among Steam users. Numeric emphasis is unavailable on opposed reviews, so comparisons of numeric emphasis are conditional on non-opposition.

## Research framing and outstanding work
Use one central question about whether confidence helps allocate scarce human validation given subjective disagreement. Keep agreement as context, corpus analysis as a case study. No superiority, equivalence, causal or actual hybrid-improvement claim. Retain all raters in primary analysis. Future independent validation should include intermediate confidence, random audit, screening audit, and independent adjudication; separate opposition from numeric emphasis. The original course instructions, final bibliography, and LNCS compilation/page limit have not been independently checked in this revision. Follow the course's AI-use disclosure requirements.

AI assistance: ChatGPT read existing repository artifacts, independently calculated additional statistics from the per-review table and aggregate counts, and revised the manuscript. Results and the accompanying script require author review. No raw-data rerun, new data collection, or LaTeX compilation was performed.
