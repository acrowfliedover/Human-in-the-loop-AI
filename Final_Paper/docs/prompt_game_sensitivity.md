# Prompt and game sensitivity audit (December 10, 2026)

Sources: results/step2_label_summary_v1.json and v2.json, results/screen_summary.json, results/sample_flow.json, docs/experiment_log.md. Retrieved successfully from the paper-draft branch. Calculations use count histograms, not rounded means. Both labeling versions contain 7,200 model annotations, 450 per recommendation group per game.

| Measure | Prompt V1 | Prompt V2 |
|---|---:|---:|
| Opposition, recommended | 818/3600 (22.72%) | 730/3600 (20.28%) |
| Opposition, not recommended | 342/3600 (9.50%) | 288/3600 (8.00%) |
| Positive-minus-negative opposition gap | 13.22 pp | 12.28 pp |
| Numeric emphasis, recommended | 5.0683 | 4.6732 |
| Numeric emphasis, not recommended | 6.1467 | 5.5441 |
| Negative-minus-positive emphasis gap | 1.0784 | 0.8709 |
| Numeric emphasis >= 6, recommended | 33.75% | 30.49% |
| Numeric emphasis >= 6, not recommended | 55.40% | 44.78% |
| Craft reason | 4304/7200 (59.78%) | 3290/7200 (45.69%) |
| General verdict reason | not available | 1349/7200 (18.74%) |

For both prompts, seven of eight games have a higher opposition rate in recommended reviews (Detroit is the exception); six of eight have higher numeric emphasis in negative reviews (Detroit and Final Fantasy XV are exceptions). Numeric emphasis excludes the opposition sentinel.

Leave-one-game-out sensitivity, all eight deletions:
- V1 opposition gap range 4.86–19.56 pp; emphasis gap 0.91–1.43.
- V2 opposition gap range 4.32–18.10 pp; emphasis gap 0.72–1.17.
- Excluding Borderlands 3 produces the smallest opposition gap in both runs, but does not reverse it.

These checks support the direction of the aggregate descriptive results under the two observed prompt specifications and single-game exclusions. Absolute reason frequencies depend on the prompt taxonomy. The new general category changes the measurement instrument; lower craft prevalence is not evidence of improved accuracy. Identical aggregate direction does not establish per-review stability. Both runs share the same corpus and model family, so they are not independent replications.

## Screening denominators reconciled

The experiment log records 26,000 reviews screened across 13 games (all labeled, no failures). After applying the >=450 story-related reviews per recommendation group rule, five games were excluded; the log says retained files were reduced to eight games. The current sample_flow.json and screen_summary.json cover 16,000 retained-game reviews, of which 10,015 were classified story-related. The current final sample of 7,200 comes from these eight games. Distinguish the historical full screening run from the retained-game file denominators. The original archive outside GitHub was not accessed.

## Limits and AI use

No full item-level CSV was retrieved or reprocessed in this pass. No new labels were generated; no new p-values or accuracy claims are warranted. ChatGPT calculated aggregate checks and updated the separate V2 draft on the existing branch; the V1 manuscript remains intact. The revised LaTeX has not been compiled or checked for the eight-page limit.
