# Paper Outline

**Working title:** How Much Is It the Story? LLM Labeling of Narrative Opinions in Steam Reviews with Confidence-Guided Human Validation

**Target venue:** ASONAM (IEEE/ACM Int. Conf. on Advances in Social Networks Analysis and Mining), Research Track short paper (Springer LNCS format, 8 pages including references)

---

## Abstract (problem, method, findings)

- **Problem:** Players often name the story when they praise or condemn a narrative game. A mention alone does not show how much the story shaped the review, why the reviewer liked or disliked it, or whether the story opinion agrees with the overall recommendation. Labeling this at scale needs an automatic method, and its labels must be checked by humans.
- **Method:**
  - Data: 26,000 of the most helpful English Steam reviews of 13 story-driven games.
  - Step 1: an LLM (OpenAI gpt-6-luna) screens all 26,000 for opinions about the narrative.
  - Step 2: for 7,200 story-related reviews (8 games × 450 per side), it labels:
    - story weight (share of the review about the story, 1–10);
    - whether the story opinion opposes the recommendation;
    - one main reason for the story opinion;
    - a supporting quote;
    - its own confidence (1–10).
  - The labels are checked against a human-annotated validation sample. The test is whether sending the model's least confident labels to humans finds more errors than sending a random set.
- **Findings (current):**
  - The story makes up more of negative reviews than positive ones (mean weight 5.5 vs 4.7). It is the main subject of 45% of negative reviews vs 31% of positive ones.
  - One in five positive story-related reviews criticises the story but recommends the game anyway (20.3%; 70% for Borderlands 3).
  - Negative story opinions mostly concern craft (plot, writing, characters: 55%). Positive ones more often name emotional impact (15%) or give a plain verdict (24%).
  - Confidence tracks how consistent the labels are: when the model relabels the same reviews under a revised prompt, it keeps the same reason for 72% of labels at confidence 6 and 99% at confidence 9.
  - *[To be completed: LLM vs. human agreement and the human-routing result.]*

## 1. Introduction (research question and why it matters)

- Narrative is a main selling point of many large games, and story failures are a common public complaint. Yet a review's star rating or thumbs-up does not show what role the story played.
- User reviews are a large, public record of how players judge stories. Developers, publishers and researchers read them, but manual coding does not scale, and keyword counts confuse "mentions the story" with "judges the story".
- LLMs can label text cheaply. Social science use requires that labels be validated against people, and that it be known *which* labels need a human check.
- **Research questions:**
  - **RQ1 (weight):** In reviews that judge the story, how much of the review is about the story, and how does this differ between positive and negative reviews and across games?
  - **RQ2 (reasons):** What reasons do reviewers give for their story opinions? Use one reproducible taxonomy: general verdict, craft, agency, emotional impact, expectations, completeness, values, other.
  - **RQ3 (opposition):** How often does the story opinion run against the overall recommendation, i.e. story disliked but game recommended, or story praised but game not recommended?
  - **RQ4 (human-in-the-loop):**
    - How well do the LLM's labels agree with independent human annotators, compared with agreement between humans?
    - Does the model's self-reported confidence identify the labels humans disagree with, better than random selection at the same human workload?
- **Contributions:**
  1. A two-step, versioned LLM labeling pipeline for narrative opinions in reviews, with automatic integrity checks. It costs about $1 per 7,200 reviews.
  2. Descriptive evidence on how strongly, and why, players judge stories in eight narrative games, including where story opinion and recommendation diverge.
  3. An evaluation of confidence-guided human review for this task.
- All results are associations within the sampled reviews, not causes of player opinion.

## 2. Background (prior work and why it is insufficient)

- **Steam and game-review analysis:** Studies describe what game reviews discuss, how reviews and reviewers behave on Steam, and review length and sentiment by genre [Zagal et al. 2009; Lin et al. 2019; Busurkina et al. 2020; Guzsvinecz & Szűcs 2023].
  - Gap: these studies treat "story" as one topic or a sentiment target. They do not measure how much a review is about the story, why, or whether the story opinion agrees with the recommendation.
