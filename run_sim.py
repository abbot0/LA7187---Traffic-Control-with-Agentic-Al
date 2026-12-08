"""Run one SUMO experiment: scenario x method x seed.

Methods
  B1  fixed-time signals (program b1), swing lane closed (2+2)
  B2  SUMO actuated signals (program b2), swing lane closed
  B3  actuated signals + reactive lane allocation (measured last-15-min flow)
  P   actuated signals + forecast-driven lane allocation (forecast model)

Metrics use vehicles whose scheduled departure is >= 10 min (warm-up excluded).
Delay = SUMO timeLoss + insertion delay (time waiting to enter the corridor).
"""
import argparse, gzip, json, os, shutil, sys, time
import xml.etree.ElementTree as ET
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import libsumo as traci

HERE = os.path.dirname(os.path.abspath(__file__))
NET = os.path.join(HERE, "network", "corridor.net.xml")
TLS = os.path.join(HERE, "network", "tls.add.xml")
WARMUP_S = 600
RUN_S = 130 * 60
MEASURE_S = RUN_S - WARMUP_S   # 120 min: the window every reported rate is divided by
HARD_STOP_S = 6 * 3600
LANES = {"A": "AB_2", "B": "BA_2"}
OPEN, CLOSED = ["passenger"], ["authority"]
FF_TRAVERSE = 1000.0 / 13.89  # about 72 s
NO_SWITCH_BEFORE_S = 1800     # hard guard: no lane change in the first 30 min (padded forecast window)


class Forecaster:
    """Returns forecast flow (veh/h) for the next 15 min per direction from 1-minute entry counts."""

    def __init__(self, kind="naive", model_path=None):
        self.kind = kind
        self.model = None
        if kind == "model":
            from forecast_model import load_model
            self.model = load_model(model_path)

    def __call__(self, cA, cB):
        if self.kind == "naive":  # same-as-last-interval = measured flow of the last 15 min
            return sum(cA[-15:]) * 4.0, sum(cB[-15:]) * 4.0
        a, b = self.model.predict(cA, cB)  # next-15-min totals
        return a * 4.0, b * 4.0


