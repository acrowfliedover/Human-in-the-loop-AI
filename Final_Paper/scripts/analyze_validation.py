"""Analyze the Prolific human validation: human-human agreement, AI vs humans, and whether the
model's confidence picks out the labels humans disagree with.

Input:  data/human/*Form <X>*.csv   Google Forms response exports (one per form)
        data/human/validation_key.csv   item code -> review, game, model labels, confidence
Output: data/human/validation_long.csv   one row per (item, rater): human answers + model labels
        results/validation_analysis.json  all metrics (with 95% bootstrap CIs over reviews)
        results/validation_tables.xlsx    tables for the paper

    python scripts/analyze_validation.py

Questions compared (humans answered all three for every review; the model gave -1 *instead of*
a weight when the story opinion opposes the recommendation):
  opposed  yes/no              model: story_weight == -1
  weight   1-10                model: story_weight (reviews where the model gave -1 are left out)
  reason   7 reasons or Other  model: story_reason

Agreement measures:
  * Krippendorff's alpha (nominal for opposed and reason, interval for weight) among humans.
  * Pairwise agreement: mean over all (review, pair of judges) of exact agreement (weight: within
    1 point, and mean absolute difference). Human-human pairs vs AI-human pairs on the same
    reviews, so the AI is judged against the same yardstick as a human.
  * Leave-one-out for weight: each human, and the AI, against the mean of the other humans.
  * AI vs human majority (2 of 3) for opposed and reason.
Confidence: the model's confidence group (low <= 6 / high >= 8, from the sampling) and its
min-confidence score, against AI-human agreement and human-human agreement, plus a routing
simulation: send the k least confident model labels to humans and count the AI-human
disagreements caught, against random selection.
"""
from __future__ import annotations

import argparse
import glob
import itertools
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import hypergeom

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.config import project_path  # noqa: E402

REASONS = ["general", "craft", "agency", "emotional", "expectations", "completeness", "values"]
B = 2000          # bootstrap resamples (over reviews)
SEED = 20261209


# ---------- reading ----------

def read_responses(folder: Path) -> pd.DataFrame:
    """Long table: one row per (form, rater, item code)."""
    rows = []
    files = sorted(glob.glob(str(folder / "*Form *.csv")))
    if not files:
        sys.exit(f"no response files (*Form X*.csv) in {folder}")
    for f in files:
        form = re.search(r"Form (\w+)\)", Path(f).name).group(1)
        d = pd.read_csv(f, dtype=str)
        d = d[d["Consent"].str.startswith("I agree", na=False)]
        d = d.sort_values("Timestamp", key=lambda s: pd.to_datetime(s, format="%m/%d/%Y %H:%M:%S"))
        for n, (_, r) in enumerate(d.iterrows(), 1):
            rater = f"{form}{n}"
            attn = [r[c] for c in d.columns if c.startswith("[ATTN")]
            targets = [re.search(r'select "(\w+)"', c).group(1) for c in d.columns
                       if c.startswith("[ATTN")]
            passed = sum(a == t for a, t in zip(attn, targets))
            codes = sorted({c[1:].split("]")[0] for c in d.columns
                            if re.match(r"\[[A-Z]\d\d\]", c)})
            for code in codes:
                q = {k: r[next(c for c in d.columns if c.startswith(f"[{code}] {k}."))]
                     for k in ("1", "2", "3")}
                reason_txt = str(q["3"]).strip()
                head = reason_txt.split(":")[0].strip().lower()
                reason = head if head in REASONS and ":" in reason_txt else "other"
                rows.append({"form": form, "rater": rater, "code": code,
                             "h_opposed": q["1"].strip() == "Yes",
                             "h_weight": int(q["2"]),
                             "h_reason": reason,
                             "h_reason_other": reason_txt if reason == "other" else "",
                             "attention_passed": passed, "attention_total": len(targets)})
    return pd.DataFrame(rows)


# ---------- agreement statistics ----------

def kripp_alpha(units: list[list], level: str = "nominal") -> float:
    """Krippendorff's alpha. units: list of value lists (one per review; missing values left out)."""
    units = [[v for v in u if v is not None and not (isinstance(v, float) and np.isnan(v))]
             for u in units]
    units = [u for u in units if len(u) >= 2]
    vals = sorted({v for u in units for v in u})
    idx = {v: i for i, v in enumerate(vals)}
    o = np.zeros((len(vals), len(vals)))
    for u in units:
        m = len(u)
        for a, b in itertools.permutations(range(m), 2):
            o[idx[u[a]], idx[u[b]]] += 1 / (m - 1)
    n_c = o.sum(axis=1)
    n = n_c.sum()
    if level == "nominal":
        delta = 1 - np.eye(len(vals))
    else:  # interval
        v = np.array(vals, dtype=float)
        delta = (v[:, None] - v[None, :]) ** 2
    d_o = (o * delta).sum() / n
    d_e = (np.outer(n_c, n_c) * delta).sum() / (n * (n - 1))
    return float(1 - d_o / d_e) if d_e > 0 else float("nan")