- **Audience responses to narrative:** Media psychology measures narrative engagement and appreciation through surveys [Busselle & Bilandzic 2009; Oliver & Bartsch 2010; Green & Jenkins 2014]. In games, narrative is one source of player experience next to mechanics and context [Elson et al. 2014]. This is why a player can dislike the story and still recommend the game.
  - Gap: these are small, survey-based studies. They do not cover unprompted, public player judgements at scale.
- **LLMs as annotators:** LLMs cut labeling cost and match or beat crowd workers on many labeling tasks [Wang et al. 2021; Gilardi et al. 2023; Törnberg 2023; Ziems et al. 2024].
  - But performance varies by task, and validation against humans is required [Pangakis et al. 2023].
  - Gap: subjective, graded judgements such as "how much of this review is about the story" are less studied than binary topic labels.
- **Confidence and human-in-the-loop routing:**
  - Selective prediction abstains on uncertain items [Geifman & El-Yaniv 2017]. HITL annotation sends selected items to people [Monarch 2021].
  - Recent systems have humans verify only selected LLM labels [Kim et al. 2024; Wang et al. 2024], or use LLM confidence to choose which items humans label [Gligorić et al. 2025].
  - Verbalized LLM confidence carries signal but is often overconfident [Lin et al. 2022; Kadavath et al. 2022; Tian et al. 2023; Xiong et al. 2024].
  - Gap: these studies use mostly categorical, less subjective tasks. It is untested whether verbalized confidence helps route graded, subjective narrative labels to humans.

## 3. Methodology

### 3.1 Data and game selection

- **Source:** Steam Web API `IUserReviewsService/GetAppReviews/v1`, collected 2026-12-06. All English reviews of 13 candidate games (896,456 reviews), all purchase types.
- **Games:** chosen in advance as story-driven titles with many story-related negative reviews; award status was not used.
  - This selects on story complaints, so results describe story opinions *within* these games, not how common story complaints are overall. Stated as a limitation.
- **Cleaning:** removed duplicates, free copies, Early Access reviews, reviews under 15 words or over 2,000 characters, and reviews listed under the wrong recommendation. Author IDs are not stored.
- **Sample:** the 1,000 most helpful positive and 1,000 most helpful negative reviews per game, ranked by helpful votes (26,000 total).
  - Ranking is done locally on the full pool, with seeded tie-breaking.
  - This sample reflects reviews other players found useful, not all reviews.

### 3.2 Step 1: story screen

- **Task:** binary label of whether the reviewer judges or reacts to the narrative: story, characters, writing, choices, emotional response, themes or values. Mentions in passing, memes and quotes, and presentation alone do not count.
- **Model setup:** OpenAI gpt-6-luna, low reasoning effort, strict JSON schema, 50 reviews per request in a fixed shuffled order. The model sees only the ID and text.
- **Integrity checks:**
  - the reply must contain exactly the requested IDs;
  - failed requests are split and retried;
  - any label whose supporting quote is not in its own review is relabeled alone, which catches labels mixed up between reviews.
- **Inclusion rule:** games with at least 450 story-related reviews on each side are kept (8 games). The 450 most helpful per side are taken, giving 7,200 reviews.

### 3.3 Step 2: story labels (one versioned prompt; same instructions for humans)

| Field | Definition |
|---|---|
| `story_weight` | Share of the review's content about the story, in tenths (1 = under 10% … 10 = 90–100%); **-1** when the story opinion as a whole opposes the recommendation |
| `story_reason` | One main reason: general verdict · craft (plot, writing, characters, pacing) · agency (choices matter) · emotional · expectations (series, marketing) · completeness (cut, rushed, unfinished) · values (message, themes, politics) · other (model names the reason) |
| `evidence` | Exact quote of at most 20 words |
| `weight_confidence`, `reason_confidence` | 1–10: how many of 10 careful annotators would agree with the label |