class LaneController:
    def __init__(self, forecast, vc=0.90, ratio=1.5, persist=3, revert_ratio=1.2, revert_vc=0.75,
                 hold_s=600, cap_per_hour=4, abort_s=180, cap_unit=1000.0,
                 no_switch_before_s=NO_SWITCH_BEFORE_S):
        self.f, self.vc, self.ratio, self.persist = forecast, vc, ratio, persist
        self.revert_ratio, self.revert_vc = revert_ratio, revert_vc
        self.hold_s, self.cap, self.abort_s, self.unit = hold_s, cap_per_hour, abort_s, cap_unit
        self.no_switch_before_s = no_switch_before_s
        self.blocked_by_guard = 0   # decisions that met the trigger but were refused by the guard
        self.state = "closed"       # closed | A | B | clearing
        self.hold_until = 0
        self.cnt = {"A": 0, "B": 0, "R": 0}
        self.initiated = []         # times switches were initiated
        self.completed = []         # (t_complete, from_state, to_state)
        self.events = []
        self.clr = None
        self.decisions = []

    def log(self, t, msg, **kw):
        self.events.append({"t": t, **{"msg": msg}, **kw})

    # Junction-internal lanes are separate lanes in SUMO and inherit the directional lane's
    # permissions when the network is built. Setting the directional lane alone leaves the
    # internal lane closed, so a vehicle can enter the swing lane but cannot cross the junction
    # from it. Every permission change must therefore cover both.
    _via_cache = {}

    @staticmethod
    def via_lanes(lane):
        if lane not in LaneController._via_cache:
            LaneController._via_cache[lane] = [l[4] for l in traci.lane.getLinks(lane)
                                               if len(l) > 4 and l[4] and l[4].startswith(":")]
        return LaneController._via_cache[lane]

    def _set(self, d, open_):
        perm = OPEN if open_ else CLOSED
        traci.lane.setAllowed(LANES[d], perm)
        for v in LaneController.via_lanes(LANES[d]):
            traci.lane.setAllowed(v, perm)

    def decide(self, t, cA, cB):
        fA, fB = self.f(cA, cB)
        if self.clr is not None:
            return
        la = 3 if self.state == "A" else 2
        lb = 3 if self.state == "B" else 2
        vcA, vcB = fA / (la * self.unit), fB / (lb * self.unit)
        rAB, rBA = fA / max(fB, 1.0), fB / max(fA, 1.0)
        trigA = vcA >= self.vc and rAB >= self.ratio and fB / (2 * self.unit) <= 0.80
        trigB = vcB >= self.vc and rBA >= self.ratio and fA / (2 * self.unit) <= 0.80
        self.cnt["A"] = self.cnt["A"] + 1 if (trigA and self.state != "A") else 0
        self.cnt["B"] = self.cnt["B"] + 1 if (trigB and self.state != "B") else 0
        rev = False
        if self.state == "A":
            rev = rAB <= self.revert_ratio or fA / (2 * self.unit) <= self.revert_vc
        elif self.state == "B":
            rev = rBA <= self.revert_ratio or fB / (2 * self.unit) <= self.revert_vc
        self.cnt["R"] = self.cnt["R"] + 1 if rev else 0
        self.decisions.append((t, round(fA), round(fB), round(vcA, 3), round(vcB, 3)))
        would_fire = (self.cnt["A"] >= self.persist or self.cnt["B"] >= self.persist
                      or self.cnt["R"] >= self.persist)
        if t < self.no_switch_before_s:
            # Hard guard. Before 30 min the input window is zero-padded, and no assumption is made
            # about what a recurrent network returns for a padded window, so no switch is permitted.
            if would_fire:
                self.blocked_by_guard += 1
                self.log(t, "guard blocked switch (t < %d s)" % self.no_switch_before_s)
            return
        if t < self.hold_until:
            return
        recent = [x for x in self.initiated if t - x < 3600]
        if len(recent) >= self.cap:
            return
        target = None
        if self.cnt["A"] >= self.persist:
            target = "A"
        elif self.cnt["B"] >= self.persist:
            target = "B"
        elif self.cnt["R"] >= self.persist:
            target = "closed"
        if target is not None:
            self.start_clearance(t, target)

    def start_clearance(self, t, target):
        old = self.state
        self.clr = {"old": old, "target": target, "t0": t, "stage": "warn", "ts": t}
        self.initiated.append(t)
        for d in "AB":
            self._set(d, False)
        self.state = "clearing"
        self.log(t, "clearance start", old=old, target=target)

    def step(self, t):
        c = self.clr
        if c is None:
            return
        if c["stage"] == "warn":
            if t - c["ts"] >= 20:
                c["stage"], c["ts"] = "wait", t
        elif c["stage"] == "wait":
            old = c["old"]
            empty = True if old not in ("A", "B") else traci.lane.getLastStepVehicleNumber(LANES[old]) == 0
            if t - c["t0"] >= self.abort_s and not empty:
                if old in ("A", "B"):
                    self._set(old, True)
                self.state = old
                self.initiated.pop()   # cancelled switch does not count
                self.hold_until = t + self.hold_s
                self.log(t, "ABORT lane not empty", old=old, target=c["target"])
                self.clr = None
                self.cnt = {"A": 0, "B": 0, "R": 0}
                return
            if empty and t - c["ts"] >= FF_TRAVERSE:
                c["stage"], c["ts"] = "buffer", t
        elif c["stage"] == "buffer":
            if t - c["ts"] >= 5:
                tgt = c["target"]
                if tgt in ("A", "B"):
                    self._set(tgt, True)
                self.state = tgt
                self.hold_until = t + self.hold_s
                self.completed.append((t, c["old"], tgt))
                self.log(t, "switch complete", old=c["old"], target=tgt, clearing_s=t - c["t0"])
                self.clr = None
                self.cnt = {"A": 0, "B": 0, "R": 0}

    def unnecessary(self):
        """Switch reversed within 20 min of completion (returns to previous state or flips direction)."""
        n = 0
        for i in range(len(self.completed) - 1):
            t1, s0, s1 = self.completed[i]
            t2, _, s2 = self.completed[i + 1]
            init2 = self.initiated[i + 1] if i + 1 < len(self.initiated) else t2
            if init2 - t1 <= 1200 and (s2 == s0 or {s1, s2} == {"A", "B"}):
                n += 1
        return n


