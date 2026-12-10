"""Draw the human validation sample and generate a Google Apps Script that builds the forms.

Sample (config `human_validation`): from the step 2 labels, for every game, recommendation and
model-confidence group (low / high), one review per form. Games: `human_validation.games`
(all step 2 games if empty). With 4 games and 3 forms that is 4 x 2 x 2 = 16 reviews per form,
48 in all; each game has 12 (6 low, 6 high confidence; 6 positive, 6 negative).A review's confidence is min(weight_confidence, reason_confidence); low <= low_max,
high >= high_min (values in between are not drawn). Reviews that do not look like English are
left out, because annotators are asked to read English.

Annotators see the review text (BBCode tags removed) and the Steam recommendation, as the model
did; not the game name, the model's labels or its confidence. Per review they answer:
  1. does the story opinion go against the recommendation (yes / no)   <- model's -1
  2. how much of the review is about the story (1-10)                  <- model's story_weight
  3. the main reason for the story opinion (8 choices, Other + text)   <- model's story_reason
  4. evidence: a quote of at most 20 words (only if ask_evidence)     <- model's evidence

    python scripts/make_validation_forms.py

Outputs:
  data/human/validation_key.csv     form, position, item code, review_id, game, model labels
                                    (the answer key: never show it to annotators)
  data/human/validation_items.xlsx  what annotators see, one sheet per form (to read before launch)
  forms/build_validation_forms.gs   paste into script.google.com and run buildAllForms()
  results/validation_sample.json    counts and settings
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.config import load_config, project_path  # noqa: E402

REASON_CHOICES = [  # (label shown to annotators, value in the model's labels)
    ("General: rates the story without saying what is good or bad about it", "general"),
    ("Craft: a specific quality of how the story is made (plot, writing, dialogue, characters, pacing, tone)", "craft"),
    ("Agency: whether the player's choices matter or change the story", "agency"),
    ("Emotional: whether the reviewer cared, felt or was moved", "emotional"),
    ("Expectations: the story compared with earlier games, marketing, promises or hype", "expectations"),
    ("Completeness: whether the story feels finished, or cut, rushed or split up", "completeness"),
    ("Values: agreement or disagreement with the story's message, themes or politics", "values"),
]
STOPWORDS = set("the a an and or but is are was were be been it its this that to of in on for "
                "with as at by from not no i you he she they we my me his her their story game "
                "have has had do does did so if just very".split())


def looks_english(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return False
    if sum(not c.isascii() for c in letters) / len(letters) > 0.05:
        return False
    words = re.findall(r"[a-z']+", text.lower())
    return bool(words) and sum(w in STOPWORDS for w in words) / len(words) >= 0.2


def clean_text(text: str) -> str:
    """Make the review readable in a form: BBCode tags out, list items as bullets."""
    t = str(text).replace("\r\n", "\n").replace("\r", "\n")
    t = re.sub(r"\[\*\]", "\n• ", t)
    t = re.sub(r"\[/?(?:h[1-6]|b|i|u|s|strike|spoiler|noparse|hr|list|olist|quote[^\]]*|"
               r"url[^\]]*|code|table|tr|td|th|img)\]", "", t, flags=re.I)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def draw_sample(df: pd.DataFrame, hv: dict) -> pd.DataFrame:
    """One review per form for every game x recommendation x confidence-group cell."""
    forms = list(hv["forms"])
    conf = df[["weight_confidence", "reason_confidence"]]
    df = df.assign(model_confidence=conf.min(axis=1) if hv.get("confidence", "min") == "min"
                   else conf.mean(axis=1))
    df["conf_group"] = np.where(df.model_confidence <= hv["low_max"], "low",
                                np.where(df.model_confidence >= hv["high_min"], "high", None))
    df = df[df.conf_group.notna() & df.review.map(looks_english)]
    if hv.get("games"):
        missing = set(hv["games"]) - set(df.game)
        if missing:
            sys.exit(f"human_validation.games not in the labels: {sorted(missing)}")
        df = df[df.game.isin(hv["games"])]
    rng = np.random.default_rng(int(hv["seed"]))
    parts = []
    for (game, rec, grp), cell in df.groupby(["game", "recommendation", "conf_group"], sort=True):
        if len(cell) < len(forms):
            sys.exit(f"only {len(cell)} eligible reviews for {game} / {rec} / {grp}")
        pick = cell.iloc[rng.choice(len(cell), size=len(forms), replace=False)].copy()
        pick["form"] = rng.permutation(forms)
        parts.append(pick)
    out = pd.concat(parts)
    # fixed random order within each form (games, sides and groups mixed)
    out["order"] = rng.random(len(out))
    out = out.sort_values(["form", "order"]).drop(columns="order")
    out["position"] = out.groupby("form").cumcount() + 1
    out["code"] = out.form + out.position.map("{:02d}".format)
    out["display_text"] = out.review.map(clean_text)
    return out.reset_index(drop=True)


GS_TEMPLATE = r"""/**
 * Builds the human validation forms (generated by scripts/make_validation_forms.py; do not edit
 * the REVIEWS data by hand, regenerate instead).
 *
 * How to use:
 *  1. Go to https://script.google.com, New project, delete the sample code, paste this file.
 *  2. Set COMPLETION_CODE below to the code Prolific gives you (or edit it in each form later:
 *     Settings > Presentation > Confirmation message).
 *  3. Choose buildAllForms in the toolbar and press Run. Allow the permissions it asks for
 *     (Forms, Sheets; "Google hasn't verified this app" > Advanced > Go to project).
 *     If it stops at the 6-minute limit, run buildForm_A, buildForm_B, ... one at a time.
 *  4. Open View > Logs (or Executions): each form's edit link, response sheet and the
 *     Prolific study URL (with the participant's Prolific ID filled in) are printed.
 */
