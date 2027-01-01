# GPL-3.0-or-later. TinyPedal LMU Mono, 2026-12-27.
import json
import math
import re
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from stint import pit_targets
from notices import NOTICE_SECONDS

UNKNOWN = (None,) * 4


def service_data():
    # Same local LMU endpoint and FL, FR, RL, RR order as TinyPedal's LMU REST adapter.
    connection = HTTPConnection("127.0.0.1", 6397, timeout=0.45)
    try:
        connection.request("GET", "/rest/garage/UIScreen/RepairAndRefuel")
        response = connection.getresponse()
        if response.status != 200:
            return UNKNOWN,(None,None)
        data = json.loads(response.read(2097152))
        targets = pit_targets(data)
        values = (data.get("wearables") or {}).get("suspension")
        if not isinstance(values, list) or len(values) != 4:
            return UNKNOWN, targets
        return tuple(
            v if type(v) in (float, int) and math.isfinite(v) and 0 <= v <= 1 else None for v in values
        ),targets
    except Exception:
        return UNKNOWN,(None,None)
    finally:
        connection.close()


def setup_rates(data):
    """Garage estimates in litres or fractional energy per lap, independent of UI language."""
    rates = []
    for key, scale in (("VM_FUEL_CAPACITY", 1), ("VM_VIRTUAL_ENERGY", 100)):
        rows = (data.get(key) or {},)
        if key=="VM_FUEL_CAPACITY":
            rows += (data.get("VM_FUEL_LEVEL") or {},)
        rate = None
        for field,row in ((field,row) for field in ("stringValue","lastSavedStringValue") for row in rows):
            match = re.match(r"^\s*(\d+(?:[.,]\d+)?)[^(]*\(\s*(\d+(?:[.,]\d+)?)", str(row.get(field, "")))
            if match:
                level, laps = (float(x.replace(",", ".")) for x in match.groups())
                if level > 0 and 0 < laps <= 1000:
                    if scale==1 and "gal" in match.group().lower():
                        level*=3.7854118
                    rate = level / scale / laps
                    break
        rates.append(rate)
    return tuple(rates)


def garage():
    conn = HTTPConnection("127.0.0.1", 6397, timeout=0.5)
    try:
        conn.request("GET", "/rest/garage/getPlayerGarageData")
        reply = conn.getresponse()
        if reply.status == 200:
            return setup_rates(json.loads(reply.read(2097152)))
    except Exception:
        pass
    finally:
        conn.close()
    return (None, None)


class DamageFeed:
    def __init__(self):
        self.worker = ThreadPoolExecutor(1, thread_name_prefix="LMU-status")
        self.task = self.setup_task = None
        self.reset()

    def reset(self):
        if self.task is not None:
            self.task.cancel()
        self.task = None
        if self.setup_task is not None:
            self.setup_task.cancel()
        self.setup_task = None
        self.rates = (None, None)
        self.next_setup = -1
        self.targets=(None,None)
        self.values = UNKNOWN
        self.due = -1
        self.expire = -1

    def sample(self, now):
        if self.task is not None and self.task.done():
            self.values,self.targets = self.task.result() if now < self.expire else (UNKNOWN,(None,None))
            self.task = None
        if now >= self.due and self.task is None:
            if now>=self.expire:
                self.targets=(None,None)
                self.values=UNKNOWN
            self.task = self.worker.submit(service_data)
            self.due = now + 1
            self.expire = now + 2
        self.prepare(now)
        return self.values if now < self.expire else UNKNOWN

    def prepare(self,now):
        """Fetch consumption in the garage before the starting grid appears."""
        if self.setup_task is not None and self.setup_task.done():
            self.rates = self.setup_task.result()
            self.setup_task = None
        if now >= self.next_setup and self.setup_task is None:
            self.setup_task = self.worker.submit(garage)
            self.next_setup = now + (20 if all(self.rates) else 2)

    def close(self):
        self.worker.shutdown(wait=False, cancel_futures=True)