class SwingLaneMonitor:
    """Counts vehicles that are on a swing lane while that lane is closed to entry.

    A vehicle already on the lane at the moment of closure is draining legally, so it is
    grandfathered. Any vehicle id seen on a closed lane that was not present at closure is a
    violation, counted once. For B1 and B2 both copies stay closed for the whole run.
    """

    def __init__(self):
        self.closed_since = {"A": None, "B": None}   # set of grandfathered ids, or None if open
        self.grandfathered = {"A": set(), "B": set()}
        self.counted = {"A": set(), "B": set()}
        self.violations = []        # (t, direction, vehicle id)

    def step(self, t, open_dir):
        for d in ("A", "B"):
            ids = set(traci.lane.getLastStepVehicleIDs(LANES[d]))
            for v in LaneController.via_lanes(LANES[d]):
                ids |= set(traci.lane.getLastStepVehicleIDs(v))
            if d == open_dir:
                self.closed_since[d] = None
                self.grandfathered[d] = set()
                self.counted[d] = set()
                continue
            if self.closed_since[d] is None:        # just closed: grandfather whoever is on it
                self.closed_since[d] = t
                self.grandfathered[d] = set(ids)
            bad = ids - self.grandfathered[d] - self.counted[d]
            for v in bad:
                self.counted[d].add(v)
                self.violations.append({"t": t, "dir": d, "veh": v})


def queue_len(lanes):
    """Queue at the downstream stop line: contiguous vehicles slower than 5 km/h starting within 20 m of it."""
    best = 0.0
    for ln in lanes:
        L = traci.lane.getLength(ln)
        vs = []
        for v in traci.lane.getLastStepVehicleIDs(ln):
            vs.append((traci.vehicle.getLanePosition(v), traci.vehicle.getLength(v), traci.vehicle.getSpeed(v)))
        vs.sort(reverse=True)
        end = None
        prev_back = L
        for pos, ln_v, spd in vs:
            if spd >= 1.39:
                if end is None:
                    continue
                break
            if end is None:
                if L - pos > 20:
                    continue
                end = pos - ln_v
                prev_back = end
            else:
                if prev_back - pos > 6.0:
                    break
                end = pos - ln_v
                prev_back = end
        if end is not None:
            best = max(best, L - end)
    return best


def parse_tripinfo(path):
    rows = {"A": [], "B": [], "S": []}
    for _, el in ET.iterparse(path, events=("end",)):
        if el.tag != "tripinfo":
            continue
        vid = el.get("id")
        dep, dd = float(el.get("depart")), float(el.get("departDelay"))
        if dep - dd < WARMUP_S:
            el.clear()
            continue
        arr = float(el.get("arrival"))
        rows[vid[0]].append((float(el.get("timeLoss")) + dd, float(el.get("duration")) + dd, arr))
        el.clear()
    return rows


