# Draft review notes — 2026-12-10

## Format verification
- Repository sources: discussion_notes.md (transcribed course instructions and instructor feedback), docs/paper_outline.md, docs/paper_outline_full.md, docs/findings_draft.md, README.md, configs/experiment.yaml.
- ASONAM 2026 Research Track: https://asonam.cpsc.ucalgary.ca/2026/CFP.php — short papers at most 8 pages, Springer conference format. The repository documents an 8-page limit including references.
- Springer LNCS template: https://www.overleaf.com/latex/templates/springer-nature-lecture-notes-in-computer-science/kzwwpvhwnvfj/ — numbered bracket citations, References heading, LNCS document class.
- The standalone updated course prompt was not located in the main-branch tree. Course requirements are therefore verified only against the repository's transcription, not the original assignment. Confirm the revised prompt and the course's AI-use rules before submitting.
- Draft uses LaTeX, anonymous author placeholders pending confirmation, and the existing routing figure. Compile from Final_Paper/docs using the official llncs class and check the eight-page limit; compilation and pagination have not been verified.

## Content checks
- Reordered the research questions to foreground HITL agreement and routing; retained narrative results as the case study.
- Statistics are transcribed from findings_draft.md rather than independently recomputed. Verify against results/validation_analysis.json and the labeled data. In particular verify composite endpoint definitions and hypergeometric p-value.
- No claim of equivalence, causal effects, first-ever novelty, population-level routing effectiveness, or actual hybrid-label improvement.
- Instructor feedback remains partially unresolved: first-stage screening has no independent validation, and opposition is a sentinel in the model weight field. Disclose both; independently audit screening and re-label weight if time permits.
- Verify denominator of story-weight threshold and reason percentages; confirm if all opposed reviews were included in reason distribution.
- References: check final author lists, pagination and DOI metadata, particularly Schroeder et al. (ACL 2025), and add substantive related work on subjective annotation if space permits.
- Do not claim ethics-board approval unless documented. Verify consent and the applicable course/institution requirements.

## AI usage
User requested verification of venue/reference format and first paper draft committed to a separate branch. ChatGPT consulted repository notes and publicly available venue and publication records and generated the initial LaTeX manuscript. Author review and acceptance are pending. Known gaps: original revised prompt unavailable, no independent statistical recomputation, no compilation or page-count verification, and incomplete bibliographic metadata. No main-branch change was made.