class Benchmarks:
    HIGHLIGHT_SECONDS = 2.0
    # Only compare recorded valid sector times. Never subtract unrelated all-time splits.
    def __init__(self):
        self.best_by_id = {}
        self.last_pb = None
        self.overall = None
        self.overall_owner = None
        self.record_at = None
        self.record_until = 0
        self.record_mark = "white"
        self.last_poll = None
        self.next = 0
        self.field = [None] * 4

    def record(self, v):
        personal = self.best_by_id.setdefault(v.mID, [None] * 4)

        def keep(k, sec):
            if 0 < sec < 7200 and (personal[k] is None or sec < personal[k]):
                personal[k] = sec
                if self.field[k] is None or sec < self.field[k]:
                    self.field[k] = sec

        keep(3, v.mBestLapTime)
        keep(0, v.mBestSector1)
        for a, b, c in [
            (v.mBestLapSector1, v.mBestLapSector2, v.mBestLapTime),
            (v.mLastSector1, v.mLastSector2, v.mLastLapTime),
        ]:
            if 0 < a < b < c:
                keep(0, a)
                keep(1, b - a)
                keep(2, c - b)
        if v.mCountLapFlag == 2 and v.mSector in (0, 2):
            a, b = v.mCurSector1, v.mCurSector2
            keep(0, a)
            if v.mSector == 0 and 0 < a < b:
                keep(1, b - a)
        return personal

    def record_flash(self,now,last,best,grade):
        # Only newly confirmed session PBs count. Do not replay an old PB on
        # attach, pause/resume, a tied lap, or a delayed last-lap packet.
        valid=0 < best < 6000
        if self.last_poll is None or not 0 <= now-self.last_poll < 1.5:
            self.last_pb=best if valid else None
            self.record_at=None
            self.record_until=0
        elif valid and (self.last_pb is None or best < self.last_pb-.00051):
            self.last_pb=best
            self.record_at=None
            self.record_until=now+NOTICE_SECONDS
        self.last_poll=now
        if (now < self.record_until and valid and abs(best-last)<.00051
                and best==self.last_pb and grade in ("purple","green")):
            # Begin only when LAST confirms BEST. Repeated packets must
            # never restart the highlight, even if the field grade changes.
            if self.record_at is None:
                self.record_at=now
            if now-self.record_at < self.HIGHLIGHT_SECONDS:
                return grade
        return "white"

    def read(self, h, info, car, now, idx, previous=None):
        fresh=self.last_poll is None or not 0 <= now-self.last_poll < 1.5
        if fresh:
            self.overall=self.overall_owner=None
        # Check the whole field on the PB packet itself. Waiting for the
        # periodic sector scan can miscolour the start of a new record.
        pb_changed=0<car.mBestLapTime<6000 and (self.last_pb is None or car.mBestLapTime<self.last_pb-.00051)
        if fresh or pb_changed or now >= self.next:
            self.next = now + 0.5
            self.field = [None] * 4
            self.count = 0
            # Snapshot values, not shared-memory pointers. A class best
            # (purple) is not necessarily a new record across all classes.
            # Track only the record needed by the two mirror digits.
            fastest=(car.mBestLapTime,(car.mID,car.mDriverName)) if 0<car.mBestLapTime<6000 else None
            for n in range(min(104, max(0, info.mNumVehicles))):
                other = h.lmuScorVeh(n)
                t=other.mBestLapTime
                if 0<t<6000 and (fastest is None or t<=fastest[0]):
                    candidate=(t,(other.mID,other.mDriverName))
                    if fastest is None or candidate<fastest:
                        fastest=candidate
                if other.mVehicleClass != car.mVehicleClass:
                    continue
                self.count += 1
                for k, num in enumerate(self.record(other)):
                    if num and (self.field[k] is None or num < self.field[k]):
                        self.field[k] = num
            if fastest and (self.overall is None or fastest[0]<self.overall-.00051):
                self.overall,self.overall_owner=fastest
        pb = self.record(car)

        def grade(k, t):
            if not (t > 0 and pb[k]):
                return "white"
            if self.count > 1 and self.field[k] and t <= self.field[k] + 0.00051:
                return "purple"
            if t <= pb[k] + 0.00051:
                return "green"
            return "yellow"

        a, b = car.mCurSector1, car.mCurSector2
        marks = tuple(
            grade(k, t) if k < idx and car.mCountLapFlag == 2 else "white"
            for k, t in enumerate([a, b - a if a > 0 else 0, 0])
        )
        if previous:
            marks = tuple(grade(k, t) for k, t in enumerate(previous))
        # Purple is an outright session record, not merely the class lead.
        best, last = car.mBestLapTime, car.mLastLapTime
        best_mark="white"
        if 0<best<6000:
            mine=self.overall_owner==(car.mID,car.mDriverName)
            best_mark="purple" if mine and self.overall and abs(best-self.overall)<.00051 else "green"
        self.record_mark=self.record_flash(now,last,best,best_mark)
        return marks,self.record_mark,self.record_mark
