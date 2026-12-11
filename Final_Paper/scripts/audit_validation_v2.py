"""Reproduce exploratory validation and aggregate corpus checks using the standard library.
Run from any working directory: python Final_Paper/scripts/audit_validation_v2.py
"""
import csv
import itertools
import json
from collections import Counter, defaultdict
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
with (ROOT / "data/human/validation_per_review.csv").open(newline="", encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))

def flagged(row, field="err_any"):
    return row[field].lower() == "true"

def tail(N, K, n, observed):
    return sum(comb(K, k) * comb(N-K, n-k) / comb(N, n)
               for k in range(max(observed, n-(N-K)), min(K, n)+1))

def complete(row):
    return all(row[k] for k in ("maj_reason", "maj_opposed", "ai_weight", "h_weight_median"))

assert len(rows) == 48
pairs = defaultdict(dict)
for row in rows:
    key = tuple(row[k] for k in ("form", "game", "recommendation"))
    assert row["conf_group"] not in pairs[key]
    pairs[key][row["conf_group"]] = flagged(row)
assert len(pairs) == 24 and all(set(p) == {"low", "high"} for p in pairs.values())
counts = Counter((p["low"], p["high"]) for p in pairs.values())
a, b = counts[True, False], counts[False, True]
print("Pairs (low, high):", counts)
print("Matched one-sided p:", sum(comb(a+b, k) for k in range(a, a+b+1)) / 2**(a+b))
for group in ("low", "high"):
    s = [r for r in rows if r["conf_group"] == group]
    cc = [r for r in s if complete(r)]
    print(group, "any", sum(map(flagged, s)), "/", len(s),
          "complete-case", sum(map(flagged, cc)), "/", len(cc))
    for field, available in [
        ("err_reason", lambda r: bool(r["maj_reason"])),
        ("err_weight", lambda r: bool(r["ai_weight"] and r["h_weight_median"])),
        ("err_opposed", lambda r: bool(r["maj_opposed"])),
    ]:
        avail = [r for r in s if available(r)]
        print(field, sum(flagged(r, field) for r in avail), "/", len(avail))

for key in ("form", "game", "recommendation"):
    for v in sorted({r[key] for r in rows}):
        print(key, v, [(g, sum(flagged(r) for r in rows if r[key]==v and r["conf_group"]==g),
                         sum(r[key]==v and r["conf_group"]==g for r in rows)) for g in ("low", "high")])

N = len(rows)
K = sum(map(flagged, rows))
n = sum(r["conf_group"] == "low" for r in rows)
obs = sum(flagged(r) for r in rows if r["conf_group"] == "low")
print("Uniform random expected", n*K/N, "one-sided p", tail(N,K,n,obs))
dist = {0: 1.0}
for form in sorted({r["form"] for r in rows}):
    rr = [r for r in rows if r["form"] == form]
    Nf, Kf = len(rr), sum(map(flagged, rr))
    nf = sum(r["conf_group"] == "low" for r in rr)
    next_dist = defaultdict(float)
    for i, prob in dist.items():
        for k in range(max(0, nf-(Nf-Kf)), min(Kf,nf)+1):
            next_dist[i+k] += prob*comb(Kf,k)*comb(Nf-Kf,nf-k)/comb(Nf,nf)
    dist = next_dist
print("Form-stratified one-sided p:", sum(v for k,v in dist.items() if k>=obs))

j = json.loads((ROOT / "results/step2_label_summary_v2.json").read_text())
for game, v in j["by_game"].items():
    print(game, [(g,v[g]["n_opposed"],v[g]["n"]) for g in ("recommended","not recommended")])
for g in ("recommended", "not recommended"):
    cells = [v[g] for name,v in j["by_game"].items() if name != "Borderlands 3"]
    print("Excluding Borderlands 3", g, sum(c["n_opposed"] for c in cells), "/", sum(c["n"] for c in cells))
