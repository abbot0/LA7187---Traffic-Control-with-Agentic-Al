import sys,os,json
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import libsumo as traci, sumo
from gen_demand import generate
HERE=os.path.dirname(os.path.abspath(__file__))
def run(seed,open_swing):
    route,_=generate("S2x3000",seed,f"{HERE}/results/sweep/demand_cache")
    traci.start([os.path.join(sumo.SUMO_HOME,"bin","sumo"),"-n",f"{HERE}/network/corridor.net.xml","-r",route,
      "-a",f"{HERE}/network/tls.add.xml","--seed",str(seed),"--step-length","1","--time-to-teleport","-1",
      "--no-step-log","true","--no-warnings","true","--duration-log.disable","true"])
    for j in ("J1","J2"): traci.trafficlight.setProgram(j,"b2")
    if open_swing: traci.lane.setAllowed("AB_2",["passenger"])
    occ={f"AB_{i}":0 for i in range(3)}; seen=set(); inserted=0; waiting=0; n=0
    state_main=None
    while traci.simulation.getTime()<7800:
        traci.simulationStep(); t=traci.simulation.getTime()
        if 3000<=t<=6000:
            for i in range(3): occ[f"AB_{i}"]+=traci.lane.getLastStepVehicleNumber(f"AB_{i}")
            for v in traci.simulation.getDepartedIDList():
                if v[0]=="A": inserted+=1
            for vid in traci.edge.getLastStepVehicleIDs("outA"): seen.add(vid)
            waiting+=traci.simulation.getPendingVehicleCount() if hasattr(traci.simulation,'getPendingVehicleCount') else 0
            n+=1
    traci.close()
    return {"mean_veh_AB0":occ["AB_0"]/n,"mean_veh_AB1":occ["AB_1"]/n,"mean_veh_AB2":occ["AB_2"]/n,
            "A_inserted_in_peak":inserted,"distinct_on_outA":len(seen)}
for sw in (False,True):
    print("swing_open" if sw else "swing_closed", json.dumps(run(301,sw)))
