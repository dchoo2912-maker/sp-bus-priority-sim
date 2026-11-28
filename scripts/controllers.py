"""Adaptive signal controllers driven through TraCI/libsumo.

Phase layout at every intersection (same as the fixed program):
  0 arterial green (+ peds crossing the side streets)   1 ped clearance   2 yellow
  3 side-street green (+ peds crossing the arterial)   4 ped clearance   5 yellow

Modes
  mp       plain max-pressure (Varaiya 2013): vehicle queues, every vehicle counts once
  mp_bus   this study's rule: max-pressure, but a bus within BUS_DETECT m of the stop line
           holds its green (up to MAX_GREEN) or is served at the next decision
  occ_mp   occupancy-weighted max-pressure (Ahmed, Liu & Gayah 2024): each lane's pressure is
           scaled by the average occupancy of the vehicles queued on it
  xu_tsp   rule-based max-pressure with transit priority (Xu et al. 2022): whenever a bus is
           waiting (stopped) at the signal, the next decision must serve it; otherwise max-pressure

Sensor-error options (environment variables, default off)
  QUEUE_NOISE  standard deviation of a multiplicative error on every queue count (e.g. 0.2)
  BUS_MISS     probability that a given bus is never detected at a given intersection (e.g. 0.2)
"""
import os, random, zlib

GREENS = (0, 3)
MIN_GREEN = int(os.environ.get("MP_MIN_GREEN", 10))  # s, protects pedestrians who just started crossing
MAX_GREEN = 60     # s, same cap for all max-pressure controllers
DECIDE_EVERY = 5   # s
BUS_DETECT = int(os.environ.get("BUS_DETECT", 120))  # m before the stop line at which a bus requests priority
QUEUE_NOISE = float(os.environ.get("QUEUE_NOISE", 0))
BUS_MISS = float(os.environ.get("BUS_MISS", 0))
OCC = {"bus": 60.0, "passenger": 1.4}


class MaxPressure:
    def __init__(self, tc, tls_ids, mode="mp", seed=0):
        self.tc, self.ids, self.mode = tc, list(tls_ids), mode
        self.rng = random.Random(seed * 7919 + 17)
        self.links = {}          # tls -> phase -> list of (in_lane, out_lane)
        self.green_start = {}
        self.target = {}
        for t in self.ids:
            tc.trafficlight.setProgram(t, "fixed")
            ctrl = tc.trafficlight.getControlledLinks(t)
            logic = [l for l in tc.trafficlight.getAllProgramLogics(t) if l.programID == "fixed"][0]
            self.links[t] = {}
            for p in GREENS:
                movs = set()
                for i, s in enumerate(logic.phases[p].state):
                    if s in "Gg" and ctrl[i]:
                        a, b, _ = ctrl[i][0]
                        if not a.startswith(":"):          # skip pedestrian crossings
                            movs.add((a, b))
                self.links[t][p] = sorted(movs)
            tc.trafficlight.setPhase(t, 0)
            tc.trafficlight.setPhaseDuration(t, 1e6)
            self.green_start[t] = 0.0
            self.target[t] = None

    # ---- sensing (with optional errors) -------------------------------------------------
    def queue(self, lane):
        """Halted vehicles on a lane. A bus dwelling at a stop is not queuing for road space, so it is
        not counted (this matters only on the bus lanes, index 3)."""
        q = self.tc.lane.getLastStepHaltingNumber(lane)
        if q and lane.endswith("_3"):
            q -= sum(1 for v in self.tc.lane.getLastStepVehicleIDs(lane) if self.tc.vehicle.isAtBusStop(v))
        if QUEUE_NOISE and q:
            q = max(0.0, q * self.rng.gauss(1.0, QUEUE_NOISE))
        return q

    def detected(self, veh, t):
        if not BUS_MISS:
            return True
        return (zlib.crc32(f"{veh}|{t}".encode()) % 10000) / 10000.0 >= BUS_MISS

    def mean_queued_occupancy(self, lane):
        occ = [OCC.get(self.tc.vehicle.getVehicleClass(v), 1.4) for v in self.tc.lane.getLastStepVehicleIDs(lane)
               if self.tc.vehicle.getSpeed(v) < 0.1]
        return sum(occ) / len(occ) if occ else OCC["passenger"]

    # ---- decision rules -------------------------------------------------------------------
    def pressure(self, t, p):
        """Each incoming lane counts once: its queue minus the average queue on the lanes it feeds.
        occ_mp multiplies each lane's term by the average occupancy of the vehicles queued on it."""
        feeds = {}
        for a, b in self.links[t][p]:
            feeds.setdefault(a, []).append(b)
        total = 0.0
        for a, bs in feeds.items():
            term = self.queue(a) - sum(self.queue(b) for b in bs) / len(bs)
            if self.mode == "occ_mp":
                term *= self.mean_queued_occupancy(a)
            total += term
        return total

    def bus_on(self, t, p, waiting_only):
        """A detected bus on a bus lane served by phase p: approaching within BUS_DETECT m, or
        (waiting_only) stopped at the signal."""
        for a, _ in self.links[t][p]:
            if not a.endswith("_3"):
                continue
            length = self.tc.lane.getLength(a)
            for v in self.tc.lane.getLastStepVehicleIDs(a):
                if self.tc.vehicle.getVehicleClass(v) != "bus" or self.tc.vehicle.isAtBusStop(v) or not self.detected(v, t):
                    continue
                dist = length - self.tc.vehicle.getLanePosition(v)
                if waiting_only:
                    if self.tc.vehicle.getSpeed(v) < 0.1 and dist <= BUS_DETECT:
                        return True
                elif dist <= BUS_DETECT:
                    return True
        return False

    def step(self, now):
        tl = self.tc.trafficlight
        for t in self.ids:
            ph = tl.getPhase(t)
            if ph not in GREENS:
                continue
            if self.target[t] is not None:          # just arrived at a new green
                tl.setPhaseDuration(t, 1e6)
                self.green_start[t] = now
                self.target[t] = None
                continue
            g = now - self.green_start[t]
            if g < MIN_GREEN or int(now) % DECIDE_EVERY:
                continue
            other = 3 if ph == 0 else 0
            if self.mode == "mp_bus" and self.bus_on(t, ph, False) and g < MAX_GREEN:
                switch = False                       # hold green for an approaching bus
            elif self.mode == "mp_bus" and self.bus_on(t, other, False):
                switch = True                        # bus approaching on red: serve it next
            elif self.mode == "xu_tsp" and self.bus_on(t, ph, True) and g < MAX_GREEN:
                switch = False                       # a waiting bus is being served
            elif self.mode == "xu_tsp" and self.bus_on(t, other, True):
                switch = True                        # a bus is waiting on red: must be served
            elif g >= MAX_GREEN:
                switch = True
            else:
                switch = self.pressure(t, other) > self.pressure(t, ph)
            if switch:
                tl.setPhase(t, ph + 1)              # clearance -> yellow -> other green
                self.target[t] = other
