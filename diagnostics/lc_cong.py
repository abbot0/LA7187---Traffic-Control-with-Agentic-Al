import sys, os, statistics as st
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import libsumo as traci, sumo
import xml.etree.ElementTree as ET
from gen_demand import generate
HERE=os.path.dirname(os.path.abspath(__file__))

CFG=[("default (study)",'<vType id="car" vClass="passenger"/>',"best"),
     ("keepRight=0 free",'<vType id="car" vClass="passenger" lcKeepRight="0"/>',"free"),
     ("keepRight=0 coop=0 gain=20",'<vType id="car" vClass="passenger" lcKeepRight="0" lcCooperative="0" lcSpeedGain="20"/>',"free")]

def trial(scen, vtype, dl, nlanes, seed):
    route,_=generate(scen,seed,"/tmp/lc")
    txt=open(route).read().replace('<vType id="car" vClass="passenger"/>',vtype).replace('departLane="best"',f'departLane="{dl}"')
    p=f"/tmp/lc/c{abs(hash(vtype+dl))}_{seed}.rou.xml"; open(p,"w").write(txt)
    traci.start([os.path.join(sumo.SUMO_HOME,"bin","sumo"),"-n",f"{HERE}/network/corridor.net.xml","-r",p,
      "-a",f"{HERE}/network/tls.add.xml","--seed",str(seed),"--step-length","1","--time-to-teleport","-1",
      "--no-step-log","true","--no-warnings","true","--duration-log.disable","true","--tripinfo-output","/tmp/lc/t.xml"])
    for j in ("J1","J2"): traci.trafficlight.setProgram(j,"b2")
    if nlanes==3: traci.lane.setAllowed("AB_2",["passenger"])
    o={i:[] for i in range(3)}
    while traci.simulation.getTime()<7800:
        traci.simulationStep()
        if 3000<=traci.simulation.getTime()<=6000:
            for i in range(3): o[i].append(traci.lane.getLastStepVehicleNumber(f"AB_{i}"))
    traci.close()
    d=[float(e.get("timeLoss"))+float(e.get("departDelay")) for _,e in ET.iterparse("/tmp/lc/t.xml",events=("end",))
       if e.tag=="tripinfo" and e.get("id","x")[0]=="A" and float(e.get("depart"))-float(e.get("departDelay"))>=600]
    m=[st.mean(o[i]) for i in range(3)]
    return (m[2]/sum(m)*100 if nlanes==3 else 0.0), st.mean(d)

print("S2 peak raised to 3,000 veh/h on A  (seeds 1-3, mean delay on direction A)")
print(f"{'lane-change config':30}{'2 lanes':>10}{'3 lanes':>10}{'change':>9}{'swing share':>13}")
for name,vt,dl in CFG:
    d2=[];d3=[];sh=[]
    for s in (1,2,3):
        _,a=trial("S2x3000",vt,dl,2,s); d2.append(a)
        q,b=trial("S2x3000",vt,dl,3,s); d3.append(b); sh.append(q)
    a,b=st.mean(d2),st.mean(d3)
    print(f"{name:30}{a:>10.0f}{b:>10.0f}{(b-a)/a*100:>+8.0f}%{st.mean(sh):>12.0f}%")
