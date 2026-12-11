# Paper theme and revision guardrails

## Central research question
To what extent can large language models reliably interpret subjective opinions about video game narratives, and can their self-reported confidence guide effective human validation?

## Central argument
In a small independent validation study of Steam narrative reviews, model–human agreement was comparable in observed magnitude to human–human agreement across the three annotation tasks, although absolute reliability varied and statistical equivalence was not established. Model confidence helped prioritize observable disagreements for human review. Large-scale narrative analysis demonstrates practical utility while prompt and cross-game sensitivity expose the limits of the interpretations.

## Evidence sequence
1. Competence: compare model–human and human–human agreement on opposition, narrative emphasis, and principal reason; emphasize the differences in task reliability, not a human-versus-AI competition.
2. Uncertainty: use the equal-budget comparison (18 versus 13.5 expected disagreements detected) and matched sensitivity check; confidence is a routing signal, not a calibrated probability or a demonstrated substitute for human confidence.
3. Application: use the 7,200 selected reviews to show that recommendations can mask narrative reception and that negative reviews devote more textual attention to narrative. Retain prompt and game robustness checks; use reason-category sensitivity as a caution consistent with low human agreement.
4. Implications: scale model annotation with independent, confidence-guided plus random human audits. Do not claim improved hybrid labels, population representativeness, causal effects, or proven human-level equivalence.

## Editorial rules
- Working title: Can AI Interpret Subjective Human Opinions? A Human-in-the-Loop Study of Video Game Narrative Reviews.
- Springer LNCS; hard upper limit eight pages including references, figures, and tables; no minimum. Preserve official typography and margins.
- Every reported statistic must support the argument or be necessary for reproducibility or an important limitation. Remove disconnected playtime correlations and excessive game/category enumeration.
- Every bibliography entry must be cited in the text and support a concrete claim or method. Add new literature only when it materially strengthens the theme; verify bibliographic details.
- Preserve previous drafts. Do not turn observed agreement into correctness or infer equivalence from nonsignificance.