const COMPLETION_CODE = __CODE__;
const STUDY_TITLE = 'How players write about game stories';
const MINUTES = __MINUTES__;
const ASK_EVIDENCE = __EVIDENCE__;  // question 4 (copy a quote); set ask_evidence in the config and regenerate
const N_REVIEWS = __N__;

const REASONS = __REASONS__;
const REVIEWS = __DATA__;
const ATTENTION_AFTER = __ATTN__;  // attention checks follow these review positions
const ATTENTION_TARGETS = ['Agency', 'Completeness', 'Values', 'Emotional'];

const CONSENT = [
  'This study is part of a graduate course research project on how players write about the stories of video games.',
  '',
  'You will read ' + N_REVIEWS + ' real Steam user reviews and answer ' + (ASK_EVIDENCE ? 4 : 3) + ' short questions about each. It takes about ' + MINUTES + ' minutes.',
  'Your answers will be compared with labels an AI model gave the same reviews. You will not see the model\'s labels; we want your own reading.',
  'Content warning: the reviews are unedited player writing. Some contain profanity and story spoilers, describe violence and death in the game stories, and give strong opinions on political themes, including negative or mocking comments about LGBTQ+ and transgender people and references to the Israel-Palestine conflict and the Holocaust.',
  '',
  'Your answers are used only for research. We record your Prolific ID to process payment and nothing else that identifies you. Results are reported only in aggregate.',
  'Taking part is voluntary, and you can stop at any time by closing this page. Questions: contact the researcher through Prolific.',
].join('\n');

