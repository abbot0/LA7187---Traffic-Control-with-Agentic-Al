"""Calibration grid on seeds 101-110 over S2-S5, for B3 and for the proposed method.

    python3 -I calibrate.py B3          run the grid and write the summary
    python3 -I calibrate.py P  pick     re-pick the winner from runs already on disk

27 candidates: v/c {0.85,0.90,0.95} x ratio {1.3,1.5,1.7} x persistence {2,3,4}.
Winner: lowest mean delay among candidates that stay within 4 switches per hour.
The full candidate table is written out so the selection and any tie-break can be checked.
"""
import sys, os, json, glob, itertools, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from multiprocessing import Pool
import run_batch

HERE = os.path.dirname(os.path.abspath(__file__))
GRID = list(itertools.product([0.85, 0.90, 0.95], [1.3, 1.5, 1.7], [2, 3, 4]))
SC, SEEDS = ["S2", "S3", "S4", "S5"], range(101, 111)


def out(m, c):
    return f"{HERE}/results/calib_fixed/{m}/vc{c[0]}_r{c[1]}_p{c[2]}"


def pick(m):
    best, table = None, []
    for c in GRID:
        rs = [json.load(open(f)) for f in glob.glob(out(m, c) + "/*_seed*.json")]
        if len(rs) < len(SC) * len(SEEDS):
            continue
        d = float(np.mean([r["delay_all"] for r in rs]))
        sw = float(np.mean([r["switches_per_hour"] for r in rs]))
        row = {"vc": c[0], "ratio": c[1], "persist": c[2], "mean_delay": d,
               "mean_switches_per_hour": sw, "n_runs": len(rs)}
        table.append(row)
        if sw <= 4 and (best is None or d < best["mean_delay"]):
            best = row
    ties = [r for r in table if best and abs(r["mean_delay"] - best["mean_delay"]) < 1e-9]
    json.dump({"method": m, "grid_order": "vc, ratio, persist", "table": table, "winner": best,
               "tied_with_winner": ties,
               "tie_break": "first in grid order" if len(ties) > 1 else None},
              open(f"{HERE}/results/calib_fixed_{m}.json", "w"), indent=1)
    print(json.dumps(best))


if __name__ == "__main__":
    m = sys.argv[1]
    if len(sys.argv) > 2 and sys.argv[2] == "pick":
        pick(m); sys.exit()
    fc = "naive" if m == "B3" else "model"
    jobs = [(m, sc, sd, out(m, c), c[0], c[1], c[2], fc)
            for c in GRID for sc in SC for sd in SEEDS]
    with Pool(max(1, os.cpu_count())) as p:
        p.map(run_batch.one, jobs, chunksize=4)
    pick(m)
