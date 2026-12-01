"""Lane utilisation measured two ways, because they are not the same thing.

OCCUPANCY share = mean vehicles present on the lane / total present on the edge.
FLOW share      = vehicles discharged from the lane / total discharged from the edge.

A fast-moving lane holds few vehicles but can still carry a lot of flow, so an occupancy
share must not be reported as a share of traffic. This script reports both.
"""
import sys, os, statistics as st
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import libsumo as traci, sumo
from gen_demand import generate
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def run(scen, seed, open_swing, t0=3000, t1=6000):
    route, _ = generate(scen, seed, "/tmp/lf")
    traci.start([os.path.join(sumo.SUMO_HOME, "bin", "sumo"), "-n", f"{HERE}/network/corridor.net.xml",
                 "-r", route, "-a", f"{HERE}/network/tls.add.xml", "--seed", str(seed),
                 "--step-length", "1", "--time-to-teleport", "-1", "--no-step-log", "true",
                 "--no-warnings", "true", "--duration-log.disable", "true"])
    for j in ("J1", "J2"): traci.trafficlight.setProgram(j, "b2")
    if open_swing: traci.lane.setAllowed("AB_2", ["passenger"])
    occ = {i: [] for i in range(3)}
    last = {}                      # vehicle -> last lane index seen on AB
    disch = {i: 0 for i in range(3)}
    while traci.simulation.getTime() < 7800:
        traci.simulationStep(); t = traci.simulation.getTime()
        cur = {}
        for i in range(3):
            ids = traci.lane.getLastStepVehicleIDs(f"AB_{i}")
            for v in ids: cur[v] = i
            if t0 <= t <= t1: occ[i].append(len(ids))
        gone = set(last) - set(cur)
        for v in gone:
            if t0 <= t <= t1: disch[last[v]] += 1      # left AB -> discharged from its last lane
        last = cur
    traci.close()
    o = [st.mean(occ[i]) for i in range(3)]
    tot_o, tot_d = sum(o), sum(disch.values())
    return {"occupancy": [round(x, 1) for x in o],
            "occupancy_share_pct": round(o[2] / tot_o * 100, 1) if tot_o else 0,
            "discharged": dict(disch), "total_discharged": tot_d,
            "flow_share_pct": round(disch[2] / tot_d * 100, 1) if tot_d else 0}

if __name__ == "__main__":
    for scen, seed in [("S2", 1), ("S2", 2), ("S2", 3)]:
        r = run(scen, seed, True)
        print(f"{scen} seed {seed} lane open:  occupancy {r['occupancy']} -> {r['occupancy_share_pct']}% "
              f"| discharged {r['discharged']} -> FLOW SHARE {r['flow_share_pct']}%")