- **Model setup:** medium reasoning effort, 20 reviews per request. The model sees the review text and the Steam recommendation, but not the game, playtime or votes. Same ID, range and evidence checks as step 1.
- **Prompt revision:** the final prompt (v2) was revised once after a full run of v1. The revision:
  - replaced anchor scores with share-based scores;
  - added the "general" reason;
  - asked for stricter confidence.

  The v1 labels serve as a relabeling consistency check.
- **Cost:** step 1 about $0.82 (26,000 reviews); step 2 about $0.95 (7,200 reviews).

### 3.4 Human validation and routing experiment (planned)

- **Sample:** about 120–150 reviews, stratified by game × recommendation and oversampling low model confidence. Reviews used in prompt development are excluded. Sampling weights are used for population estimates.
- **Annotators:** at least 2–3 independent annotators per review, using the same instructions. They see the review text and recommendation only, never the model's labels or confidence.
- **Agreement metrics:**
  - story weight: within-1-point agreement, Krippendorff's α (interval) [Krippendorff 2018], and accuracy on the -1 decision;
  - reason: accuracy, Cohen's/Fleiss' κ and a confusion matrix;
  - human–human agreement as the ceiling.
- **Routing simulation:** send the lowest-confidence k% (k = 5…50) vs. a random k% of labels to humans. Compare the share of LLM–human disagreements caught at each workload, and check calibration by confidence bin.

### 3.5 Analysis

- Descriptive statistics by game × recommendation.
- Mann–Whitney tests for weight by recommendation; χ² tests for reason × recommendation.
- Logistic regression of opposition (-1) on recommendation, with game fixed effects and within-game playtime percentile.
- Genre and release date are constant within each game, so game fixed effects absorb them. All results are reported as associations.

## 4. Findings / Results

- **Screen:** 53.3% of the 26,000 reviews judge the story (13,845). In the 8 kept games the share is 62.6%: 66.8% of positive and 58.4% of negative reviews.
- **RQ1 (weight):**
  - Among non-opposed reviews, mean weight is 5.54 for negative vs 4.67 for positive (Mann–Whitney p < 10⁻⁴⁰).
  - The story is at least half the review in 44.8% of negative vs 30.5% of positive reviews.
  - Mean weight of negative reviews ranges from 3.9 (Forspoken) to 7.6 (The Last of Us Part II).
  - Shorter reviews have higher weights: 6.1 for reviews under 44 words vs 4.7 for those over 209.
- **RQ2 (reasons):**

  | Reason | Negative | Positive |
  |---|---|---|
  | craft | 55.1% | 36.3% |
  | general | 13.8% | 23.7% |
  | values | 11.0% | 4.9% |
  | agency | 6.0% | 8.2% |
  | expectations | 5.7% | 7.7% |
  | emotional | 4.3% | 15.1% |
  | completeness | 3.3% | 3.5% |
  | other | 0.8% | 0.6% |

  Each game has a distinct profile:

  | Game | Notable pattern |
  |---|---|
  | The Last of Us Part II | values in 29% of negative reviews; emotional in 36% of positive reviews |
  | Detroit: Become Human | agency in 46% of positive reviews |
  | Final Fantasy XV | completeness in 18% of negative reviews |
  | Mass Effect: Andromeda | expectations in 26% of positive reviews |
- **RQ3 (opposition):**
  - 14.1% of story-related reviews hold a story opinion opposite to their recommendation: 20.3% of positive reviews vs 8.0% of negative ones.
  - Highest for Borderlands 3 positive reviews (70%: "great gameplay, bad story") and Detroit negative reviews (29%: story praised, other problems).
- **Playtime (association):**
  - Within-game playtime is only weakly related to story weight (Spearman ρ = 0.06–0.09).
  - Completeness reasons come from reviewers with longer playtime (median at the 65th within-game percentile vs about the 50th for other reasons).
- **RQ4 (confidence and human agreement):**
  - Relabeling consistency under the revised prompt rises with confidence:
    - weight within 1 point and same -1 decision: 49% at confidence 5, 92% at 10;
    - same reason, excluding the new "general" reason: 72% at confidence 6, 99% at 9.
  - Weight confidence is lowest for mid-range weights (6.7 at weight 5) and highest at the extremes (8.8 at 10).
  - *[To be completed: LLM–human agreement, human–human ceiling, calibration, confidence-routing vs. random-routing curve.]*
