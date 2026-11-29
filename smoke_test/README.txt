Swing-lane smoke test (SUMO 1.28.0 via pip eclipse-sumo, Python TraCI)
Run: netconvert -n nod.xml -e edg.xml -o net.net.xml --no-turnarounds true ; python3 smoke.py
Design: two directional edges AB and BA, 3 lanes each. Lane index 2 of each edge is a copy of the swing lane.
Closed = allowed vehicle class "authority" only (no passenger). Open = "passenger". Only one copy is open at a time.
Direction is not reversed by TraCI: each copy keeps its own edge, so vehicles enter each copy only through its own edge and routes.
Output of the last run: close at t=100, empty at 192, open to B at 197; close at t=400, empty at 492, open to A at 497.
Vehicle-seconds on AB_2: 1811, on BA_2: 820. Distinct vehicles on AB_2: 51, BA_2: 26. Vehicles entering a closed swing lane: 0.