def summarise(rows, qa, qb, ctrl, n_unfinished, runtime, mon=None):
    def mean(x):
        return float(np.mean(x)) if len(x) else None
    allr = rows["A"] + rows["B"] + rows["S"]
    qa_a, qb_a = np.array(qa), np.array(qb)
    thr = sum(1 for r in allr if WARMUP_S <= r[2] <= RUN_S)
    out = {
        "n_vehicles": len(allr), "n_unfinished": n_unfinished,
        "delay_all": mean([r[0] for r in allr]), "delay_A": mean([r[0] for r in rows["A"]]),
        "delay_B": mean([r[0] for r in rows["B"]]), "delay_side": mean([r[0] for r in rows["S"]]),
        "delay_corridor": mean([r[0] for r in rows["A"] + rows["B"]]),
        "travel_time_all": mean([r[1] for r in allr]), "travel_time_corridor": mean([r[1] for r in rows["A"] + rows["B"]]),
        "throughput": thr,
        "queue_mean_A": float(qa_a.mean()), "queue_mean_B": float(qb_a.mean()),
        "queue_max_A": float(qa_a.max()), "queue_max_B": float(qb_a.max()),
        "queue_mean_heavy": float(max(qa_a.mean(), qb_a.mean())),
        "congestion_s_A": float((qa_a > 150).sum() * 10), "congestion_s_B": float((qb_a > 150).sum() * 10),
        "congestion_s_any": float(((qa_a > 150) | (qb_a > 150)).sum() * 10),
        "runtime_s": runtime,
    }
    if mon is not None:
        out["swing_lane_violations"] = len(mon.violations)
    if ctrl is not None:
        n = len(ctrl.completed)
        out.update({"switches": n, "switches_per_hour": n / (MEASURE_S / 3600.0), "unnecessary_switches": ctrl.unnecessary(),
                    "aborted": sum(1 for e in ctrl.events if e["msg"].startswith("ABORT")),
                    "guard_blocked_decisions": ctrl.blocked_by_guard,
                    "first_switch_time_s": (ctrl.initiated[0] if ctrl.initiated else None)})
    return out



