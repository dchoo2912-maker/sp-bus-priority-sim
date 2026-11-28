"""Write the SUMO additional (bus stops, signal programs) and demand files for one scenario."""
import os

INNER = ["J0","J1","J2","J3","J4"]
SEQ = ["W"] + INNER + ["E"]
CAR_LEVELS = {"light": (700, 250), "medium": (1000, 350), "heavy": (1300, 450)}  # veh/h: arterial dir, cross approach
BUS_LEVELS = {"low": 60, "high": 120}  # buses/h per direction
PED_CROSS = 300   # ped/h per direction crossing the arterial at each intersection
PED_ALONG = 150   # ped/h per direction walking along the arterial
# SCENARIO=realistic: left turns allowed and a 2-hour peak (demand 70% -> 100% -> 70%)
REALISTIC = os.environ.get("SCENARIO") == "realistic"
SIM_END = 7500 if REALISTIC else 3900    # 300 s warm-up + 2 h or 1 h measured
PROFILE = [(0, 2100, 0.7), (2100, 3900, 1.0), (3900, 5700, 1.0), (5700, 7500, 0.7)] if REALISTIC else [(0, SIM_END, 1.0)]
# signal states for the network with left turns (24 links instead of 18); same six-phase sequence
LEFT_STATES = {"rrrgGGGrrrgGGGGrGr": "rrrrrgGGgGrrrrrgGGgGGrGr", "rrrgGGGrrrgGGGrrrr": "rrrrrgGGgGrrrrrgGGgGrrrr",
               "rrryyyyrrryyyyrrrr": "rrrrryyyyyrrrrryyyyyrrrr", "ggGrrrrggGrrrrrGrG": "ggGggrrrrrggGggrrrrrrGrG",
               "ggGrrrrggGrrrrrrrr": "ggGggrrrrrggGggrrrrrrrrr", "yyyrrrryyyrrrrrrrr": "yyyyyrrrrryyyyyrrrrrrrrr"}

def write_additional(path, wave=None):
    """wave = seconds of offset added per intersection (eastward) for the coordinated fixed program."""
    stops = []
    for a, b in zip(INNER, INNER[1:]):
        for e in (f"{a}_{b}", f"{b}_{a}"):
            stops.append(f'  <busStop id="bs_{e}" lane="{e}_3" startPos="120" endPos="180" friendlyPos="true"/>')
    progs = []
    for j in INNER:
        # Fixed time: 88 s cycle, arterial favoured (typical of SP corridors)
        progs.append(f'''  <tlLogic id="{j}" type="static" programID="fixed" offset="0">
    <phase duration="50" state="rrrgGGGrrrgGGGGrGr"/><phase duration="5" state="rrrgGGGrrrgGGGrrrr"/>
    <phase duration="3" state="rrryyyyrrryyyyrrrr"/><phase duration="22" state="ggGrrrrggGrrrrrGrG"/>
    <phase duration="5" state="ggGrrrrggGrrrrrrrr"/><phase duration="3" state="yyyrrrryyyrrrrrrrr"/>
  </tlLogic>''')
        progs.append(f'''  <tlLogic id="{j}" type="actuated" programID="actuated" offset="0">
    <param key="detector-gap" value="2.0"/><param key="show-detectors" value="false"/>
    <phase duration="30" minDur="10" maxDur="60" state="rrrgGGGrrrgGGGGrGr"/><phase duration="5" state="rrrgGGGrrrgGGGrrrr"/>
    <phase duration="3" state="rrryyyyrrryyyyrrrr"/><phase duration="15" minDur="10" maxDur="40" state="ggGrrrrggGrrrrrGrG"/>
    <phase duration="5" state="ggGrrrrggGrrrrrrrr"/><phase duration="3" state="yyyrrrryyyrrrrrrrr"/>
  </tlLogic>''')
    if wave is not None:
        for i, j in enumerate(INNER):
            progs.append(f'''  <tlLogic id="{j}" type="static" programID="fixed_coord" offset="{(i * wave) % 88}">
    <phase duration="50" state="rrrgGGGrrrgGGGGrGr"/><phase duration="5" state="rrrgGGGrrrgGGGrrrr"/>
    <phase duration="3" state="rrryyyyrrryyyyrrrr"/><phase duration="22" state="ggGrrrrggGrrrrrGrG"/>
    <phase duration="5" state="ggGrrrrggGrrrrrrrr"/><phase duration="3" state="yyyrrrryyyrrrrrrrr"/>
  </tlLogic>''')
    text = "\n".join(stops + progs)
    if REALISTIC:
        for a, b in LEFT_STATES.items(): text = text.replace(f'state="{a}"', f'state="{b}"')
    with open(path, "w") as f:
        f.write("<additional>\n" + text + "\n</additional>\n")

LINE_HEADWAY = 360   # s: each bus line runs every 6 minutes
JITTER = 30          # s: random departure deviation from the timetable

