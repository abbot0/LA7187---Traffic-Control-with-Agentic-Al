#!/usr/bin/env python3
"""Check the paper's own numbers against the saved run records.

This reads the claims OUT OF the paper source -- the three tables are parsed row by
row, and prose claims are matched by pattern -- then recomputes each quantity from
results/eval_fixed and results/model_bakeoff3.json and compares. No expected value is
stored in this script, so editing the paper changes what is checked. A claim this
script cannot locate in the text is reported as NOT FOUND rather than passing silently.

Usage:  python3 -I verify_paper.py [path/to/paper.tex]
"""
import glob, json, os, re, sys
import numpy as np
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "paper", "LA7187_paper_IEEE.tex")
RUNS = os.path.join(HERE, "results", "eval_fixed")
BAKE = os.path.join(HERE, "results", "model_bakeoff3.json")

if not os.path.exists(TEX):
    sys.exit(f"paper source not found: {TEX}\n"
             "Pass the path as an argument, e.g.  python3 -I verify_paper.py path/to/paper.tex")
if not glob.glob(os.path.join(RUNS, "*_seed*.json")):
    sys.exit(f"no run records in {RUNS}\nRun ./rerun.sh first.")

tex = open(TEX).read()
R = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(RUNS, "*_seed*.json")))]

fails, checked, notfound = [], 0, []

WORDS = {"zero":0,"one":1,"two":2,"three":3,"four":4,"five":5,"six":6,"seven":7,
         "eight":8,"nine":9,"ten":10,"eleven":11,"twelve":12,"seventeen":17}

def num(s):
    if s.strip().lower() in WORDS:          # the paper spells small counts as words
        return float(WORDS[s.strip().lower()])
    return float(s.replace("$", "").replace("\\%", "").replace("{,}", "").replace(",", "")
                  .replace("--", "-").replace("−", "-").strip())

def cmp(label, claimed, actual, tol):
    global checked
    checked += 1
    ok = abs(claimed - actual) <= tol
    print(f"{'OK ' if ok else 'BAD'} {label}: paper {claimed}  data {actual:.4f}")
    if not ok:
        fails.append(f"{label}: paper says {claimed}, data gives {actual:.4f}")

def series(sc, m, k):
    return {r["seed"]: r[k] for r in R if r["scenario"] == sc and r["method"] == m and r.get(k) is not None}

def mean(sc, m, k):
    return float(np.mean(list(series(sc, m, k).values())))

def ci(sc, m, k):
    v = np.array(list(series(sc, m, k).values()), float)
    return float(stats.t.ppf(0.975, len(v) - 1) * v.std(ddof=1) / np.sqrt(len(v))) if v.std() > 0 else 0.0

def paired(sc, a, b, k):
    x, y = series(sc, a, k), series(sc, b, k)
    s = sorted(set(x) & set(y))
    X = np.array([x[i] for i in s], float); Y = np.array([y[i] for i in s], float)
    d = (X.mean() - Y.mean()) / Y.mean() * 100 if Y.mean() else 0.0
    t = stats.ttest_rel(X, Y).pvalue
    try:
        w = stats.wilcoxon(X, Y).pvalue
    except ValueError:
        w = 1.0
    return d, t, w

def table_rows(caption_fragment):
    """Return the body rows of the table whose caption contains the fragment."""
    i = tex.find(caption_fragment)
    if i < 0:
        return None
    body = tex[tex.index("\\midrule", i) + 8: tex.index("\\bottomrule", i)]
    return [r.strip() for r in body.strip().split("\\\\") if r.strip()]

# ---------------------------------------------------------------- Table I: delay means
print("--- Table I, mean delay and confidence intervals, parsed from the paper ---")
rows = table_rows("Mean delay per vehicle (s), with 95")
if rows is None:
    notfound.append("Table I (mean delay)")
else:
    for row in rows:
        cells = [c.strip() for c in row.split("&")]
        sc = cells[0]
        for m, cell in zip(("B1", "B2", "B3", "Proposed"), cells[1:5]):
            mm = "P" if m == "Proposed" else m
            val, half = cell.split("$\\pm$")
            cmp(f"TableI {sc} {mm} mean", num(val), mean(sc, mm, "delay_all"), 0.05)
            cmp(f"TableI {sc} {mm} CI", num(half), ci(sc, mm, "delay_all"), 0.05)

# ------------------------------------------------- Table II: paired changes and p-values
print("\n--- Table II, paired changes against B2 and B3, parsed from the paper ---")
rows = table_rows("Paired change in delay for the proposed method")
if rows is None:
    notfound.append("Table II (paired changes)")
else:
    for row in rows:
        c = [x.strip() for x in row.split("&")]
        sc = c[0]
        for base, (dc, tc, wc) in (("B2", (c[1], c[2], c[3])), ("B3", (c[4], c[5], c[6]))):
            d, t, w = paired(sc, "P", base, "delay_all")
            cmp(f"TableII {sc} vs{base} delta", num(dc), d, 0.06)
            if "<" not in tc:
                cmp(f"TableII {sc} vs{base} p_t", num(tc), t, 0.002)
            elif t >= 0.001:
                fails.append(f"TableII {sc} vs{base}: paper says p_t<0.001 but data gives {t:.4f}")
            if "<" not in wc:
                cmp(f"TableII {sc} vs{base} p_w", num(wc), w, 0.002)

