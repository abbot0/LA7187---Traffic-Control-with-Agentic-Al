import sys,os,json
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import libsumo as traci, sumo
from gen_demand import generate
HERE=os.path.dirname(os.path.abspath(__file__))
def run(nlanes, departlane, departspeed):
    """Saturation test: main phase held green the whole run, very high demand on A.
    Measures how many A vehicles the corridor can actually discharge."""
    route,_=generate("S2x5000",401,f"{HERE}/results/sweep/demand_cache")
    # rewrite departLane/departSpeed for the test
    txt=open(route).read().replace('departLane="best"',f'departLane="{departlane}"').replace('departSpeed="max"',f'departSpeed="{departspeed}"')
    p2=route.replace(".rou.xml",f"_{departlane}_{departspeed}.rou.xml"); open(p2,"w").write(txt)
    traci.start([os.path.join(sumo.SUMO_HOME,"bin","sumo"),"-n",f"{HERE}/network/corridor.net.xml","-r",p2,
      "-a",f"{HERE}/network/tls.add.xml","--seed","401","--step-length","1","--time-to-teleport","-1",
      "--no-step-log","true","--no-warnings","true","--duration-log.disable","true"])
    if nlanes==3: traci.lane.setAllowed("AB_2",["passenger"])
    done=0
    while traci.simulation.getTime()<6000:
        for j in ("J1","J2"): traci.trafficlight.setRedYellowGreenState(j,"rrrrrrGGGG" if j=="J2" else "rrrGGGrrrr")
        traci.simulationStep(); t=traci.simulation.getTime()
        if 3000<=t<=6000:
            done+=sum(1 for v in traci.simulation.getArrivedIDList() if v[0]=="A")
    traci.close()
    return round(done/3000*3600)   # veh/h discharged on A
print(f"{'config':>34}{'2 lanes':>9}{'3 lanes':>9}{'gain':>8}")
for dl,ds in [("best","max")]:
    a=run(2,dl,ds); b=run(3,dl,ds)
    print(f"departLane={dl:7} departSpeed={ds:4}{a:>9}{b:>9}{(b-a)/a*100:>+7.0f}%")
