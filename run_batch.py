"""Batch runner: python3 -I run_batch.py METHODS SCENARIOS SEEDS OUT [vc ratio persist forecaster]

Runs are skipped if their output JSON already exists, so an interrupted batch can be restarted
with the same command.  Example:
    python3 -I run_batch.py B1,B2 S1,S2,S3,S4,S5 1-10 results/eval
    python3 -I run_batch.py P    S1,S2,S3,S4,S5 1-10 results/eval 0.85 1.7 3 model
"""
import sys, os, itertools, argparse
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def seeds(s):
    a, _, b = s.partition("-")
    return list(range(int(a), int(b or a) + 1))


REQUIRED = ("scenario", "method", "seed", "delay_all", "throughput", "queue_mean_heavy",
            "n_unfinished", "travel_time_all", "congestion_s_any")


def inspect(dest, m, vc, ra, pe):
    """Classify an existing result file: 'ok', 'incomplete', or a refusal message.

    A file on disk is only safe to skip if it parses, carries every metric the analysis
    reads, and -- for the lane methods -- was produced under the thresholds now requested.
    Anything else is reported rather than silently reused."""
    import json
    try:
        with open(dest) as f:
            r = json.load(f)
    except Exception as e:
        return "incomplete", f"unreadable ({type(e).__name__})"
    if not isinstance(r, dict):
        return "incomplete", "not a JSON object"
    missing = [k for k in REQUIRED if k not in r]
    if missing:
        return "incomplete", "missing " + ", ".join(missing)
    if r.get("scenario") is None or r.get("method") != m:
        return "incomplete", f"method on disk is {r.get('method')!r}, expected {m!r}"
    if m in ("B3", "P"):
        if "lane_utilisation_AB" not in r:
            return "incomplete", "missing lane_utilisation_AB"
        p = r.get("params")
        if not isinstance(p, dict):
            return "refuse", "no params recorded, so its thresholds cannot be verified"
        got = (p.get("vc"), p.get("ratio"), p.get("persist"))
        if None in got:
            return "refuse", f"params incomplete on disk: {p!r}"
        if got != (vc, ra, pe):
            return "refuse", (f"settings differ\n  on disk:   vc={got[0]} ratio={got[1]} persist={got[2]}"
                              f"\n  requested: vc={vc} ratio={ra} persist={pe}")
    return "ok", ""


def one(args):
    m, sc, sd, out, vc, ra, pe, fc = args
    dest = os.path.join(out, f"{sc}_{m}_seed{sd}.json")
    if os.path.exists(dest):
        # Skipping completed work is what makes an interrupted batch restartable. But a
        # truncated or mismatched file must never be skipped silently, so validate first.
        verdict, why = inspect(dest, m, vc, ra, pe)
        if verdict == "ok":
            return
        if verdict == "refuse":
            raise SystemExit(f"REFUSING TO SKIP {dest}\n  {why}\n"
                             "  Write to a new output folder instead of mixing run sets.")
        print(f"RE-RUNNING {dest}: {why}", flush=True)
        os.remove(dest)
    import run_sim
    ns = argparse.Namespace(scenario=sc, method=m, seed=sd, out=out, vc=vc, ratio=ra, persist=pe,
                            forecaster=fc,
                            model_path=os.path.join(run_sim.HERE, "models", "forecaster.pt"))
    run_sim.run(ns)


if __name__ == "__main__":
    M, S, SD, out = sys.argv[1].split(","), sys.argv[2].split(","), seeds(sys.argv[3]), sys.argv[4]
    vc, ra, pe = (float(sys.argv[5]), float(sys.argv[6]), int(sys.argv[7])) if len(sys.argv) > 7 else (0.9, 1.5, 3)
    fc = sys.argv[8] if len(sys.argv) > 8 else "model"
    jobs = [(m, sc, sd, out, vc, ra, pe, fc) for m, sc, sd in itertools.product(M, S, SD)]
    with Pool(max(1, os.cpu_count() - 1)) as p:
        p.map(one, jobs, chunksize=1)
    print("done", len(jobs))