const INSTRUCTIONS = [
  'Every review below says something about the game\'s story. For each one you see the review text and whether the reviewer recommended the game on Steam. Answer from what the reviewer wrote, not from your own view of the game.',
  '',
  'STORY means the plot, characters, writing, dialogue, choices, lore, themes and messages, and the reviewer\'s emotional reaction to them.',
  '',
  '1. Opposite opinion: answer Yes when the reviewer\'s opinion of the story as a whole points the other way from their recommendation: they recommend the game but criticise the story, or they do not recommend it but praise the story. A mixed or balanced opinion of the story is No.',
  '',
  '2. How much is about the story: estimate what share of the review\'s content (its points and reasoning, not padding, jokes or formatting) is about the story.',
  '   1 = under 10%   2 = 10-19%   3 = 20-29%   4 = 30-39%   5 = 40-49%',
  '   6 = 50-59%   7 = 60-69%   8 = 70-79%   9 = 80-89%   10 = 90-100%',
  '   Example: one story point among three equally developed points is about 33%, so 4.',
  '',
  '3. Main reason: the ONE main reason behind the reviewer\'s opinion of the story. If several apply, pick the one the reviewer stresses most. Pick General when the reviewer only rates the story ("great story", "the story sucks") without saying what is good or bad. Use Other only if none fits, and name the reason in a few words.',
  '',
].concat(ASK_EVIDENCE ? [
  '4. Evidence: copy the words from the review (at most 20) that best support your answers. Copy them exactly; you can select and paste.',
  '',
] : []).concat([
  'Example (made up): Not recommended. "The combat is clunky and the map is empty. Even worse, the villain\'s motives make no sense and the twist was obvious." -> 1: No. 2: about half is story, so 6. 3: Craft (plot logic, character motivation).' + (ASK_EVIDENCE ? ' 4: "the villain\'s motives make no sense".' : ''),
  '',
  'Example (made up): Recommended. "Gorgeous world and great gunplay. The story is forgettable, but who cares." -> 1: Yes (recommends the game, criticises the story). 2: 3. 3: General.' + (ASK_EVIDENCE ? ' 4: "The story is forgettable".' : ''),
]).join('\n');

const DEBRIEF = [
  'Thank you for taking part. Please read this before you submit.',
  '',
  'What the study is about: an AI language model has labeled thousands of Steam reviews with the same questions you just answered. Your answers are compared with the model\'s, to see how often people and the model agree and whether the model can tell when its own labels are uncertain. This helps decide when AI labels can be trusted and when a person should check them.',
  '',
  'Your data: your answers are stored without your name and used only for this research. Results are reported only in aggregate. Your Prolific ID is used only to process payment.',
  '',
  'The reviews were written by real Steam users. Their opinions and language are their own and do not reflect the views of the researcher.',
  '',
  'If any review upset you, you are welcome to message the researcher through Prolific. If you feel distressed, please reach out to someone you trust or a local support service.',
  '',
  'Please press Submit below to receive your completion code.',
].join('\n');

function buildAllForms() {
  Object.keys(REVIEWS).forEach(function (f) { buildForm_(f); });
}
__PERFORM__

