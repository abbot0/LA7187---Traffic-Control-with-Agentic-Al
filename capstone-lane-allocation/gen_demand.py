"""Generate demand route files: one file per (scenario, seed), reused for every method.

Rates are veh/h per direction, piecewise linear in minutes from the start of the run.
Run length 130 min; metrics later exclude the first 10 min.  Arrivals are Poisson (thinning),
with a burst rule (each 5-min bin and direction: probability 0.10 of x1.2) and, for S4,
three 5-min +20% surges on the heavy direction (start between t=50 and t=95 min, >= 10 min apart).
Side streets: 250 veh/h per approach, through only, in every scenario.
"""
import os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RUN_MIN = 130
SIDE_RATE = 250.0
LEGACY_RATE_MAX = 3000.0   # thinning ceiling used for the published S1-S5 run set
SCEN = {"S1": 0, "S2": 1, "S3": 2, "S4": 3, "S5": 4}

# (minute, rateA, rateB) knots
PROFILES = {
    "S1": [(0, 1200, 1200), (130, 1200, 1200)],
    "S2": [(0, 1200, 1200), (30, 1200, 1200), (50, 2400, 800), (100, 2400, 800), (120, 1200, 1200), (130, 1200, 1200)],
    "S5": [(0, 1200, 1200), (30, 1200, 1200), (45, 2400, 800), (75, 2400, 800), (95, 800, 2400),
           (115, 800, 2400), (125, 1200, 1200), (130, 1200, 1200)],
}
PROFILES["S3"] = [(t, b, a) for (t, a, b) in PROFILES["S2"]]


def _register_peak_variant(scen):
    """S2xNNNN: the S2 profile with the heavy-direction (A) peak replaced by NNNN veh/h.
    Used for the demand-capacity sweep; the light direction and all timings are unchanged."""
    if scen in PROFILES:
        return
    base, _, peak = scen.partition("x")
    peak = float(peak)
    PROFILES[scen] = [(t, (peak if a > 1200 else a), b) for (t, a, b) in PROFILES[base]]
    SCEN[scen] = 100 + int(peak) % 97
PROFILES["S4"] = PROFILES["S2"]


def interp(knots, tmin):
    ts = [k[0] for k in knots]
    return (np.interp(tmin, ts, [k[1] for k in knots]), np.interp(tmin, ts, [k[2] for k in knots]))


def build_rate_fns(scen, seed):
    _register_peak_variant(scen)
    """Return (rateA(t_s), rateB(t_s), info) with burst and surge multipliers drawn from the seed."""
    rng = np.random.default_rng(seed * 10 + SCEN[scen])
    nb = RUN_MIN // 5 + 1
    burstA = np.where(rng.random(nb) < 0.10, 1.2, 1.0)
    burstB = np.where(rng.random(nb) < 0.10, 1.2, 1.0)
    surges = []
    if scen == "S4":
        while True:
            s = np.sort(rng.uniform(50, 95, 3))
            if np.all(np.diff(s) >= 10):
                surges = [float(x) for x in s]
                break
    knots = PROFILES[scen]

    def rates(t_s):
        tm = t_s / 60.0
        a, b = interp(knots, tm)
        k = int(tm // 5)
        a *= burstA[k]
        b *= burstB[k]
        for s in surges:  # heavy direction of S4 is A (S2 pattern)
            if s <= tm < s + 5:
                a *= 1.2
        return a, b

    return rates, {"burstA_bins": [int(i) for i in np.where(burstA > 1)[0]],
                   "burstB_bins": [int(i) for i in np.where(burstB > 1)[0]], "surges_min": surges}


def poisson_times(rate_fn, t_end, rng, rate_max):
    t, out = 0.0, []
    while True:
        t += rng.exponential(3600.0 / rate_max)
        if t >= t_end:
            return out
        if rng.random() < rate_fn(t) / rate_max:
            out.append(t)


def generate(scen, seed, out_dir):
    _register_peak_variant(scen)
    os.makedirs(out_dir, exist_ok=True)
    rates, info = build_rate_fns(scen, seed)
    rng = np.random.default_rng(seed * 10 + SCEN[scen] + 7777)
    T = RUN_MIN * 60.0
    # The thinning ceiling is part of the random stream: changing it changes the draws even when
    # nothing is clamped. S1-S5 therefore keep the original 3000.0 so the published run set stays
    # reproducible. Sweep variants (S2xNNNN) need a higher ceiling and use a scaled one.
    # Known limitation of the original value: in S4 a +20% surge coinciding with a +20% burst bin
    # reaches 3456 veh/h and is clipped to 3000. S1, S2, S3 and S5 peak at 2880 and are never clipped.
    peak = max(max(a, b) for (_, a, b) in PROFILES[scen])
    rmax = LEGACY_RATE_MAX if peak <= 2400 else peak * 1.5 + 100.0
    arrA = poisson_times(lambda t: rates(t)[0], T, rng, rmax)
    arrB = poisson_times(lambda t: rates(t)[1], T, rng, rmax)
    veh = [(t, "A", "rA") for t in arrA] + [(t, "B", "rB") for t in arrB]
    side_routes = ["rN1S1", "rS1N1", "rN2S2", "rS2N2"]
    for r in side_routes:
        for t in poisson_times(lambda t: SIDE_RATE, T, rng, SIDE_RATE):
            veh.append((t, "S", r))
    veh.sort(key=lambda x: x[0])
    path = os.path.join(out_dir, f"{scen}_seed{seed}.rou.xml")
    with open(path, "w") as f:
        f.write('<routes>\n <vType id="car" vClass="passenger"/>\n')
        for rid, edges in [("rA", "AB outA"), ("rB", "BA outB"), ("rN1S1", "sN1in sS1out"),
                           ("rS1N1", "sS1in sN1out"), ("rN2S2", "sN2in sS2out"), ("rS2N2", "sS2in sN2out")]:
            f.write(f' <route id="{rid}" edges="{edges}"/>\n')
        for i, (t, kind, r) in enumerate(veh):
            f.write(f' <vehicle id="{kind}{i}" type="car" route="{r}" depart="{t:.2f}" departLane="best" '
                    f'departSpeed="max"/>\n')
        f.write("</routes>\n")
    meta = {"scenario": scen, "seed": seed, "nA": len(arrA), "nB": len(arrB), "nSide": len(veh) - len(arrA) - len(arrB), **info}
    return path, meta


if __name__ == "__main__":
    import sys, json
    scen, seed = sys.argv[1], int(sys.argv[2])
    p, m = generate(scen, seed, os.path.join(HERE, "demand"))
    print(p, json.dumps(m))
