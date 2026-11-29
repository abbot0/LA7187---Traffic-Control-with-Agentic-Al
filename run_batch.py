"""Batch runner: python3 -I run_batch.py METHODS SCENARIOS SEEDS OUT [vc ratio persist forecaster]

Runs are skipped if their output JSON already exists, so an interrupted batch can be restarted
with the same command.  Example:
    python3 -I run_batch.py B1,B2 S1,S2,S3,S4,S5 1-10 results/eval
    python3 -I run_batch.py P    S1,S2,S3,S4,S5 1-10 results/eval 0.95 1.3 2 model
"""
import sys, os, itertools, argparse
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def seeds(s):
    a, _, b = s.partition("-")
    return list(range(int(a), int(b or a) + 1))


def one(args):
    m, sc, sd, out, vc, ra, pe, fc = args
    if os.path.exists(os.path.join(out, f"{sc}_{m}_seed{sd}.json")):
        return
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