def boot_ci(items: list, stat, b: int = B, seed: int = SEED) -> list[float]:
    """95% percentile bootstrap CI of stat(list of items), resampling items (reviews)."""
    rng = np.random.default_rng(seed)
    n = len(items)
    vals = []
    for _ in range(b):
        s = stat([items[i] for i in rng.integers(0, n, n)])
        if s is not None and not np.isnan(s):
            vals.append(s)
    return [round(float(np.percentile(vals, 2.5)), 3), round(float(np.percentile(vals, 97.5)), 3)]


def est(items: list, stat) -> dict:
    return {"value": round(float(stat(items)), 3), "ci95": boot_ci(items, stat), "n": len(items)}


def pair_rows(long: pd.DataFrame) -> pd.DataFrame:
    """Every (review, judge pair): human-human pairs and AI-human pairs."""
    out = []
    for code, g in long.groupby("code"):
        hs = g.to_dict("records")
        ai = hs[0]
        for a, b in itertools.combinations(hs, 2):
            out.append({"code": code, "kind": "human-human",
                        "opp_agree": a["h_opposed"] == b["h_opposed"],
                        "w_diff": abs(a["h_weight"] - b["h_weight"]),
                        "r_agree": a["h_reason"] == b["h_reason"]})
        for h in hs:
            out.append({"code": code, "kind": "AI-human",
                        "opp_agree": h["h_opposed"] == ai["ai_opposed"],
                        "w_diff": abs(h["h_weight"] - ai["ai_weight"])
                        if not np.isnan(ai["ai_weight"]) else np.nan,
                        "r_agree": h["h_reason"] == ai["ai_reason"]})
    return pd.DataFrame(out)


def majority(values: list):
    s = pd.Series(values).value_counts()
    if s.iloc[0] < 2:
        return None
    v = s.index[0]
    return v.item() if isinstance(v, np.generic) else v


# ---------- main ----------

