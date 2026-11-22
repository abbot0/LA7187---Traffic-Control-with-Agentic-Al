import os, sys, sumo, traci
SUMO=os.path.join(sumo.SUMO_HOME,"bin","sumo")
traci.start([SUMO,"-c","smoke.sumocfg","--no-warnings","true","--no-step-log","true"])
CLOSED=["authority"]; OPEN=["passenger"]
lanes={"A":"AB_2","B":"BA_2"}
def setlane(d,open_):
    traci.lane.setAllowed(lanes[d], OPEN if open_ else CLOSED)
state="closed"; log=[]; viol=0; onlane={'A':set(),'B':set()}
use={"A":0,"B":0}; seen={"A":set(),"B":set()}
pending=None  # (target, t_empty_since)
FF=1000/13.89
sched={100:"B", 400:"A"}   # decisions: give swing lane to B at t=100, to A at t=400
t=0; warn_end=None; cur=None; stage=None; stage_t=0
while t<900:
    traci.simulationStep(); t=int(traci.simulation.getTime())
    if t in sched and stage is None:
        target=sched[t]; stage="warn"; stage_t=t
        for d in "AB": setlane(d,False)
        onlane={d:set(traci.lane.getLastStepVehicleIDs(l)) for d,l in lanes.items()}       # close both copies (old direction entry closed)
        log.append((t,"close both; warning 20 s; target "+target)); cur=None
    elif stage=="warn" and t-stage_t>=20:
        stage="empty"; stage_t=t
    elif stage=="empty":
        n=sum(traci.lane.getLastStepVehicleNumber(l) for l in lanes.values())
        if n==0 and t-stage_t>=FF: stage="buffer"; stage_t=t; log.append((t,"lanes empty and %.0f s elapsed"%FF))
        elif t-stage_t>180: stage=None; log.append((t,"ABORT >180 s")) 
    elif stage=="buffer" and t-stage_t>=5:
        setlane(target,True); cur=target; stage=None; log.append((t,"open to "+target))
    for d,l in lanes.items():
        for v in traci.lane.getLastStepVehicleIDs(l):
            seen[d].add(v)
            if cur!=d and v not in onlane[d]: viol+=1; log.append((t,"VIOLATION veh %s on %s while open=%s"%(v,l,cur)))
        use[d]+=traci.lane.getLastStepVehicleNumber(l)
traci.close()
for e in log[:40]: print(e)
print("vehicle-seconds on AB_2:",use["A"],"| on BA_2:",use["B"])
print("distinct vehicles on AB_2:",len(seen["A"]),"| on BA_2:",len(seen["B"]))
print("violations (vehicle ENTERING a closed swing lane (vehicles already on it at closure may drain)):",viol)