- **Planned figures and tables (fit to 8 pages):**
  1. pipeline diagram;
  2. game and sample counts table;
  3. weight distribution by recommendation;
  4. reason × game × recommendation heatmap;
  5. opposition share by game;
  6. confidence vs. agreement and routing curve;
  7. human agreement table.

## 5. Conclusions & Recommendations

- **So what:**
  - Story opinions in reviews often diverge from the overall verdict. Many players criticise a story yet recommend the game, so a thumbs-up or thumbs-down is a poor proxy for narrative reception.
  - Negative story opinions centre on craft, while positive ones centre on feeling. Games show distinct profiles that developers can act on, e.g. values debates, cut content, unmet series expectations.
  - LLM labeling makes this measurable at about $1 per 7,200 reviews. Confidence can direct limited human effort to the labels most likely to be wrong *[to be confirmed by the human validation]*.
- **Recommendations:**
  - For researchers: validate LLM labels on a stratified human sample, report agreement next to every percentage, and use model confidence to target human review.
  - For practitioners: read story feedback separately from the recommendation.
- **Limitations:**
  - games selected for story complaints;
  - helpfulness-ranked, English-only Steam sample;
  - one model and one prompt family, revised in-sample;
  - -1 replaces the weight for opposed reviews;
  - self-consistency is not accuracy;
  - some reviews are in other languages despite Steam's language tag;
  - associations only.
- **Future work:**
  - more models and ensembles as uncertainty signals;
  - games with critically praised narratives;
  - changes over time (patches, review bombing);
  - active learning from human corrections.
- **Closing:** Combining cheap LLM labels with targeted human checks makes millions of public player reviews usable evidence on how stories succeed and fail.

## References

All entries were checked against Crossref, arXiv, the ACL Anthology or the publisher's page. In the paper they will be numbered in order of citation (LNCS style).

