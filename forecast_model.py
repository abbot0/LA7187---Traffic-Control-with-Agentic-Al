"""Quick table of mean +/- SD per scenario x method, plus a CSV of every run."""
import glob, json, sys, csv, numpy as np

d = sys.argv[1] if len(sys.argv) > 1 else "results/eval"
rows = [json.load(open(f)) for f in sorted(glob.glob(f"{d}/*_seed*.json"))]
keys = ["delay_all", "delay_corridor", "delay_A", "delay_B", "delay_side", "travel_time_all",
        "throughput", "queue_mean_heavy", "queue_max_A", "queue_max_B", "congestion_s_any",
        "switches_per_hour", "unnecessary_switches", "aborted", "swing_lane_violations",
        "guard_blocked_decisions", "first_switch_time_s", "n_unfinished"]
with open(f"{d}/all_runs.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["scenario", "method", "seed"] + keys)
    for r in rows:
        w.writerow([r["scenario"], r["method"], r["seed"]] + [r.get(k) for k in keys])
out = {}
for sc in sorted({r["scenario"] for r in rows}):
    for m in ["B1", "B2", "B3", "P"]:
        rs = [r for r in rows if r["scenario"] == sc and r["method"] == m]
        if not rs:
            continue
        out[f"{sc}_{m}"] = {"n": len(rs), **{
            k: (float(np.mean([r[k] for r in rs])),
                float(np.std([r[k] for r in rs], ddof=1)) if len(rs) > 1 else 0.0)
            for k in keys if rs[0].get(k) is not None}}
json.dump(out, open(f"{d}/summary.json", "w"), indent=1)
print(f"{'':9}{'n':>3}{'delay':>14}{'queue':>14}{'thru':>14}{'sw/h':>7}{'unn':>6}{'viol':>6}")
for k, v in out.items():
    f = lambda x: f"{v[x][0]:.1f}±{v[x][1]:.1f}" if x in v else "-"
    print(f"{k:9}{v['n']:>3}{f('delay_all'):>14}{f('queue_mean_heavy'):>14}"
          f"{f('throughput'):>14}{f('switches_per_hour'):>7}{f('unnecessary_switches'):>6}"
          f"{f('swing_lane_violations'):>6}")
