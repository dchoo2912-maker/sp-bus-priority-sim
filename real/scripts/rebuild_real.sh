#!/bin/bash
# Full pipeline for the real corridor: network, bus lanes, corridor, lane repairs.
set -e
cd "$(dirname "$0")/.."
python3 scripts/prepare_real.py
cp corridor.json corridor_full.json
python3 - <<'PY'
import json
c = json.load(open("corridor_full.json")); s = json.load(open("stops_by_dir.json"))
import xml.etree.ElementTree as ET
E1, E2 = c["1"]["edges"], c["-1"]["edges"]
# keep the main avenue between the Pedroso de Morais / Eusebio Matoso junction and the north-east end
c["1"]["edges"] = E1[E1.index("255792503#0") + 1:] if "255792503#0" in E1 else E1
cut = next((e for e in ("934094199#1", "934094199#0", "329094181#1") if e in E2), None)
if cut: c["-1"]["edges"] = E2[:E2.index(cut) + (1 if cut == "329094181#1" else 0)]
json.dump(c, open("corridor.json", "w"))
lane = {b.get("id"): b.get("lane").rsplit("_", 1)[0] for b in ET.parse("corridor_stops.add.xml").getroot().iter("busStop")}
json.dump({d: [x for x in s[d] if lane[x] in c[d]["edges"]] for d in s}, open("stops_by_dir.json", "w"))
PY
python3 scripts/fix_lanes.py
mv corridor_lanes.net.xml corridor.net.xml
python3 - <<'PY'
import json, sumolib
net = sumolib.net.readNet("corridor.net.xml"); c = json.load(open("corridor.json")); tls = []
for d in c:
    E = c[d]["edges"]
    for a, b in zip(E, E[1:]):
        for x in net.getEdge(a).getOutgoing().get(net.getEdge(b), []):
            if x.getTLSID() and x.getTLSID() not in tls: tls.append(x.getTLSID())
json.dump(tls, open("corridor_tls.json", "w")); print("corridor signals:", len(tls))
PY
