# Human validation: Google Forms and Prolific setup

## What is ready

`python scripts/make_validation_forms.py` drew the sample and wrote:

| File | Purpose |
|---|---|
| `forms/build_validation_forms.gs` | Google Apps Script that creates the 3 forms (A, B, C) |
| `data/human/validation_items.xlsx` | What annotators will see, one sheet per form: read it before launch |
| `data/human/validation_key.csv` | Answer key: review ID, game, model labels and confidence per item code. **Never share it.** |
| `results/validation_sample.json` | Counts and settings |

**Games (author's choice):** The Last of Us Part II Remastered, Dragon Age: The Veilguard, Borderlands 3, Final Fantasy XV.

**Sample:** 48 reviews, 12 per game, split into 3 forms of 16.

- Each form has 4 reviews per game: one positive and one negative at low model confidence, and one of each at high confidence.
- Model confidence is the lower of the model's two confidence scores. Low means 6 or below; high means 8 or above.
- Within a cell (game × recommendation × confidence level), reviews were picked at random, and reviews that don't look like English were left out.
- Games, seed and thresholds are under `human_validation` in `configs/experiment.yaml`. Rerunning the script gives the same sample.

**What annotators see:** the review text and its Steam recommendation, like the model. They don't see the game name, the model's labels or its confidence. The consent page tells them their answers will be compared with an AI model's labels. Being open about this means the study involves no deception, so Prolific's Deception filter isn't needed.

**Form layout:**

1. Consent (with content warning) and Prolific ID.
2. Instructions with two made-up examples.
3. One page per review, each with 3 questions:
   - does the story opinion go against the recommendation (yes/no);
   - how much of the review is about the story (1–10);
   - main reason (7 choices, plus Other with text).
4. Two attention checks, after reviews 5 and 11.
5. Debrief page (what the study is for, data use, support), with an optional comments box, then Submit.

Each question title starts with the item code (e.g. `[A07]`), which keeps the columns of the response sheet distinct.

An evidence question (copy a quote of at most 20 words) is off. To add it, set `ask_evidence: true` in the config, rerun the script and paste the new `.gs` file; it adds about 5 minutes per form.

**Estimated time:** about 25 minutes per form. The forms total 1,900–2,400 words of reviews; the estimate assumes about 30 s to answer each review and 5 min for instructions.

## Text for Prolific

**Study name:** Plot Twist: How Players Judge Game Stories

**Internal name** (only you see it): Story reviews – Form A / B / C

**Description:**

> Video game players often have strong opinions about a game's story, and they share them in online reviews. In this study, you'll help us understand how they do it.
>
> You will read **16 real Steam reviews of story-driven video games**. For each review, you'll answer three short questions:
> - Does the reviewer feel differently about the story than about the game overall?
> - How much of the review is about the story?
> - What is the main reason behind their opinion of the story?
>
> Clear instructions and examples are provided at the start. There are no right or wrong answers: we are interested in your careful reading of what each reviewer wrote. Your answers will be compared with labels an AI model gave the same reviews.
>
> **Please note:**
> - The study takes about **25 minutes** and must be completed on a **desktop or laptop**.
> - You need to be **fluent in English**. No gaming knowledge is required, though an interest in games helps.
> - **Content warning:** the reviews are unedited player writing. Some contain profanity, describe violence in game stories, and include strong political opinions, among them negative comments about LGBTQ+ people.
> - The study includes a small number of attention checks.
>
> Your responses are anonymous and used only for academic research. This study is part of a graduate research project on how people talk about storytelling in games.

**Labels → Content warning:** Exposure to explicit or disturbing content

**Content warning keywords:**

```
profanity, anti-LGBTQ comments, derogatory remarks about transgender people, Israel-Palestine conflict, Holocaust reference, violence and death in game stories, story spoilers
```

**What the 48 reviews contain** (scanned, then read in context):

| Content | Reviews | Note |
|---|---|---|
| Profanity | 3 | mild ("shit", "damn") |
| Comments on LGBTQ+ themes | 8 | some negative ("forced woke content", "push an agenda"). One mocks transgender people (`C03`). |
| Israel–Palestine conflict, Holocaust and religion | 1 | `A09`, a negative review of The Last of Us Part II |
| Violence and death in the game stories | 13 | plot descriptions, nothing graphic |
| Slurs or sexual content | 0 | |

`C03` and `A09` are the sharpest. They stay in because they are real data: they are exactly the "values" reviews the study measures. To swap them out, change the seed or exclude them and regenerate, and note it in the paper.

## 1. Build the forms (about 5 minutes)

1. Use a **personal Google account** if you can. With a work (Workspace) account, forms can default to "only people in my organisation", which blocks Prolific participants. The script tries to turn that off; check it in step 2.
2. Go to https://script.google.com → **New project**. Delete the sample code, then paste the whole of `forms/build_validation_forms.gs`.
   - If you built forms from an earlier version, delete those forms and their response sheets in Google Drive.
3. Optional: set `COMPLETION_CODE` at the top. You can also do this after step 3 of the Prolific section below.
4. Select `buildAllForms` in the toolbar and press **Run**. Google asks for permission to manage your forms and spreadsheets.
   - "Google hasn't verified this app" is expected for your own script: click **Advanced → Go to (project) (unsafe) → Allow**.
   - If it stops at Apps Script's 6-minute limit, run `buildForm_A`, `buildForm_B` and `buildForm_C` one at a time.
5. Open the **Execution log**. For each form it prints:
   - the edit link;
   - the response spreadsheet;
   - the **Prolific study URL**: the form link with `{{%PROLIFIC_PID%}}` already in the Prolific ID field.

## 2. Check each form

- Open the edit link → **Preview** (eye icon), and fill in one form completely.
  - Check that long reviews show in full and the scale runs 1–10.
  - Check that the debrief page appears before Submit and the confirmation shows the completion code.
- Then delete your test response: **Responses → ⋮ → Delete all responses**. Also clear the row in the sheet.
- Under **Settings → Responses**:
  - "Collect email addresses" should be *Do not collect*;
  - "Limit to 1 response" must be *off*, because it forces a Google sign-in;
  - any "Restrict to users in …" option must be *off*.

## 3. Set up Prolific (one study per form)

1. **New study** → data collection: **External study link**. Paste that form's **Prolific study URL** from the log.
2. **Prolific IDs:** choose the option where the ID comes from URL parameters. The `{{%PROLIFIC_PID%}}` part of the link fills in the form's ID field.
3. **Completion:** choose the completion-code option. Prolific shows a code; put it in the form under **Settings → Presentation → Confirmation message**, replacing `REPLACE_WITH_PROLIFIC_CODE` in both places.
4. **Study details:** paste the name, description, content warning and keywords above.
5. **Devices:** desktop only. Long reviews and 10-point scales are hard to use on phones.
6. **Audience:**
   - fluent in English;
   - **Harmful Content filter = Yes** (under Participation on Prolific). Prolific asks for this when a study shows disturbing content;
   - optionally, a screener for people who play video games;
   - for studies B and C, add **exclude participants from previous studies** and select the earlier studies, so nobody does two forms.
7. **Places:** your choice of raters per form. 3 per form gives human–human agreement on every review; 2 is the minimum for agreement.
8. **Time and pay:** set the estimated time to about 25 minutes. Prolific's minimum is $8/hr and it recommends $12/hr or more, i.e. about $3.50–5 per participant, plus Prolific's service fee. The study preview shows the exact total before you pay.
9. **Pilot:** launch a form with 1 place first. Check its timing and that the responses reach the sheet, then add places.

**Ethics:** check whether your course or institution requires approval before you publish.

**Attention checks:** Prolific allows rejecting a submission only when it fails two or more fair attention checks. Each form has exactly two (instructed "select X"), so reject only when both are failed. Read Prolific's current attention-check policy before you reject anyone.

## 4. After data collection

Download each response sheet as CSV into `data/human/responses/` (e.g. `form_A.csv`). An analysis script (to be written) will:

- join the responses to `validation_key.csv` by item code;
- compute LLM–human and human–human agreement;
- run the confidence-routing comparison.
