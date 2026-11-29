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
    prev={}; cross={0:0,1:0,2:0}; pos2=[]; spd={0:[],1:[],2:[]}
    while traci.simulation.getTime()<7800:
        traci.simulationStep(); t=traci.simulation.getTime()
        if 3000<=t<=6000:
            cur={}
            for i in range(3):
                for v in traci.lane.getLastStepVehicleIDs(f"AB_{i}"): cur[v]=i
                s=traci.lane.getLastStepMeanSpeed(f"AB_{i}")
                if traci.lane.getLastStepVehicleNumber(f"AB_{i}")>0: spd[i].append(s)
            # count vehicles that left AB_i into outA this step
            for v,i in prev.items():
                if v not in cur:
                    try:
                        if traci.vehicle.getRoadID(v).startswith("outA") or traci.vehicle.getLaneID(v).startswith("outA"): cross[i]+=1
                    except Exception: pass
            prev=cur
            if t%60==0:
                ps=[traci.vehicle.getLanePosition(v) for v in traci.lane.getLastStepVehicleIDs("AB_2")]
                if ps: pos2.append(sum(ps)/len(ps))
    traci.close()
    import statistics as st
    return {"crossed_per_lane":cross,"total_crossed":sum(cross.values()),
            "mean_speed_per_lane":{i:round(st.mean(v),2) if v else None for i,v in spd.items()},
            "mean_pos_on_AB2_m":round(st.mean(pos2),1) if pos2 else None}
for sw in (False,True):
    print("swing_open " if sw else "swing_closed", json.dumps(run(301,sw)))
