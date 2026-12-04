import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import libsumo as traci, sumo
from gen_demand import generate
HERE=os.path.dirname(os.path.abspath(__file__))
def run(scen, seed, open_swing):
    route,_=generate(scen,seed,f"{HERE}/results/sweep/demand_cache")
    traci.start([os.path.join(sumo.SUMO_HOME,"bin","sumo"),"-n",f"{HERE}/network/corridor.net.xml","-r",route,
                 "-a",f"{HERE}/network/tls.add.xml","--seed",str(seed),"--step-length","1","--time-to-teleport","-1",
                 "--no-step-log","true","--no-warnings","true","--duration-log.disable","true"])
    for j in ("J1","J2"): traci.trafficlight.setProgram(j,"b2")
    if open_swing: traci.lane.setAllowed("AB_2",["passenger"])
    green=0; tot=0; cyc=0; prev=None; disch=0
    while traci.simulation.getTime()<7800:
        traci.simulationStep(); t=traci.simulation.getTime()
        if 3000<=t<=6000:          # inside the peak
            st=traci.trafficlight.getRedYellowGreenState("J2")
            # main links at J2 are the AB approach; count a step as main-green if any main link is G
            idx=[i for i,c in enumerate(st)]
            mg = any(st[i] in 'Gg' for i in (6,7,8,9))
            green+= 1 if mg else 0; tot+=1
            if prev is not None and mg and not prev: cyc+=1
            prev=mg
            pass
    traci.close()
    return {"green_share":green/tot,"main_greens":cyc,"avg_cycle_s":3000/max(cyc,1)}
for scen in ["S2x3000"]:
    for sw in (False,True):
        r=run(scen,301,sw); print(scen,"swing_open" if sw else "swing_closed",json.dumps(r))

