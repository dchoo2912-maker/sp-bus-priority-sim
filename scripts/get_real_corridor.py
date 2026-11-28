"""Download the real Av. Rebouças corridor from OpenStreetMap and build a SUMO network.

Run this on YOUR computer (it needs internet access to OpenStreetMap):
    python scripts/get_real_corridor.py
Output goes to real_net/. Check the result with:  sumo-gui -n real_net/reboucas.net.xml

The box below covers Av. Rebouças from Largo da Batata (Pinheiros) to Av. Dr. Arnaldo.
Open real_net/reboucas.net.xml in sumo-gui and adjust BBOX if the corridor is cut off.
"""
import os, subprocess, sys
import sumo
SUMO_HOME = sumo.SUMO_HOME
TOOLS = os.path.join(SUMO_HOME, "tools")
BBOX = "-46.695,-23.572,-46.665,-23.552"   # west,south,east,north (lon/lat) -- verify on a map
OUT = "real_net"
os.makedirs(OUT, exist_ok=True)

# 1. download OpenStreetMap data for the box
subprocess.run([sys.executable, os.path.join(TOOLS, "osmGet.py"), "--bbox=" + BBOX,
                "--prefix", "reboucas", "--output-dir", OUT], check=True)
osm = os.path.join(OUT, "reboucas_bbox.osm.xml")
if not os.path.exists(osm):
    osm = os.path.join(OUT, "reboucas_bbox.osm.xml.gz")

# 2. build the network: keep real signals, bus lanes, stops, sidewalks and crossings
subprocess.run(["netconvert", "--osm-files", osm,
                "--type-files", os.path.join(SUMO_HOME, "data", "typemap", "osmNetconvert.typ.xml"),
                "--geometry.remove", "--ramps.guess", "--junctions.join", "--tls.guess-signals", "--tls.discard-simple",
                "--tls.join", "--tls.default-type", "static",
                "--sidewalks.guess", "--crossings.guess",
                "--ptstop-output", os.path.join(OUT, "reboucas_stops.add.xml"),
                "--ptline-output", os.path.join(OUT, "reboucas_ptlines.xml"),
                "--output-file", os.path.join(OUT, "reboucas.net.xml")], check=True)
print("Done. Network:", os.path.join(OUT, "reboucas.net.xml"))
print("Next: attach the real_net folder in a Claude chat so the controllers and demand can be adapted to it.")
