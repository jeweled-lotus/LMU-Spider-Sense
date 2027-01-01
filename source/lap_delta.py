# GPL-3.0-or-later
"""Live elapsed time against one complete lap, at matching track distance."""
import math
from tinypedal.calculation import delta_telemetry
from tinypedal.process.vehicle import vehicle_position_sync


class LapDelta:
    def __init__(self):
        self.sync = vehicle_position_sync()
        self.lap = self.dist = self.trace = None
        self.et = self.pos = 0.
        self.saved = self.pending = None

    def finish(self, length, elapsed, last):
        points = self.trace
        if not points or len(points) < 3:
            return
        if last > 0 and abs(last-elapsed) < .05:
            elapsed = last
        x, t = points[-1]
        if not (0 <= length-x <= 150*max(0., elapsed-t)+35 and -.25 <= elapsed-t <= 1.0):
            return
        # Scoring can lag behind the telemetry clock near the timing line.
        while len(points)>2 and points[-1][1]>=elapsed:
            points.pop()
        if elapsed > points[-1][1]:
            points.append((length, elapsed))
            self.pending = points

    def compare(self, et, current, start, dist, length, speed, last, best, pit, raw,
                invalid=False):
        if (pit or start<=0 or length<1 or
                not all(map(math.isfinite,(et,current,start,dist,length,speed)))):
            self.trace = self.dist = None
            return None
        if not 0<=dist<=length:
            return None
        # Wait for both packets at the timing line. Never record an old
        # end-of-lap position as the first sample of a new lap, or vice versa.
        if current<2 and dist>length*.5:
            return None
        if (start==self.lap and self.dist is not None and self.dist>length*.9
                and dist<length*.1 and current>2):
            return None
        dt = et-self.et
        if start != self.lap:
            if self.lap is not None and 0<=dt<=1:
                self.finish(length, start-self.lap, last)
            self.trace = [(0.,0.)] if current<=1 and dist<=150*current+35 else None
            self.lap = start
            self.dist = None
            self.sync.send(None)
        elif not 0<=dt<=1:
            self.trace = None
        if invalid:
            self.trace = None
        if self.dist != dist:
            self.dist = self.pos = dist
        elif 0<dt<.5:
            self.pos += max(0.,speed)*dt
        self.et = et
        pos = min(length,self.sync.send(self.pos))
        if self.trace:
            x,t = self.trace[-1]
            if pos-x>150*max(0.,current-t)+35 or x-pos>35:
                self.trace = None
            elif pos>x+1 and current>t and pos<length:
                self.trace.append((pos,current))

        # BEST may update after the lap counter. Keep the old reference
        # until the new one matches, never splice together different laps.
        if self.pending:
            lap_time = self.pending[-1][1]
            if (best>0 and abs(best-lap_time)<.005) or (
                    best<=0 and (not self.saved or lap_time<self.saved[-1][1])):
                if not self.saved or lap_time<self.saved[-1][1]:
                    self.saved = self.pending
                self.pending = None
        if self.saved and (best<=0 or abs(best-self.saved[-1][1])<.005):
            return delta_telemetry(self.saved,pos,current)

        # A mid-session attach may have no local recording of the PB.
        # LMU already reports the cumulative lap difference in every sector.
        if (0<best<7200 and current>.2 and math.isfinite(raw) and raw!=0
                and .1<=current-raw<=best+.5):
            return raw
        return None
