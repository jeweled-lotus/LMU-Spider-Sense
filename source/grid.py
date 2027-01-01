# GPL-3.0-or-later
"""Race distance inputs available before the green flag."""
from http.client import HTTPConnection, HTTPException
import json
import math
import time
import xml.etree.ElementTree as ET

from brands import installed_ui


def before_green(info):
    return info.mSession >= 10 and 0 <= info.mGamePhase <= 4


def garage_race(info,car):
    # LMU sends a paused heartbeat (phase 9) on the pre-race setup screen.
    return (info.mSession>=10 and info.mGamePhase in (0,1,2,3,4,9)
            and not getattr(info,"mInRealtime",False) and car.mTotalLaps==0
            and not car.mFinishStatus and getattr(car,"mIsPlayer",True))


def race_limits(data, track, length, session):
    # A previous qualifying session can still be visible during a transition.
    if (data.get("session") != f"RACE{session-9}" or data.get("trackName") != track
            or not isinstance(data.get("lapDistance"), (int,float))
            or not abs(data["lapDistance"]-length) <= 2):
        return None
    seconds = data.get("maxTime", 0)
    laps = data.get("maximumLaps", 0)
    seconds = seconds if type(seconds) in (int,float) and 1 < seconds < 3600000 else 0
    laps = laps if type(laps) is int and 0 < laps <= 999999 else 0
    return (seconds, laps) if seconds or laps else None


def fetch_limits(track, length, session):
    conn = HTTPConnection("127.0.0.1", 6397, timeout=.45)
    try:
        conn.request("GET", "/rest/watch/sessionInfo")
        resp = conn.getresponse()
        if resp.status == 200:
            return race_limits(json.loads(resp.read(262144)),track,length,session)
    except (OSError, HTTPException, ValueError, TypeError, AttributeError, ArithmeticError):
        pass
    finally:
        conn.close()


def qualifying_pace(track, length, driver, vehicle, directory=None):
    """Use only a recent matching qualifying result, read once on a worker."""
    if not (track and driver and vehicle):
        return None
    try:
        if directory is None:
            ui = installed_ui()
            if not ui:
                return None
            directory = ui.parents[1]/"UserData"/"Log"/"Results"
        latest = max(directory.glob("*Q[1-4].xml"),key=lambda p:p.stat().st_mtime,default=None)
        if not latest:
            return None
        stat = latest.stat()
        # NTFS and time.time() can round the same instant in opposite
        # directions. Allow 1 ms of skew for just-written qualifying results.
        if not -.001 <= time.time()-stat.st_mtime <= 3600 or stat.st_size > 16*1024*1024:
            return None
        root = ET.parse(latest).getroot()
        if (root.findtext(".//TrackCourse") != track
                or abs(float(root.findtext(".//TrackLength","0"))-length) > 2):
            return None
        for row in root.iter("Driver"):
            if row.findtext("Name")==driver and row.findtext("VehName")==vehicle:
                return float(row.findtext("BestLapTime","0"))
    except (OSError, ValueError, TypeError, ET.ParseError, LookupError):
        pass
    return None


def usable_pace(seconds, length):
    # Reject uninitialised estimates and stationary/formation-lap timings.
    return (seconds is not None and 0 < seconds < 6000 and math.isfinite(seconds)
            and (length <= 0 or 30 <= length*3.6/seconds <= 350))


class GridPlan:
    def __init__(self):
        self.key = None
        self.task = self.qual_task = None

    def sample(self, now, worker, info, car):
        if not (before_green(info) or garage_race(info,car)) or not (0 < info.mLapDist < 1000000):
            self.key = None
            return None
        track = info.mTrackName.decode("utf8","replace")
        length = info.mLapDist
        key = (track, round(length), info.mSession, car.mDriverName, car.mVehicleName)
        if key != self.key:
            for job in (self.task,self.qual_task):
                if job:
                    job.cancel()
            self.key = key
            self.limits = self.qual = self.task = None
            self.due = 0
            self.qual_task = worker.submit(qualifying_pace,track,length,
                car.mDriverName.decode("utf8","replace"),car.mVehicleName.decode("utf8","replace"))
        if self.qual_task and self.qual_task.done():
            self.qual = self.qual_task.result()
            self.qual_task = None
        if self.task and self.task.done():
            self.limits = self.task.result() or self.limits
            self.task = None
        if self.task is None and now >= self.due and not self.limits:
            self.task = worker.submit(fetch_limits,track,length,info.mSession)
            self.due = now+2
        return self.limits, self.qual
