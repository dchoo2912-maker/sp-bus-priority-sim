"""The median busway blocks crossing and left turns at junctions without signals.
At every unsignalled junction on the corridor, keep only: Rebouças straight on, right turns off Rebouças,
and right turns onto Rebouças. Delete crossings of the avenue and left turns there."""
import os, json, subprocess, sumolib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
net = sumolib.net.readNet(os.path.join(ROOT, "corridor.net.xml"))
cor = json.load(open(os.path.join(ROOT, "corridor_full.json")))
cedges = {e for d in cor for e in cor[d]["edges"] if net.hasEdge(e)}
nodes = {net.getEdge(e).getToNode() for e in cedges} | {net.getEdge(e).getFromNode() for e in cedges}
dele = []
for n in nodes:
    if n.getType().startswith("traffic_light"):
        continue
    for inc in n.getIncoming():
        for out, cons in inc.getOutgoing().items():
            a, b = inc.getID() in cedges, out.getID() in cedges
            for c in cons:
                if not (c.getFromLane().allows("passenger") or c.getFromLane().allows("bus")): continue
                dirn = c.getDirection().lower()
                keep = (a and b and dirn == "s") or (a and not b and dirn == "r") or (not a and b and dirn == "r") or (a and b and dirn in "rl" and False)
                if (a and b and dirn != "s") or (not a and not b and n in nodes):
                    # avenue-to-avenue U-turns / side-to-side crossings of the avenue
                    keep = keep or (not a and not b and not any(x.getID() in cedges for x in n.getIncoming() if x != inc) )
                if not keep:
                    dele.append(f'  <delete from="{inc.getID()}" to="{out.getID()}" fromLane="{c.getFromLane().getIndex()}" toLane="{c.getToLane().getIndex()}"/>')
open(os.path.join(ROOT, "median.con.xml"), "w").write("<connections>\n" + "\n".join(dele) + "\n</connections>\n")
subprocess.run(["netconvert", "-s", os.path.join(ROOT, "corridor.net.xml"), "-x", os.path.join(ROOT, "median.con.xml"),
                "--no-warnings", "-o", os.path.join(ROOT, "corridor_median.net.xml")], check=True)
print("removed", len(dele), "movements at", sum(1 for n in nodes if not n.getType().startswith("traffic_light")), "unsignalled junctions")
