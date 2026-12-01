"""Final tables: mean with 95% CI per scenario and method, and paired comparisons by seed.

The independent unit is one run, that is one seed within one scenario, so n = 10.
Methods are paired seed by seed within a scenario; results are never pooled across scenarios.
"""
import glob, json, os, numpy as np
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
d = f"{HERE}/results/eval_fixed"
rows = [json.load(open(f)) for f in sorted(glob.glob(f"{d}/*_seed*.json"))]
M = ["delay_all", "travel_time_all", "queue_mean_heavy", "queue_max_A", "queue_max_B",
     "congestion_s_any", "throughput", "switches_per_hour", "unnecessary_switches",
     "aborted", "swing_lane_violations", "guard_blocked_decisions"]


def get(sc, m, k):
    return {r["seed"]: r[k] for r in rows if r["scenario"] == sc and r["method"] == m
            and r.get(k) is not None}


def ci(x):
    x = np.array(x, float)
    h = stats.t.ppf(0.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x)) if len(x) > 1 else 0.0
    return float(x.mean()), float(h)


out = {"means": {}, "paired": {}, "safety": {}}
lines = ["scenario,method,metric,mean,ci95_half_width,n"]
for sc in ["S1", "S2", "S3", "S4", "S5"]:
    for m in ["B1", "B2", "B3", "P"]:
        for k in M:
            g = get(sc, m, k)
            if g:
                mu, h = ci(list(g.values()))
                out["means"][f"{sc}|{m}|{k}"] = [mu, h, len(g)]
                lines.append(f"{sc},{m},{k},{mu:.3f},{h:.3f},{len(g)}")
        v = get(sc, m, "swing_lane_violations")
        if v:
            fs = [r.get("first_switch_time_s") for r in rows
                  if r["scenario"] == sc and r["method"] == m and r.get("first_switch_time_s")]
            out["safety"][f"{sc}|{m}"] = {"runs": len(v), "total_violations": int(sum(v.values())),
                                          "runs_with_violation": int(sum(1 for x in v.values() if x)),
                                          "earliest_switch_s": (min(fs) if fs else None)}
    for base in ["B1", "B2", "B3"]:
        for k in ["delay_all", "queue_mean_heavy", "throughput"]:
            a, b = get(sc, "P", k), get(sc, base, k)
            s = sorted(set(a) & set(b))
            if len(s) < 3:
                continue
            x, y = np.array([a[i] for i in s]), np.array([b[i] for i in s])
            pc = (x.mean() - y.mean()) / y.mean() * 100 if y.mean() else 0.0
            t = stats.ttest_rel(x, y).pvalue
            try:
                w = stats.wilcoxon(x, y).pvalue
            except ValueError:
                w = 1.0
            out["paired"][f"{sc}|P_vs_{base}|{k}"] = {"pct_change": float(pc), "p_ttest": float(t),
                                                      "p_wilcoxon": float(w), "n": len(s)}

json.dump(out, open(f"{HERE}/results/final_summary_fixed.json", "w"), indent=1)
open(f"{HERE}/results/final_means_fixed.csv", "w").write("\n".join(lines))
print("safety (all runs):", json.dumps(out["safety"], indent=1))
for k, v in out["paired"].items():
    if k.endswith("delay_all"):
        print(f"{k}  {v['pct_change']:+.1f}%  p_t={v['p_ttest']:.3f}  p_w={v['p_wilcoxon']:.3f}")
