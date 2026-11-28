"""Max-pressure and max-pressure + bus priority for arbitrary SUMO signal programs.

Each controlled intersection keeps its own set of green states (taken from its static program).
Switching goes through a generated 3 s yellow and 2 s all-red for every link that loses green,
which also gives pedestrians on a crossing that turns red a 5 s clearance.
"""
import os
MIN_GREEN = int(os.environ.get("MP_MIN_GREEN", 10))
MAX_GREEN = 60
DECIDE_EVERY = 5
BUS_DETECT = 120
YELLOW, ALL_RED = 3, 2

def is_green(c): return c in "Gg"

class MaxPressureReal:
    def __init__(self, tc, tls_ids, bus_priority=False):
        self.tc, self.ids, self.bp = tc, list(tls_ids), bus_priority
        self.cand, self.links, self.buslanes, self.state = {}, {}, {}, {}
        for t in self.ids:
            links = tc.trafficlight.getControlledLinks(t)           # per link index: [(in, out, via)]
            logic = [l for l in tc.trafficlight.getAllProgramLogics(t) if l.programID == tc.trafficlight.getProgram(t)][0]
            greens = []
            for ph in logic.phases:
                s = ph.state
                if "y" in s or "Y" in s or not any(is_green(c) for c in s): continue
                if s not in greens: greens.append(s)
            self.cand[t] = greens
            self.links[t] = [(l[0][0], l[0][1]) if l else None for l in links]
            self.buslanes[t] = sorted({l[0][0] for l in links if l and self._bus_only(l[0][0])})
            self.state[t] = {"cur": greens[0], "since": 0.0, "queue": []}
            tc.trafficlight.setRedYellowGreenState(t, greens[0])

    def _bus_only(self, lane):
        a = self.tc.lane.getAllowed(lane)
        return bool(a) and "bus" in a and "passenger" not in a

    def pressure(self, t, s):
        L = self.tc.lane; feeds = {}
        for i, c in enumerate(s):
            lk = self.links[t][i]
            if not is_green(c) or lk is None or lk[0].startswith(":"): continue
            feeds.setdefault(lk[0], set()).add(lk[1])
        return sum(L.getLastStepHaltingNumber(a) - sum(L.getLastStepHaltingNumber(b) for b in bs) / len(bs)
                   for a, bs in feeds.items())

    def serves(self, t, s, lane):
        return any(is_green(c) and self.links[t][i] and self.links[t][i][0] == lane for i, c in enumerate(s))

    def bus_lanes_requesting(self, t):
        out = []
        for lane in self.buslanes[t]:
            ln = self.tc.lane.getLength(lane)
            for v in self.tc.lane.getLastStepVehicleIDs(lane):
                if self.tc.vehicle.getVehicleClass(v) == "bus" and ln - self.tc.vehicle.getLanePosition(v) <= BUS_DETECT \
                        and not self.tc.vehicle.isAtBusStop(v):
                    out.append(lane); break
        return out

    def start_switch(self, t, now, target):
        st = self.state[t]; cur = st["cur"]
        y = "".join("y" if is_green(a) and not is_green(b) else (a if is_green(a) and is_green(b) else "r") for a, b in zip(cur, target))
        ar = "".join(a if is_green(a) and is_green(b) else "r" for a, b in zip(cur, target))
        st["queue"] = [(y, YELLOW), (ar, ALL_RED), (target, None)]
        self._advance(t, now)

    def _advance(self, t, now):
        st = self.state[t]
        s, d = st["queue"].pop(0)
        self.tc.trafficlight.setRedYellowGreenState(t, s)
        st["until"] = now + d if d else None
        if d is None:
            st["cur"], st["since"] = s, now

    def step(self, now):
        for t in self.ids:
            st = self.state[t]
            if st["queue"]:
                if now >= st["until"]: self._advance(t, now)
                continue
            g = now - st["since"]
            if g < MIN_GREEN or int(now) % DECIDE_EVERY: continue
            cur = st["cur"]; others = [s for s in self.cand[t] if s != cur]
            if not others: continue
            target = None
            if self.bp:
                req = self.bus_lanes_requesting(t)
                if req and any(self.serves(t, cur, l) for l in req) and g < MAX_GREEN:
                    continue                                            # hold green for the bus
                if req:
                    opts = [s for s in others if any(self.serves(t, s, l) for l in req)]
                    if opts: target = max(opts, key=lambda s: self.pressure(t, s))
            if target is None:
                best = max(others, key=lambda s: self.pressure(t, s))
                if g >= MAX_GREEN or self.pressure(t, best) > self.pressure(t, cur):
                    target = best
            if target is not None:
                self.start_switch(t, now, target)