# ---------------------------------------- Table III: forecaster benchmark vs saved JSON
print("\n--- Table III, forecaster benchmark, parsed from the paper ---")
rows = table_rows("Forecaster benchmark on the test seeds")
if rows is None or not os.path.exists(BAKE):
    notfound.append("Table III (forecaster benchmark)")
else:
    bake = {b["model"]: b for b in json.load(open(BAKE))}
    alias = {"CNN-LSTM": "CNNLSTM", "MLP": "MLP", "LSTM": "LSTM", "BiLSTM": "BILSTM",
             "GRU (selected)": "GRU", "Gradient boosting": "gradient boosting",
             "Ridge regression": "ridge", "Last interval": "last interval",
             "Historical average": "historical average"}
    for row in rows:
        c = [x.strip() for x in row.split("&")]
        key = alias.get(c[0])
        if key not in bake:
            notfound.append(f"Table III row {c[0]!r}"); continue
        b = bake[key]
        cmp(f"TableIII {c[0]} MAE", num(c[1].split("$\\pm$")[0]), b["test_MAE_mean"], 0.05)
        cmp(f"TableIII {c[0]} MAPE", num(c[2]), b["MAPE"], 0.05)
        cmp(f"TableIII {c[0]} agreement", num(c[3]), b["agreement"], 0.05)

# ------------------------------------------------------- prose claims, matched by pattern
print("\n--- prose claims, located in the paper text ---")

def prose(label, pattern, actual, tol, group=1):
    """Find a number in the paper by pattern and compare it with the data."""
    m = re.search(pattern, tex)
    if not m:
        notfound.append(label)
        print(f"NOT FOUND {label}: pattern did not match the paper text")
        return
    cmp(label, num(m.group(group)), actual, tol)

q = lambda sc, base: paired(sc, "P", base, "queue_mean_heavy")
d1 = [paired(sc, "P", "B1", "delay_all")[0] for sc in ("S1", "S2", "S3", "S4", "S5")]
qb2 = [q(sc, "B2")[0] for sc in ("S2", "S3", "S4", "S5")]
qb1 = [q(sc, "B1")[0] for sc in ("S2", "S3", "S4", "S5")]
sw = lambda m: sum(round(r["switches_per_hour"] * 2) for r in R if r["method"] == m)

prose("prose delay vs B1 best", r"reduces delay by between [\d.]+\\% and ([\d.]+)\\%", -min(d1), 0.06)
prose("prose delay vs B1 worst", r"reduces delay by between ([\d.]+)\\% and [\d.]+\\%", -max(d1), 0.06)
prose("prose queue vs B1 low", r"falls by ([\d.]+)\\% to [\d.]+\\% against fixed-time", -max(qb1), 0.06)
prose("prose queue vs B1 high", r"falls by [\d.]+\\% to ([\d.]+)\\% against fixed-time", -min(qb1), 0.06)
prose("prose queue vs B2 low", r"by ([\d.]+)\\% to [\d.]+\\% against actuated control", -max(qb2), 0.06)
prose("prose queue vs B2 high", r"by [\d.]+\\% to ([\d.]+)\\% against actuated control", -min(qb2), 0.06)
prose("prose S5 queue vs B3", r"only S5 moves, by \$-([\d.]+)\\%\$", -q("S5", "B3")[0], 0.06)
prose("prose total switches P", r"the proposed method made (\d+) switches", sw("P"), 0.5)
prose("prose total switches B3", r"and the reactive policy (\d+)", sw("B3"), 0.5)
prose("prose unnecessary switches", r"(\w+) of the proposed method's \d+ switches were unnecessary",
      sum(r.get("unnecessary_switches", 0) or 0 for r in R if r["method"] == "P"), 0.5)
prose("prose guard refusals", r"(\w+) decisions satisfied the trigger before",
      sum(r.get("guard_blocked_decisions", 0) or 0 for r in R if r["method"] == "P"), 0.5)
prose("prose S1 switches", r"switches (\w+) times across its ten S1 runs",
      sum(round(r["switches_per_hour"] * 2) for r in R if r["method"] == "P" and r["scenario"] == "S1"), 0.5)
# The paper gives the three flow shares in one sentence: "...21.3\% of its direction's
# discharged flow in S2, 21.7\% in S4 and 16.0\% in S5...". Match all three from it.
share = re.search(r"([\d.]+)\\% of its direction's discharged flow in S2, ([\d.]+)\\% in S4 "
                  r"and ([\d.]+)\\% in S5", tex)
if not share:
    notfound.append("prose flow shares (S2, S4, S5)")
    print("NOT FOUND prose flow shares: pattern did not match the paper text")
else:
    for g, sc in ((1, "S2"), (2, "S4"), (3, "S5")):
        lu = [r["lane_utilisation_AB"] for r in R
              if r["scenario"] == sc and r["method"] == "P" and r.get("lane_utilisation_AB")]
        cmp(f"prose flow share {sc}", num(share.group(g)),
            float(np.mean([x["flow_share_pct_swing"] for x in lu])), 0.06)

# ------------------------------------------------------------------------------- summary
print(f"\nchecked {checked} numbers parsed from {os.path.relpath(TEX, HERE)}")
if notfound:
    print(f"NOT FOUND in the paper text ({len(notfound)}):")
    for n in notfound:
        print("   ", n)
print("FAILURES:", fails if fails else "none")
sys.exit(1 if (fails or notfound) else 0)
