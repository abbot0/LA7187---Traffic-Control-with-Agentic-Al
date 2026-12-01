"""Build the SUMO corridor network and signal programs (B1 fixed-time, B2 actuated).

Geometry (metres): J1 at (0,0), J2 at (1000,0).
  AB   J1 -> J2  3 lanes (lane 2 = swing lane copy for direction A), 1000 m
  BA   J2 -> J1  3 lanes (lane 2 = swing lane copy for direction B), 1000 m
  outA J2 -> E   3 lanes, 500 m      outB J1 -> W   3 lanes, 500 m
  side streets cross at J1 and J2: one lane per approach, through traffic only.
Direction A vehicles are inserted at the start of AB and stop at J2's stop line;
direction B vehicles are inserted at the start of BA and stop at J1's stop line.
Swing lane copies start closed (allow=authority only).
"""
import os, subprocess, sys
import sumo
import sumolib

HERE = os.path.dirname(os.path.abspath(__file__))
NET_DIR = os.path.join(HERE, "network")
BIN = os.path.join(sumo.SUMO_HOME, "bin")
V = 13.89  # 50 km/h


def write(name, text):
    with open(os.path.join(NET_DIR, name), "w") as f:
        f.write(text)


def main():
    os.makedirs(NET_DIR, exist_ok=True)
    write("nodes.nod.xml", """<nodes>
 <node id="J1" x="0" y="0" type="traffic_light"/>
 <node id="J2" x="1000" y="0" type="traffic_light"/>
 <node id="W" x="-500" y="0" type="priority"/>
 <node id="E" x="1500" y="0" type="priority"/>
 <node id="N1" x="0" y="300" type="priority"/>
 <node id="S1" x="0" y="-300" type="priority"/>
 <node id="N2" x="1000" y="300" type="priority"/>
 <node id="S2" x="1000" y="-300" type="priority"/>
</nodes>
""")
    edges = f"""<edges>
 <edge id="AB" from="J1" to="J2" numLanes="3" speed="{V}"><lane index="2" allow="authority"/></edge>
 <edge id="BA" from="J2" to="J1" numLanes="3" speed="{V}"><lane index="2" allow="authority"/></edge>
 <edge id="outA" from="J2" to="E" numLanes="3" speed="{V}"/>
 <edge id="outB" from="J1" to="W" numLanes="3" speed="{V}"/>
 <edge id="sN1in" from="N1" to="J1" numLanes="1" speed="{V}"/>
 <edge id="sN1out" from="J1" to="N1" numLanes="1" speed="{V}"/>
 <edge id="sS1in" from="S1" to="J1" numLanes="1" speed="{V}"/>
 <edge id="sS1out" from="J1" to="S1" numLanes="1" speed="{V}"/>
 <edge id="sN2in" from="N2" to="J2" numLanes="1" speed="{V}"/>
 <edge id="sN2out" from="J2" to="N2" numLanes="1" speed="{V}"/>
 <edge id="sS2in" from="S2" to="J2" numLanes="1" speed="{V}"/>
 <edge id="sS2out" from="J2" to="S2" numLanes="1" speed="{V}"/>
</edges>
"""
    write("edges.edg.xml", edges)
    cmd = [os.path.join(BIN, "netconvert"), "-n", "nodes.nod.xml", "-e", "edges.edg.xml",
           "-o", "corridor.net.xml", "--no-turnarounds", "true", "--no-left-connections", "true",
           "--tls.default-type", "static"]
    subprocess.run(cmd, cwd=NET_DIR, check=True, capture_output=True)

    net = sumolib.net.readNet(os.path.join(NET_DIR, "corridor.net.xml"), withPrograms=True)
    main_edges = {"J1": {"BA"}, "J2": {"AB"}}
    progs = []
    for jid in ("J1", "J2"):
        tls = net.getTLS(jid)
        conns = tls.getConnections()  # (inLane, outLane, linkIndex)
        n = len(conns)
        is_main = [False] * n
        for inl, outl, idx in conns:
            is_main[idx] = inl.getEdge().getID() in main_edges[jid]

        def st(main_c, side_c):
            return "".join(main_c if is_main[i] else side_c for i in range(n))
        S_MAIN, S_MAIN_Y = st("G", "r"), st("y", "r")
        S_SIDE, S_SIDE_Y = st("r", "G"), st("r", "y")
        S_RED = "r" * n
        # B1: fixed time, cycle 90 s: main 50 + 3 + 2, side 30 + 3 + 2, offset 0
        progs.append(f"""  <tlLogic id="{jid}" type="static" programID="b1" offset="0">
    <phase duration="50" state="{S_MAIN}"/>
    <phase duration="3" state="{S_MAIN_Y}"/>
    <phase duration="2" state="{S_RED}"/>
    <phase duration="30" state="{S_SIDE}"/>
    <phase duration="3" state="{S_SIDE_Y}"/>
    <phase duration="2" state="{S_RED}"/>
  </tlLogic>""")
        # B2: SUMO actuated, main min 15 / max 60, side min 8 / max 30, yellow 3, all-red 2
        progs.append(f"""  <tlLogic id="{jid}" type="actuated" programID="b2" offset="0">
    <param key="max-gap" value="3.0"/>
    <param key="detector-gap" value="3.0"/>
    <param key="show-detectors" value="false"/>
    <phase duration="30" minDur="15" maxDur="60" state="{S_MAIN}"/>
    <phase duration="3" minDur="3" maxDur="3" state="{S_MAIN_Y}"/>
    <phase duration="2" minDur="2" maxDur="2" state="{S_RED}"/>
    <phase duration="15" minDur="8" maxDur="30" state="{S_SIDE}"/>
    <phase duration="3" minDur="3" maxDur="3" state="{S_SIDE_Y}"/>
    <phase duration="2" minDur="2" maxDur="2" state="{S_RED}"/>
  </tlLogic>""")
        print(jid, "links:", n, "main links:", sum(is_main))
    write("tls.add.xml", "<additional>\n" + "\n".join(progs) + "\n</additional>\n")
    print("network built:", os.path.join(NET_DIR, "corridor.net.xml"))


if __name__ == "__main__":
    main()
