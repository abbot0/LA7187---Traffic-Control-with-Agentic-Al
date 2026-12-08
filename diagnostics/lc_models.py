"""Does the swing lane get used? Sweep lane-change model configurations.
S2 peak (2,400 veh/h on A), actuated signals, swing lane held open to A for the whole run.
An evenly used third lane would carry ~33% of direction A's vehicles."""
import sys, os, statistics as st
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import libsumo as traci, sumo
from gen_demand import generate

HERE = os.path.dirname(os.path.abspath(__file__))
route, _ = generate("S2", 1, "/tmp/lc"); BASE = open(route).read()

CONFIGS = [
 ("1 default (as used in the study)",      '<vType id="car" vClass="passenger"/>', "best"),
 ("2 departLane=free only",                '<vType id="car" vClass="passenger"/>', "free"),
 ("3 keepRight=0",                         '<vType id="car" vClass="passenger" lcKeepRight="0"/>', "free"),
 ("4 keepRight=0 speedGain=5",             '<vType id="car" vClass="passenger" lcKeepRight="0" lcSpeedGain="5"/>', "free"),
 ("5 keepRight=0 speedGain=20 assertive=5",'<vType id="car" vClass="passenger" lcKeepRight="0" lcSpeedGain="20" lcAssertive="5"/>', "free"),
 ("6 keepRight=0 coop=0 speedGain=20",     '<vType id="car" vClass="passenger" lcKeepRight="0" lcCooperative="0" lcSpeedGain="20"/>', "free"),
 ("7 SL2015 keepRight=0",                  '<vType id="car" vClass="passenger" laneChangeModel="SL2015" lcKeepRight="0" lcSpeedGain="5"/>', "free"),
 ("8 forced onto the swing lane (ceiling)",'<vType id="car" vClass="passenger" lcKeepRight="0"/>', "random"),
]

def trial(vtype, dl, seed=1):
    txt = BASE.replace('<vType id="car" vClass="passenger"/>', vtype).replace('departLane="best"', f'departLane="{dl}"')
    p = f"/tmp/lc/r_{abs(hash(vtype+dl))}.rou.xml"; open(p, "w").write(txt)
    traci.start([os.path.join(sumo.SUMO_HOME, "bin", "sumo"), "-n", f"{HERE}/network/corridor.net.xml",
                 "-r", p, "-a", f"{HERE}/network/tls.add.xml", "--seed", str(seed), "--step-length", "1",
                 "--time-to-teleport", "-1", "--no-step-log", "true", "--no-warnings", "true",
                 "--duration-log.disable", "true", "--tripinfo-output", "/tmp/lc/t.xml"])
    for j in ("J1", "J2"): traci.trafficlight.setProgram(j, "b2")
    traci.lane.setAllowed("AB_2", ["passenger"])
    o = {i: [] for i in range(3)}
    while traci.simulation.getTime() < 7800:
        traci.simulationStep()
        if 3000 <= traci.simulation.getTime() <= 6000:
            for i in range(3): o[i].append(traci.lane.getLastStepVehicleNumber(f"AB_{i}"))
    traci.close()
    import xml.etree.ElementTree as ET
    d = [float(e.get("timeLoss")) + float(e.get("departDelay"))
         for _, e in ET.iterparse("/tmp/lc/t.xml", events=("end",))
         if e.tag == "tripinfo" and e.get("id", "x")[0] == "A"
         and float(e.get("depart")) - float(e.get("departDelay")) >= 600]
    m = [st.mean(o[i]) for i in range(3)]
    return m[2] / sum(m) * 100, st.mean(d)

print(f"{'configuration':44}{'swing share':>13}{'delay A (s)':>13}")
for name, vt, dl in CONFIGS:
    share, dly = trial(vt, dl)
    print(f"{name:44}{share:>12.0f}%{dly:>13.1f}")