function buildForm_(letter) {
  const items = REVIEWS[letter];
  const form = FormApp.create(STUDY_TITLE + ' (Form ' + letter + ')');
  form.setTitle(STUDY_TITLE);
  form.setDescription('About ' + MINUTES + ' minutes. Please read each review carefully.');
  form.setProgressBar(true);
  form.setCollectEmail(false);
  form.setAllowResponseEdits(false);
  form.setShowLinkToRespondAgain(false);
  try { form.setRequireLogin(false); } catch (e) { /* only exists for Google Workspace accounts */ }
  form.setConfirmationMessage(
    'Thank you! Your completion code is ' + COMPLETION_CODE + '.\n' +
    'Return to Prolific: https://app.prolific.com/submissions/complete?cc=' + COMPLETION_CODE);

  // Page 1: consent and Prolific ID
  const consent = form.addMultipleChoiceItem().setTitle('Consent').setHelpText(CONSENT).setRequired(true);
  consent.setChoices([
    consent.createChoice('I agree to take part', FormApp.PageNavigationType.CONTINUE),
    consent.createChoice('I do not agree (the form will end)', FormApp.PageNavigationType.SUBMIT),
  ]);
  const pid = form.addTextItem().setTitle('Your Prolific ID').setRequired(true)
    .setHelpText('Filled in automatically if you came from Prolific. Please check it.');

  // Page 2: instructions
  form.addPageBreakItem().setTitle('Instructions').setHelpText(INSTRUCTIONS);
  form.addMultipleChoiceItem().setTitle('I have read the instructions').setRequired(true)
    .setChoiceValues(['Yes']);

  let attn = 0;
  items.forEach(function (r, i) {
    form.addPageBreakItem()
      .setTitle('Review ' + (i + 1) + ' of ' + items.length + '   [' + r.code + ']')
      .setHelpText('Steam recommendation: ' + r.rec.toUpperCase() + '\n\n' + r.text);
    form.addMultipleChoiceItem()
      .setTitle('[' + r.code + '] 1. Does the reviewer\'s opinion of the story go against their recommendation?')
      .setHelpText('Yes = recommends the game but criticises the story, or does not recommend it but praises the story. Mixed or balanced = No.')
      .setChoiceValues(['Yes', 'No']).setRequired(true);
    form.addScaleItem()
      .setTitle('[' + r.code + '] 2. How much of the review is about the story?')
      .setHelpText('Share of the review\'s points: 1 = under 10%, 2 = 10-19%, ... 9 = 80-89%, 10 = 90-100%.')
      .setBounds(1, 10).setLabels('under 10%', '90-100%').setRequired(true);
    form.addMultipleChoiceItem()
      .setTitle('[' + r.code + '] 3. Main reason behind the reviewer\'s opinion of the story')
      .setChoiceValues(REASONS).showOtherOption(true).setRequired(true);
    if (ASK_EVIDENCE) form.addTextItem()
      .setTitle('[' + r.code + '] 4. Evidence: copy the words from the review (at most 20) that best support your answers')
      .setValidation(FormApp.createTextValidation().requireTextLengthLessThanOrEqualTo(300)
        .setHelpText('Please copy at most 20 words.').build())
      .setRequired(true);
    if (ATTENTION_AFTER.indexOf(i + 1) >= 0) {
      const target = ATTENTION_TARGETS[attn % ATTENTION_TARGETS.length];
      attn += 1;
      form.addPageBreakItem().setTitle('Attention check ' + attn);
      form.addMultipleChoiceItem()
        .setTitle('[ATTN' + attn + '] To show that you are reading carefully, please select "' + target + '" below.')
        .setChoiceValues(REASONS.map(function (s) { return s.split(':')[0]; })).setRequired(true);
    }
  });

  form.addPageBreakItem().setTitle('Thank you: about this study').setHelpText(DEBRIEF);
  form.addParagraphTextItem().setTitle('Any comments on the study? (optional)');

  const ss = SpreadsheetApp.create(STUDY_TITLE + ' (Form ' + letter + ') responses');
  form.setDestination(FormApp.DestinationType.SPREADSHEET, ss.getId());
  const prefill = form.createResponse().withItemResponse(pid.createResponse('PIDPLACEHOLDER'))
    .toPrefilledUrl().replace('PIDPLACEHOLDER', '{{%PROLIFIC_PID%}}');
  Logger.log('Form ' + letter + ' (' + items.length + ' reviews)\n  edit: ' + form.getEditUrl() +
    '\n  responses: ' + ss.getUrl() + '\n  Prolific study URL: ' + prefill);
}
"""


def build_gs(sample: pd.DataFrame, hv: dict, minutes: int) -> str:
    data = {}
    for form, g in sample.groupby("form", sort=True):
        data[form] = [{"code": r.code, "rec": r.recommendation, "text": r.display_text}
                      for r in g.sort_values("position").itertuples()]
    n = max(len(v) for v in data.values())
    k = int(hv.get("attention_checks", 2))
    attn = [round(n * (j + 1) / (k + 1)) for j in range(k)]
    js = lambda o: (json.dumps(o, ensure_ascii=False, indent=1)
                    .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))
    per_form = "\n".join(f"function buildForm_{f}() {{ buildForm_('{f}'); }}" for f in data)
    return (GS_TEMPLATE.replace("__CODE__", js(str(hv.get("completion_code", "CODE"))))
            .replace("__MINUTES__", str(minutes)).replace("__N__", str(n))
            .replace("__EVIDENCE__", "true" if hv.get("ask_evidence", False) else "false")
            .replace("__REASONS__", js([c for c, _ in REASON_CHOICES]))
            .replace("__ATTN__", js(attn)).replace("__PERFORM__", per_form)
            .replace("__DATA__", js(data)))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=None)
    args = ap.parse_args()
    cfg = load_config(args.config)
    hv = cfg["human_validation"]
    ver = hv.get("labels_version", "story_label_v2").rsplit("_", 1)[-1]
    df = pd.read_csv(project_path(cfg["paths"]["processed_dir"]) / f"step2_labeled_{ver}.csv",
                     dtype={"review_id": str})
    sample = draw_sample(df, hv)

    words = sample.groupby("form").display_text.apply(lambda s: s.str.split().str.len().sum())
    # reading at ~200 words/min, ~30 s to answer each review (+15 s with the evidence question),
    # plus 5 min for instructions
    per_form = sample.groupby("form").size()
    answer = 0.75 if hv.get("ask_evidence", False) else 0.5
    minutes = int(5 * round((5 + (words / 200 + per_form * answer).max()) / 5))

    out_dir = project_path("data/human")
    out_dir.mkdir(parents=True, exist_ok=True)
    key_cols = ["form", "position", "code", "review_id", "game", "recommendation", "conf_group",
                "model_confidence", "story_weight", "story_reason", "reason_other", "evidence",
                "weight_confidence", "reason_confidence", "helpful_rank", "word_count"]
    sample[key_cols].to_csv(out_dir / "validation_key.csv", index=False)
    with pd.ExcelWriter(out_dir / "validation_items.xlsx") as xw:
        for form, g in sample.groupby("form", sort=True):
            g[["code", "recommendation", "display_text"]].rename(
                columns={"display_text": "review (as shown)"}).to_excel(
                xw, sheet_name=f"Form {form}", index=False)

    gs_path = project_path("forms/build_validation_forms.gs")
    gs_path.parent.mkdir(parents=True, exist_ok=True)
    gs_path.write_text(build_gs(sample, hv, minutes), encoding="utf-8")

    summary = {
        "labels_version": hv.get("labels_version"), "seed": hv["seed"],
        "confidence_rule": f"{hv.get('confidence', 'min')}(weight_confidence, reason_confidence); "
                           f"low <= {hv['low_max']}, high >= {hv['high_min']}",
        "n_reviews": len(sample), "per_form": {k: int(v) for k, v in per_form.items()},
        "per_game": {k: int(v) for k, v in sample.groupby("game").size().items()},
        "per_form_words": {k: int(v) for k, v in words.items()},
        "ask_evidence": bool(hv.get("ask_evidence", False)),
        "estimated_minutes_per_form": minutes,
        "cells": {f"{a} / {b}": int(n) for (a, b), n in
                  sample.groupby(["recommendation", "conf_group"]).size().items()},
        "model_opposed_share": round(float((sample.story_weight == -1).mean()), 3),
        "model_reason_counts": {k: int(v) for k, v in sample.story_reason.value_counts().items()},
    }
    res = project_path(cfg["paths"]["results_dir"]) / "validation_sample.json"
    res.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"\nwrote {out_dir / 'validation_key.csv'}, {out_dir / 'validation_items.xlsx'}, {gs_path}")


if __name__ == "__main__":
    main()