def _sha256(path):
    """Content hash of an input file, recorded in every run so a later batch can tell
    whether a result on disk was produced with the same forecaster and the same network.
    Returns None if the file is absent."""
    import hashlib
    if not path or not os.path.exists(path):
        return None
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run(a):
    t_start = time.time()
    tag = f"{a.scenario}_{a.method}_seed{a.seed}"
    os.makedirs(a.out, exist_ok=True)
    from gen_demand import generate
    route, meta = generate(a.scenario, a.seed, os.path.join(a.out, "demand_cache"))
    trip = os.path.join(a.out, tag + ".tripinfo.xml")
    traci.start([os.path.join(os.path.dirname(os.path.abspath(sys.modules["libsumo"].__file__)), "..", "sumo", "bin", "sumo")
                 if False else "sumo", "-n", NET, "-r", route, "-a", TLS, "--seed", str(a.seed), "--step-length", "1",
                 "--time-to-teleport", "-1", "--no-step-log", "true", "--no-warnings", "true",
                 "--tripinfo-output", trip, "--duration-log.disable", "true"])
    prog = "b1" if a.method == "B1" else "b2"
    for j in ("J1", "J2"):
        traci.trafficlight.setProgram(j, prog)
    ctrl = None
    if a.method == "B4":
        traci.lane.setAllowed(LANES["A"], OPEN)
        for v in LaneController.via_lanes(LANES["A"]):
            traci.lane.setAllowed(v, OPEN)
    if a.method in ("B3", "P"):
        fc = Forecaster("naive" if a.method == "B3" else a.forecaster, a.model_path)
        ctrl = LaneController(fc, vc=a.vc, ratio=a.ratio, persist=a.persist)
    mon = SwingLaneMonitor()
    lane_occ = {i: 0 for i in range(3)}      # vehicle-seconds on each AB lane
    lane_disch = {i: 0 for i in range(3)}    # vehicles discharged from each AB lane
    lane_prev = {}
    lane_n = 0
    cA, cB = [0] * 31, [0] * 31   # per-minute entry counts; index = minute
    qa, qb, qts = [], [], []
    series = {"cA": [], "cB": []}
    t = 0
    while True:
        traci.simulationStep()
        t = int(traci.simulation.getTime())
        for v in traci.simulation.getDepartedIDList():
            m = t // 60
            while len(cA) <= m + 30:
                cA.append(0); cB.append(0)
            if v[0] == "A":
                cA[m + 30 if False else m] += 1
            elif v[0] == "B":
                cB[m] += 1
        mon.step(t, ctrl.state if ctrl is not None and ctrl.state in ("A", "B") else None)
        if WARMUP_S <= t <= RUN_S:
            cur_l = {}
            for i in range(3):
                vids = traci.lane.getLastStepVehicleIDs(f"AB_{i}")
                for v in vids:
                    cur_l[v] = i
                lane_occ[i] += len(vids)
            for v in set(lane_prev) - set(cur_l):
                lane_disch[lane_prev[v]] += 1
            lane_prev = cur_l
            lane_n += 1
        if t % 10 == 0 and WARMUP_S <= t <= RUN_S:
            qa.append(queue_len(["AB_0", "AB_1", "AB_2"]))
            qb.append(queue_len(["BA_0", "BA_1", "BA_2"]))
        if ctrl is not None:
            ctrl.step(t)
            if t % 60 == 0 and t >= 60:
                m = t // 60
                histA = cA[max(0, m - 30):m]
                histB = cB[max(0, m - 30):m]
                histA = [0] * (30 - len(histA)) + histA
                histB = [0] * (30 - len(histB)) + histB
                ctrl.decide(t, histA, histB)
        if t >= RUN_S and traci.simulation.getMinExpectedNumber() == 0:
            break
        if t >= HARD_STOP_S:
            break
    unfinished = traci.simulation.getMinExpectedNumber()
    traci.close()
    rows = parse_tripinfo(trip)
    res = summarise(rows, qa, qb, ctrl, unfinished, time.time() - t_start, mon)
    res.update({"tag": tag, "scenario": a.scenario, "method": a.method, "seed": a.seed, "demand": meta,
                "params": {"vc": a.vc, "ratio": a.ratio, "persist": a.persist, "forecaster": a.forecaster
                           if a.method == "P" else ("measured15" if a.method == "B3" else None),
                           "model_sha256": _sha256(getattr(a, "model_path", None))
                           if (a.method == "P" and a.forecaster == "model") else None,
                           "network_sha256": _sha256(os.path.join(HERE, "network", "corridor.net.xml"))}})
    to = sum(lane_occ.values()); td = sum(lane_disch.values())
    res["lane_utilisation_AB"] = {
        "occupancy_mean_veh": {i: (lane_occ[i] / lane_n if lane_n else 0) for i in range(3)},
        "occupancy_share_pct_swing": (lane_occ[2] / to * 100 if to else 0),
        "discharged_veh": dict(lane_disch),
        "flow_share_pct_swing": (lane_disch[2] / td * 100 if td else 0)}
    res["swing_lane_violation_log"] = mon.violations
    if ctrl is not None:
        res["events"] = ctrl.events
        res["decisions"] = ctrl.decisions
    res["entry_counts_per_min"] = {"A": cA[:131], "B": cB[:131]}
    # Atomic write: a run killed mid-write must not leave a truncated JSON that a later
    # batch would mistake for a completed result. Write to a temp file in the same
    # directory, flush to disk, then rename -- rename is atomic within a filesystem.
    final = os.path.join(a.out, tag + ".json")
    tmp = final + ".partial"
    with open(tmp, "w") as f:
        json.dump(res, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, final)
    with open(trip, "rb") as fi, gzip.open(trip + ".gz", "wb") as fo:
        shutil.copyfileobj(fi, fo)
    os.remove(trip)
    return res


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--scenario", required=True)
    p.add_argument("--method", required=True, choices=["B1", "B2", "B3", "P", "B4"])
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--out", default=os.path.join(HERE, "results", "eval"))
    p.add_argument("--vc", type=float, default=0.90)
    p.add_argument("--ratio", type=float, default=1.5)
    p.add_argument("--persist", type=int, default=3)
    p.add_argument("--forecaster", default="model", choices=["naive", "model"])
    p.add_argument("--model_path", default=os.path.join(HERE, "models", "forecaster.pt"))
    a = p.parse_args()
    r = run(a)
    keep = {k: v for k, v in r.items() if k not in ("events", "decisions", "entry_counts_per_min", "demand")}
    print(json.dumps(keep, indent=1))
