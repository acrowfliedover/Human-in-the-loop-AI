# How Much Is It the Story? LLM Labeling of Narrative Opinions in Steam Reviews with Confidence-Guided Human Validation

**Target venue:** ASONAM Research Track, short paper (Springer LNCS, 8 pages including references)

## Abstract

Players often judge a game's story in their Steam reviews, but a thumbs-up or thumbs-down does not show how much the story mattered or why. We use an LLM to label 7,200 story-related reviews of eight narrative games, drawn from the 26,000 most helpful reviews of 13 games. Each review gets a story weight (1–10), the main reason behind the story opinion, whether that opinion opposes the recommendation, and the model's confidence. A human-annotated sample checks the labels and tests whether sending the least confident labels to humans finds more errors than random selection. The story makes up more of negative than positive reviews (mean 5.5 vs 4.7). 21% of positive reviews criticise the story yet recommend the game. Negative story opinions centre on craft (plot, writing, characters). *[Human agreement results to be added.]*

## 1. Introduction

- Narrative is a main selling point of many games, and reviews are a large public record of how players judge it. A recommendation, however, does not show what role the story played, and keyword counts confuse mentioning the story with judging it.
- LLMs make labeling at scale cheap, but their labels need human validation, and it is unclear which labels need it most.
- **Research questions:**
  - **RQ1:** How much of a story-related review is about the story, by recommendation and by game?
  - **RQ2:** What reasons do reviewers give for their story opinions?
  - **RQ3:** How often does the story opinion oppose the overall recommendation?
  - **RQ4:** How well do LLM labels agree with human annotators, and does model confidence find disagreements better than random selection?
- Findings are associations within the sampled reviews, not causes of player opinion.

## 2. Background

- **Game-review studies:** these cover topics, sentiment and reviewer traits on Steam [1, 2]. They treat story as one topic, not how much it matters or why.
- **Narrative research:** narrative engagement is measured with surveys [3]. Narrative is one part of player experience alongside mechanics [4]. No one has measured these judgements in public reviews at scale.
- **LLM annotation:** LLMs rival crowd workers on labeling tasks [5, 6], but their labels must be validated against humans [7].
- **Human-in-the-loop routing:** recent work sends selected or low-confidence LLM labels to humans [8, 9]. Verbalized confidence is often overconfident [10]. This routing is untested for graded, subjective labels like these.

## 3. Methodology

- **Data:** all English Steam reviews of 13 story-driven games chosen in advance for having many story complaints (896k). After cleaning, the 1,000 most helpful positive and negative reviews per game were kept (26,000).
- **Step 1, screen:** the LLM (OpenAI gpt-6-luna) sees each review's text only and decides whether the reviewer judges or reacts to the narrative. Games with at least 450 story-related reviews per side are kept (8 games). The 450 most helpful per side form the labeling set (7,200 reviews).
- **Step 2, labels:** the LLM sees each review's text and its recommendation, and returns:
  - story weight: share of the review about the story, 1–10; −1 if the story opinion opposes the recommendation;
  - one main reason: general verdict, craft, agency, emotional, expectations, completeness, values, or other;
  - a supporting quote of at most 20 words;
  - confidence (1–10) for the weight and for the reason.

  Automatic checks confirm the review IDs, the value ranges, and that each quote is in its own review. The final runs cost under $2.
- **Human validation (planned):** 120–150 reviews stratified by game, recommendation and model confidence, each labeled by 2–3 independent annotators using the same instructions and blind to the model's labels.
  - Metrics: within-1 agreement and Krippendorff's α for weight, κ for reason, with human–human agreement as the ceiling [11].
  - Routing test: send the lowest-confidence k% vs. a random k% to humans.
- **Analysis:** comparisons by game × recommendation (Mann–Whitney, χ²), and a logistic regression of opposition with game fixed effects and playtime.

## 4. Findings

- **Screen:** 53% of the 26,000 reviews judge the story.
- **RQ1:**
  - Mean weight is 5.5 for negative vs 4.7 for positive reviews (p < 10⁻⁴⁰).
  - The story is at least half of 45% of negative vs 31% of positive reviews.
  - Negative means by game range from 3.9 (Forspoken) to 7.6 (The Last of Us Part II).
- **RQ2:**
  - Negative reviews: craft 55%, general verdict 14%, values 11%.
  - Positive reviews: craft 36%, general verdict 24%, emotional 15%.
  - Games differ: values in 29% of negative The Last of Us Part II reviews, agency in 46% of positive Detroit reviews, completeness in 18% of negative Final Fantasy XV reviews.
- **RQ3:** 14% of reviews hold a story opinion opposite to their recommendation: 21% of positive vs 8% of negative. It is highest in positive Borderlands 3 reviews (70%).
- **Playtime:** only weakly related to story weight (ρ ≤ 0.09).
- **RQ4:** when the same reviews are relabeled under a revised prompt, the model keeps the same reason more often at higher confidence (72% at 6, 99% at 9). *[LLM–human agreement and routing results to be added.]*

## 5. Conclusions & Recommendations

- **So what:** a thumbs-up is a poor proxy for how a story was received. Many players criticise the story yet recommend the game. Negative opinions target craft, positive ones target feeling.
- **Recommendations:** LLM labeling makes this measurable at about $1 per 7,200 reviews. Researchers should validate such labels on a stratified human sample. Model confidence can direct those human checks *[to be confirmed]*.
- **Limitations:** games were chosen for story complaints; only the most helpful English reviews were used; one model, with the prompt revised on the same data; associations only.
- **Future work:** more models, games with praised narratives, change over time.
- Cheap LLM labels plus targeted human checks turn public reviews into usable evidence of how game stories succeed and fail.

## References

1. Lin, D., Bezemer, C.-P., Zou, Y., Hassan, A.E.: An empirical study of game reviews on the Steam platform. Empir. Softw. Eng. 24(1), 170–207 (2019)
2. Guzsvinecz, T., Szűcs, J.: Length and sentiment analysis of reviews about top-level video game genres on the Steam platform. Comput. Hum. Behav. 149, 107955 (2023)
3. Busselle, R., Bilandzic, H.: Measuring narrative engagement. Media Psychol. 12(4), 321–347 (2009)
4. Elson, M., Breuer, J., Ivory, J.D., Quandt, T.: More than stories with buttons: narrative, mechanics, and context as determinants of player experience in digital games. J. Commun. 64(3), 521–542 (2014)
5. Gilardi, F., Alizadeh, M., Kubli, M.: ChatGPT outperforms crowd workers for text-annotation tasks. PNAS 120(30), e2305016120 (2023)
6. Ziems, C., et al.: Can large language models transform computational social science? Comput. Linguist. 50(1), 237–291 (2024)
7. Pangakis, N., Wolken, S., Fasching, N.: Automated annotation with generative AI requires validation. arXiv:2306.00176 (2023)
8. Wang, X., Kim, H., Rahman, S., Mitra, K., Miao, Z.: Human-LLM collaborative annotation through effective verification of LLM labels. In: CHI '24, pp. 1–21. ACM (2024)
9. Gligorić, K., Zrnic, T., Lee, C., Candès, E., Jurafsky, D.: Can unconfident LLM annotations be used for confident conclusions? In: NAACL 2025, pp. 3514–3533. ACL (2025)
10. Xiong, M., et al.: Can LLMs express their uncertainty? An empirical evaluation of confidence elicitation in LLMs. In: ICLR 2024 (2024)
11. Krippendorff, K.: Content Analysis: An Introduction to Its Methodology, 4th edn. SAGE (2018)