def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--human-dir", default="data/human")
    args = ap.parse_args()
    hdir = project_path(args.human_dir)
    resp = read_responses(hdir)
    key = pd.read_csv(hdir / "validation_key.csv", dtype={"review_id": str})
    key["ai_opposed"] = key.story_weight == -1
    key["ai_weight"] = key.story_weight.where(key.story_weight != -1).astype(float)
    key["ai_reason"] = key.story_reason
    long = resp.merge(key, on=["form", "code"], how="left", validate="many_to_one")
    if long.review_id.isna().any():
        sys.exit("some response item codes are not in validation_key.csv")
    long.to_csv(hdir / "validation_long.csv", index=False)

    raters = long.groupby("rater").agg(form=("form", "first"),
                                       attention=("attention_passed", "first"),
                                       mean_weight=("h_weight", "mean"),
                                       share_opposed=("h_opposed", "mean"),
                                       share_general=("h_reason", lambda s: (s == "general").mean()),
                                       share_other=("h_reason", lambda s: (s == "other").mean()))

    # per review: the humans' answers and the model's
    per = []
    for code, g in long.groupby("code"):
        r0 = g.iloc[0]
        per.append({"code": code, "form": r0.form, "game": r0.game,
                    "recommendation": r0.recommendation, "conf_group": r0.conf_group,
                    "model_confidence": r0.model_confidence,
                    "weight_confidence": r0.weight_confidence,
                    "reason_confidence": r0.reason_confidence,
                    "ai_opposed": r0.ai_opposed, "ai_weight": r0.ai_weight,
                    "ai_reason": r0.ai_reason,
                    "h_opposed": list(g.h_opposed), "h_weight": list(g.h_weight),
                    "h_reason": list(g.h_reason)})
    per = pd.DataFrame(per)
    per["maj_opposed"] = per.h_opposed.map(majority)
    per["maj_reason"] = per.h_reason.map(majority)
    per["h_weight_mean"] = per.h_weight.map(np.mean)
    per["h_weight_median"] = per.h_weight.map(np.median)
    per["h_weight_sd"] = per.h_weight.map(lambda v: float(np.std(v, ddof=1)))
    per["n_reason_distinct"] = per.h_reason.map(lambda v: len(set(v)))
    items = per.to_dict("records")

    # --- human-human reliability (Krippendorff's alpha) ---
    alpha = {
        "opposed": est(items, lambda it: kripp_alpha([r["h_opposed"] for r in it], "nominal")),
        "weight": est(items, lambda it: kripp_alpha([r["h_weight"] for r in it], "interval")),
        "reason": est(items, lambda it: kripp_alpha([r["h_reason"] for r in it], "nominal")),
    }
    # alpha with the AI added as a 4th judge (weight only where the AI gave a weight)
    alpha_with_ai = {
        "opposed": est(items, lambda it: kripp_alpha(
            [r["h_opposed"] + [r["ai_opposed"]] for r in it], "nominal")),
        "weight": est(items, lambda it: kripp_alpha(
            [r["h_weight"] + ([r["ai_weight"]] if not np.isnan(r["ai_weight"]) else [])
             for r in it], "interval")),
        "reason": est(items, lambda it: kripp_alpha(
            [r["h_reason"] + [r["ai_reason"]] for r in it], "nominal")),
    }

    # --- pairwise agreement: human-human vs AI-human, on the same reviews ---
    pairs = pair_rows(long.assign(ai_weight=long.ai_weight.astype(float)))
    by_code = {c: g for c, g in pairs.groupby("code")}

    def pair_stat(kind, col, fn):
        def f(it):
            d = pd.concat([by_code[r["code"]] for r in it])
            d = d[d.kind == kind][col].dropna()
            return fn(d)
        return f

    pairwise = {}
    for kind in ["human-human", "AI-human"]:
        pairwise[kind] = {
            "opposed_agree": est(items, pair_stat(kind, "opp_agree", lambda s: s.mean())),
            "reason_agree": est(items, pair_stat(kind, "r_agree", lambda s: s.mean())),
            "weight_within1": est(items, pair_stat(kind, "w_diff", lambda s: (s <= 1).mean())),
            "weight_mad": est(items, pair_stat(kind, "w_diff", lambda s: s.mean())),
        }

    def diff_stat(col, fn):
        def f(it):
            d = pd.concat([by_code[r["code"]] for r in it])
            return (fn(d[d.kind == "AI-human"][col].dropna())
                    - fn(d[d.kind == "human-human"][col].dropna()))
        return f
    pairwise["AI_minus_human"] = {
        "opposed_agree": est(items, diff_stat("opp_agree", lambda s: s.mean())),
        "reason_agree": est(items, diff_stat("r_agree", lambda s: s.mean())),
        "weight_within1": est(items, diff_stat("w_diff", lambda s: (s <= 1).mean())),
        "weight_mad": est(items, diff_stat("w_diff", lambda s: s.mean())),
    }

    # --- leave-one-out for weight: judge vs mean of the other humans ---
    def loo(it, judge):
        errs = []
        for r in it:
            hw = r["h_weight"]
            for i in range(len(hw)):
                others = np.mean([w for j, w in enumerate(hw) if j != i])
                x = hw[i] if judge == "human" else r["ai_weight"]
                if not np.isnan(x):
                    errs.append(abs(x - others))
        return float(np.mean(errs))
    weight_loo = {"human_vs_other_humans_mae": est(items, lambda it: loo(it, "human")),
                  "AI_vs_other_humans_mae": est(items, lambda it: loo(it, "ai"))}
    w_items = [r for r in items if not np.isnan(r["ai_weight"])]
    weight_corr = est(w_items, lambda it: pd.Series([r["ai_weight"] for r in it]).corr(
        pd.Series([r["h_weight_mean"] for r in it]), method="spearman"))
    ai_minus_h = est(w_items, lambda it: float(np.mean([r["ai_weight"] - r["h_weight_mean"]
                                                        for r in it])))

    # --- weight: rater scale use and robustness ---
    # (a) Flag raters whose weights run against EVERY other rater of their form (negative
    #     Spearman with each): a likely reversed scale. (b) Recompute the weight metrics without
    #     their weights. (c) Alpha after removing each judge's own average level, i.e. agreement
    #     on which reviews are more about the story, regardless of scale use.
    wide = long.pivot(index="code", columns="rater", values="h_weight")
    flags = {}
    for rater in wide.columns:
        form = rater[0]
        others = [c for c in wide.columns if c[0] == form and c != rater]
        flags[rater] = {o: round(float(wide[rater].corr(wide[o], method="spearman")), 3)
                        for o in others}
    flagged = [r for r, c in flags.items() if c and all(v < 0 for v in c.values())]

    def weight_block(lg: pd.DataFrame) -> dict:
        its = []
        for code, g in lg.groupby("code"):
            hw = [float(w) for w in g.h_weight if not np.isnan(w)]
            its.append({"code": code, "hw": hw, "ai": float(g.ai_weight.iloc[0]),
                        "hw_c": [float(w) for w in g.h_weight_c if not np.isnan(w)],
                        "ai_c": float(g.ai_weight_c.iloc[0])})

        def pairs_w(it, kind):
            d = []
            for r in it:
                if kind == "hh":
                    d += [abs(a - b) for a, b in itertools.combinations(r["hw"], 2)]
                elif not np.isnan(r["ai"]):
                    d += [abs(h - r["ai"]) for h in r["hw"]]
            return np.array(d)
        wi = [r for r in its if not np.isnan(r["ai"])]
        return {
            "alpha_humans": est(its, lambda it: kripp_alpha([r["hw"] for r in it], "interval")),
            "alpha_humans_level_removed": est(
                its, lambda it: kripp_alpha([r["hw_c"] for r in it], "interval")),
            "alpha_humans_plus_AI_level_removed": est(its, lambda it: kripp_alpha(
                [r["hw_c"] + ([r["ai_c"]] if not np.isnan(r["ai_c"]) else []) for r in it],
                "interval")),
            "within1_human_human": est(its, lambda it: (pairs_w(it, "hh") <= 1).mean()),
            "within1_AI_human": est(its, lambda it: (pairs_w(it, "ai") <= 1).mean()),
            "mad_human_human": est(its, lambda it: pairs_w(it, "hh").mean()),
            "mad_AI_human": est(its, lambda it: pairs_w(it, "ai").mean()),
            "spearman_AI_vs_human_mean": est(wi, lambda it: pd.Series(
                [r["ai"] for r in it]).corr(pd.Series([np.mean(r["hw"]) for r in it]),
                                             method="spearman")),
        }

    def add_centered(lg: pd.DataFrame) -> pd.DataFrame:
        lg = lg.copy()
        lg["h_weight_c"] = lg.h_weight - lg.groupby("rater").h_weight.transform("mean")
        ai = lg.drop_duplicates("code")
        lg["ai_weight_c"] = lg.ai_weight - ai.ai_weight.mean()
        return lg
    long_f = long.assign(h_weight=long.h_weight.astype(float))
    weight_robust = {
        "rater_vs_others_spearman": flags, "flagged_raters": flagged,
        "all_raters": weight_block(add_centered(long_f)),
        "without_flagged": weight_block(add_centered(
            long_f.assign(h_weight=long_f.h_weight.where(~long_f.rater.isin(flagged))))),
    }

    # --- AI vs human majority ---
    opp_m = [r for r in items if pd.notna(r["maj_opposed"])]
    rea_m = [r for r in items if pd.notna(r["maj_reason"])]
    vs_majority = {
        "opposed_accuracy": est(opp_m, lambda it: np.mean([r["ai_opposed"] == r["maj_opposed"]
                                                           for r in it])),
        "reason_accuracy": est(rea_m, lambda it: np.mean([r["ai_reason"] == r["maj_reason"]
                                                          for r in it])),
        "n_reviews_with_reason_majority": len(rea_m),
        "n_reviews_all_3_humans_same_reason": int((per.n_reason_distinct == 1).sum()),
        "n_reviews_3_different_reasons": int((per.n_reason_distinct == 3).sum()),
    }
    opp_table = pd.crosstab(per.ai_opposed.map({True: "AI: opposed", False: "AI: not opposed"}),
                            per.h_opposed.map(lambda v: f"{sum(v)} of 3 humans say opposed"))
    reason_conf = pd.crosstab(per.ai_reason.rename("AI reason"),
                              per.maj_reason.fillna("(no majority)").rename("human majority"))

    # --- confidence: does low model confidence go with disagreement? ---
    def group_stats(it):
        d = pd.concat([by_code[r["code"]] for r in it])
        ai, hh = d[d.kind == "AI-human"], d[d.kind == "human-human"]
        return {"AI-human reason agree": ai.r_agree.mean(),
                "AI-human opposed agree": ai.opp_agree.mean(),
                "AI-human weight within 1": (ai.w_diff.dropna() <= 1).mean(),
                "human-human reason agree": hh.r_agree.mean(),
                "human-human opposed agree": hh.opp_agree.mean(),
                "human-human weight within 1": (hh.w_diff <= 1).mean()}
    conf = {}
    for grp in ["low", "high"]:
        it = [r for r in items if r["conf_group"] == grp]
        conf[grp] = {k: est(it, (lambda kk: lambda x: group_stats(x)[kk])(k))
                     for k in group_stats(it)}
    conf["high_minus_low"] = {
        k: est(items, (lambda kk: lambda it: (
            group_stats([r for r in it if r["conf_group"] == "high"])[kk]
            - group_stats([r for r in it if r["conf_group"] == "low"])[kk])
            if {r["conf_group"] for r in it} == {"low", "high"} else np.nan)(k))
        for k in group_stats(items)}

    # field-specific confidence vs field-specific agreement (Spearman over reviews)
    ai_pairs = pairs[pairs.kind == "AI-human"].groupby("code").agg(
        r_agree=("r_agree", "mean"), w_diff=("w_diff", "mean"), opp_agree=("opp_agree", "mean"))
    pc = per.set_index("code").join(ai_pairs)
    field_conf = {
        "reason_confidence_vs_AI_human_reason_agree_spearman":
            round(float(pc.reason_confidence.corr(pc.r_agree, method="spearman")), 3),
        "weight_confidence_vs_AI_human_weight_diff_spearman":
            round(float(pc.weight_confidence.corr(pc.w_diff, method="spearman")), 3),
        "model_confidence_vs_human_reason_spread_spearman":
            round(float(pc.model_confidence.corr(pc.n_reason_distinct, method="spearman")), 3),
    }

    # --- routing simulation ---
    # An AI label "needs fixing" when it differs from the human majority (reason; opposed), or,
    # for weight, when it is more than 1 point from the human median. Send the k least confident
    # reviews (min confidence, ties broken at random, averaged over 200 tie orders) to humans.
    per["err_reason"] = per.maj_reason.notna() & (per.ai_reason != per.maj_reason)
    per["err_opposed"] = per.maj_opposed.notna() & (per.ai_opposed != per.maj_opposed)
    per["err_weight"] = per.ai_weight.notna() & ((per.ai_weight - per.h_weight_median).abs() > 1)
    per["err_any"] = per.err_reason | per.err_opposed | per.err_weight
    rng = np.random.default_rng(SEED)
    n = len(per)
    routing = {}
    for err in ["err_any", "err_reason", "err_weight", "err_opposed"]:
        total = int(per[err].sum())
        curves = []
        for _ in range(200):
            order = np.lexsort((rng.random(n), per.model_confidence.values))
            curves.append(np.cumsum(per[err].values[order]))
        caught = np.mean(curves, axis=0)
        routing[err] = {
            "total_errors": total,
            "caught_by_k": {int(k): round(float(caught[k - 1]), 2) for k in range(1, n + 1)},
            "random_by_k": {int(k): round(total * k / n, 2) for k in range(1, n + 1)},
            "share_caught_at_half": round(float(caught[n // 2 - 1] / total), 3) if total else None,
            # chance of catching at least this many in the first half by random selection
            "hypergeom_p_at_half": round(float(hypergeom.sf(round(caught[n // 2 - 1]) - 1, n,
                                                             total, n // 2)), 4) if total else None,
        }

    # --- breakdowns ---
    def summarize(df):
        it = df.to_dict("records")
        d = pd.concat([by_code[r["code"]] for r in it])
        ai, hh = d[d.kind == "AI-human"], d[d.kind == "human-human"]
        return pd.Series({"reviews": len(df),
                          "AI-human reason": ai.r_agree.mean(),
                          "human-human reason": hh.r_agree.mean(),
                          "AI-human opposed": ai.opp_agree.mean(),
                          "human-human opposed": hh.opp_agree.mean(),
                          "AI-human weight within1": (ai.w_diff.dropna() <= 1).mean(),
                          "human-human weight within1": (hh.w_diff <= 1).mean(),
                          "AI weight - human mean": (df.ai_weight - df.h_weight_mean).mean()})
    by_game = per.groupby("game").apply(summarize).round(2)
    by_rec = per.groupby("recommendation").apply(summarize).round(2)
    by_conf = per.groupby("conf_group").apply(summarize).round(2)
    reason_dist = pd.DataFrame({
        "AI (48 reviews)": per.ai_reason.value_counts(),
        "humans (all answers)": long.h_reason.value_counts(),
        "human majority": per.maj_reason.value_counts()}).fillna(0).astype(int)
    per_rater = long.assign(
        r_agree_ai=long.h_reason == long.ai_reason,
        opp_agree_ai=long.h_opposed == long.ai_opposed,
        w_diff_ai=(long.h_weight - long.ai_weight).abs()).groupby("rater").agg(
        reason_agree_with_AI=("r_agree_ai", "mean"),
        opposed_agree_with_AI=("opp_agree_ai", "mean"),
        weight_mad_vs_AI=("w_diff_ai", "mean"))
    raters = raters.join(per_rater).round(2)
    others = long[long.h_reason == "other"][["code", "rater", "h_reason_other", "ai_reason"]]

    out = {
        "n_raters": int(long.rater.nunique()), "n_reviews": int(per.shape[0]),
        "raters_per_review": int(long.groupby("code").rater.nunique().min()),
        "attention_checks_all_passed": bool((raters.attention == 2).all()),
        "human_human_alpha": alpha, "alpha_with_AI_as_4th_judge": alpha_with_ai,
        "pairwise": pairwise, "weight_leave_one_out": weight_loo,
        "weight_spearman_AI_vs_human_mean": weight_corr,
        "weight_AI_minus_human_mean": ai_minus_h,
        "weight_robustness": weight_robust,
        "AI_vs_human_majority": vs_majority,
        "confidence_groups": conf, "field_confidence": field_conf,
        "routing": {k: {kk: vv for kk, vv in v.items() if kk not in ("caught_by_k", "random_by_k")}
                    | {"caught_at_k": {k2: v["caught_by_k"][k2] for k2 in (6, 12, 24, 36)},
                       "random_at_k": {k2: v["random_by_k"][k2] for k2 in (6, 12, 24, 36)}}
                    for k, v in routing.items()},
        "human_other_reasons": others.h_reason_other.tolist(),
    }
    res = project_path("results")
    (res / "validation_analysis.json").write_text(json.dumps(out, indent=2, default=float),
                                                  encoding="utf-8")
    curve = pd.DataFrame({"k": range(1, n + 1)} | {
        f"{e} caught": list(routing[e]["caught_by_k"].values()) for e in routing} | {
        f"{e} random": list(routing[e]["random_by_k"].values()) for e in routing})
    with pd.ExcelWriter(res / "validation_tables.xlsx") as xw:
        raters.to_excel(xw, sheet_name="raters")
        by_game.to_excel(xw, sheet_name="by game")
        by_rec.to_excel(xw, sheet_name="by recommendation")
        by_conf.to_excel(xw, sheet_name="by confidence")
        reason_dist.to_excel(xw, sheet_name="reason distribution")
        reason_conf.to_excel(xw, sheet_name="reason AI vs majority")
        opp_table.to_excel(xw, sheet_name="opposed AI vs humans")
        curve.to_excel(xw, sheet_name="routing curve", index=False)
        per.drop(columns=[]).to_excel(xw, sheet_name="per review", index=False)
        others.to_excel(xw, sheet_name="human Other", index=False)
    per.to_csv(hdir / "validation_per_review.csv", index=False)

    print(json.dumps({k: out[k] for k in ["n_raters", "n_reviews", "raters_per_review",
                                          "attention_checks_all_passed"]}, indent=1))
    print("\nRaters\n", raters.to_string())
    print("\nHuman-human alpha", json.dumps(alpha))
    print("Alpha with AI as 4th judge", json.dumps(alpha_with_ai))
    print("\nPairwise", json.dumps(pairwise, indent=1))
    print("\nWeight LOO", json.dumps(weight_loo), "\nSpearman AI vs human mean", weight_corr,
          "\nAI - human mean weight", ai_minus_h)
    print("\nWeight robustness", json.dumps(weight_robust, indent=1))
    print("\nAI vs majority", json.dumps(vs_majority, indent=1))
    print("\n", opp_table.to_string())
    print("\n", reason_conf.to_string())
    print("\n", reason_dist.to_string())
    print("\nConfidence groups", json.dumps(conf, indent=1))
    print("\nField confidence", json.dumps(field_conf, indent=1))
    print("\nRouting", json.dumps(out["routing"], indent=1))
    print("\nBy game\n", by_game.to_string(), "\n\nBy recommendation\n", by_rec.to_string(),
          "\n\nBy confidence\n", by_conf.to_string())
    print("\nHuman 'Other' reasons:", others.h_reason_other.tolist())


if __name__ == "__main__":
    main()