def write_routes(path, car_level, bus_level, seed=1):
    import random
    rng = random.Random(seed)
    art, cross = CAR_LEVELS[car_level]
    bus = BUS_LEVELS[bus_level]
    out = ['<routes>',
           '  <vType id="car" vClass="passenger" length="4.5" maxSpeed="16.7"/>',
           '  <vType id="bus" vClass="bus" length="15" maxSpeed="13.89" guiShape="bus"/>']
    buses = []
    fwd = [f"{a}_{b}" for a, b in zip(SEQ, SEQ[1:])]
    bwd = [f"{b}_{a}" for a, b in reversed(list(zip(SEQ, SEQ[1:])))]
    def carflow(fid, frm, to, rate, extra=""):
        """Poisson car flow, split into the demand-profile blocks (one block unless SCENARIO=realistic)."""
        for b, (t0, t1, m) in enumerate(PROFILE):
            if rate * m > 0:
                out.append(f'  <flow id="{fid}_p{b}" type="car" begin="{t0}" end="{t1}" period="exp({rate * m / 3600:.5f})" '
                           f'from="{frm}" to="{to}" departLane="best"{extra}/>')
    # arterial cars: 85 % through and 15 % right turns spread over the 5 cross streets
    # (realistic scenario: 75 % through, 15 % right, 10 % left)
    thru, right, left = (0.75, 0.03, 0.02) if REALISTIC else (0.85, 0.03, 0.0)
    for name, edges, side, lside in (("eb", fwd, "S", "N"), ("wb", bwd, "N", "S")):
        carflow(f"car_{name}", edges[0], edges[-1], art * thru, ' departSpeed="max"')
        for i in range(5):
            carflow(f"car_{name}_r{i}", edges[0], f"J{i}_{side}{i}", art * right)
            if left: carflow(f"car_{name}_l{i}", edges[0], f"J{i}_{lside}{i}", art * left)
        stops = "".join(f'<stop busStop="bs_{e}" duration="20"/>' for e in edges[1:-1])
        n_lines = round(bus * LINE_HEADWAY / 3600)          # 6 lines (60 buses/h) or 12 lines (120 buses/h)
        for line in range(n_lines):
            offset = rng.uniform(0, LINE_HEADWAY)
            k = 0
            while offset + k * LINE_HEADWAY < SIM_END:
                t = max(0.0, offset + k * LINE_HEADWAY + rng.uniform(-JITTER, JITTER))
                buses.append((t, f'  <vehicle id="bus_{name}_L{line}_{k}" type="bus" route="r_bus_{name}" depart="{t:.1f}" departLane="3">{stops}</vehicle>'))
                k += 1
        out.insert(3, f'  <route id="r_bus_{name}" edges="{" ".join(edges)}"/>')
    # cross-street cars: through only (realistic scenario: 80 % through, 10 % left, 10 % right)
    for i in range(5):
        west, east = f"J{i}_{SEQ[i]}", f"J{i}_{SEQ[i + 2]}"
        for o, d, lft, rgt in (("N", "S", east, west), ("S", "N", west, east)):
            if REALISTIC:
                carflow(f"car_{o}{i}", f"{o}{i}_J{i}", f"J{i}_{d}{i}", cross * 0.8)
                carflow(f"car_{o}{i}_l", f"{o}{i}_J{i}", lft, cross * 0.1)
                carflow(f"car_{o}{i}_r", f"{o}{i}_J{i}", rgt, cross * 0.1)
            else:
                carflow(f"car_{o}{i}", f"{o}{i}_J{i}", f"J{i}_{d}{i}", cross)
    # pedestrians
    for i in range(5):
        for o, d in (("N", "S"), ("S", "N")):
            out.append(f'  <personFlow id="ped_x{o}{i}" begin="0" end="{SIM_END}" period="exp({PED_CROSS/3600:.5f})">'
                       f'<walk from="{o}{i}_J{i}" to="J{i}_{d}{i}"/></personFlow>')
    for i in range(4):
        out.append(f'  <personFlow id="ped_eb{i}" begin="0" end="{SIM_END}" period="exp({PED_ALONG/3600:.5f})">'
                   f'<walk from="{SEQ[i]}_{SEQ[i+1]}" to="{SEQ[i+2]}_{SEQ[i+3]}"/></personFlow>')
        out.append(f'  <personFlow id="ped_wb{i}" begin="0" end="{SIM_END}" period="exp({PED_ALONG/3600:.5f})">'
                   f'<walk from="{SEQ[i+3]}_{SEQ[i+2]}" to="{SEQ[i+1]}_{SEQ[i]}"/></personFlow>')
    out.extend(v for _, v in buses)
    # SUMO needs every flow / person flow / vehicle sorted by start time (definitions first)
    import re
    head = [l for l in out if "<vType" in l or "<route " in l or l == "<routes>"]
    body = [l for l in out if l not in head]
    start = lambda l: float(re.search(r'(?:begin|depart)="([\d.]+)"', l).group(1))
    out = head + sorted(body, key=start)
    out.append('</routes>')
    with open(path, "w") as f:
        f.write("\n".join(out) + "\n")