1. Busselle, R., Bilandzic, H.: Measuring narrative engagement. Media Psychol. 12(4), 321–347 (2009). https://doi.org/10.1080/15213260903287259
2. Busurkina, I., Karpenko, V., Tulubenskaya, E., Bulygin, D.: Game experience evaluation. A study of game reviews on the Steam platform. In: Alexandrov, D.A., et al. (eds.) DTGS 2020. CCIS, vol. 1242, pp. 117–127. Springer, Cham (2020). https://doi.org/10.1007/978-3-030-65218-0_9
3. Elson, M., Breuer, J., Ivory, J.D., Quandt, T.: More than stories with buttons: narrative, mechanics, and context as determinants of player experience in digital games. J. Commun. 64(3), 521–542 (2014). https://doi.org/10.1111/jcom.12096
4. Geifman, Y., El-Yaniv, R.: Selective classification for deep neural networks. In: Advances in Neural Information Processing Systems 30 (NeurIPS 2017) (2017). https://proceedings.neurips.cc/paper/2017/hash/4a8423d5e91fda00bb7e46540e2b0cf1-Abstract.html
5. Gilardi, F., Alizadeh, M., Kubli, M.: ChatGPT outperforms crowd workers for text-annotation tasks. Proc. Natl. Acad. Sci. U.S.A. 120(30), e2305016120 (2023). https://doi.org/10.1073/pnas.2305016120
6. Gligorić, K., Zrnic, T., Lee, C., Candès, E., Jurafsky, D.: Can unconfident LLM annotations be used for confident conclusions? In: Proceedings of NAACL-HLT 2025 (Volume 1: Long Papers), pp. 3514–3533. ACL, Albuquerque (2025). https://doi.org/10.18653/v1/2025.naacl-long.179
7. Green, M.C., Jenkins, K.M.: Interactive narratives: processes and outcomes in user-directed stories. J. Commun. 64(3), 479–500 (2014). https://doi.org/10.1111/jcom.12093
8. Guzsvinecz, T., Szűcs, J.: Length and sentiment analysis of reviews about top-level video game genres on the Steam platform. Comput. Hum. Behav. 149, 107955 (2023). https://doi.org/10.1016/j.chb.2023.107955
9. Kadavath, S., et al.: Language models (mostly) know what they know. arXiv:2207.05221 (2022). https://arxiv.org/abs/2207.05221
10. Kim, H., Mitra, K., Li Chen, R., Rahman, S., Zhang, D.: MEGAnno+: a human-LLM collaborative annotation system. In: Proceedings of the 18th Conference of the European Chapter of the ACL: System Demonstrations, pp. 168–176. ACL, St. Julians (2024). https://doi.org/10.18653/v1/2024.eacl-demo.18
11. Krippendorff, K.: Content Analysis: An Introduction to Its Methodology, 4th edn. SAGE, Thousand Oaks (2018)
12. Lin, D., Bezemer, C.-P., Zou, Y., Hassan, A.E.: An empirical study of game reviews on the Steam platform. Empir. Softw. Eng. 24(1), 170–207 (2019). https://doi.org/10.1007/s10664-018-9627-4
13. Lin, S., Hilton, J., Evans, O.: Teaching models to express their uncertainty in words. Trans. Mach. Learn. Res. (2022). https://openreview.net/forum?id=8s8K2UZGTZ
14. Monarch, R.: Human-in-the-Loop Machine Learning: Active Learning and Annotation for Human-Centered AI. Manning, Shelter Island (2021)
15. Oliver, M.B., Bartsch, A.: Appreciation as audience response: exploring entertainment gratifications beyond hedonism. Hum. Commun. Res. 36(1), 53–81 (2010). https://doi.org/10.1111/j.1468-2958.2009.01368.x
16. Pangakis, N., Wolken, S., Fasching, N.: Automated annotation with generative AI requires validation. arXiv:2306.00176 (2023). https://arxiv.org/abs/2306.00176
17. Tian, K., Mitchell, E., Zhou, A., Sharma, A., Rafailov, R., Yao, H., Finn, C., Manning, C.: Just ask for calibration: strategies for eliciting calibrated confidence scores from language models fine-tuned with human feedback. In: Proceedings of EMNLP 2023, pp. 5433–5442. ACL, Singapore (2023). https://doi.org/10.18653/v1/2023.emnlp-main.330
18. Törnberg, P.: ChatGPT-4 outperforms experts and crowd workers in annotating political Twitter messages with zero-shot learning. arXiv:2304.06588 (2023). https://arxiv.org/abs/2304.06588
19. Wang, S., Liu, Y., Xu, Y., Zhu, C., Zeng, M.: Want to reduce labeling cost? GPT-3 can help. In: Findings of the ACL: EMNLP 2021, pp. 4195–4205. ACL, Punta Cana (2021). https://doi.org/10.18653/v1/2021.findings-emnlp.354
20. Wang, X., Kim, H., Rahman, S., Mitra, K., Miao, Z.: Human-LLM collaborative annotation through effective verification of LLM labels. In: Proceedings of the CHI Conference on Human Factors in Computing Systems (CHI '24), pp. 1–21. ACM (2024). https://doi.org/10.1145/3613904.3641960
21. Xiong, M., Hu, Z., Lu, X., Li, Y., Fu, J., He, J., Hooi, B.: Can LLMs express their uncertainty? An empirical evaluation of confidence elicitation in LLMs. In: ICLR 2024 (2024). https://openreview.net/forum?id=gjeQKFxFpZ
22. Zagal, J.P., Ladd, A., Johnson, T.: Characterizing and understanding game reviews. In: Proceedings of the 4th International Conference on Foundations of Digital Games (FDG '09), pp. 215–222. ACM (2009). https://doi.org/10.1145/1536513.1536553
23. Ziems, C., Held, W., Shaikh, O., Chen, J., Zhang, Z., Yang, D.: Can large language models transform computational social science? Comput. Linguist. 50(1), 237–291 (2024). https://doi.org/10.1162/coli_a_00502
