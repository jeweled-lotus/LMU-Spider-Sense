# GPL-3.0-or-later
"""Race distance inputs available before the green flag."""
from http.client import HTTPConnection, HTTPException
from statistics import median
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


def garage_player(h, info, current):
    """Scoring can arrive before the clock starts and the adapter syncs its player."""
    if (current.mIsPlayer or info.mInRealtime or info.mSession < 10
            or info.mGamePhase not in (0,1,2,3,4,9)):
        return current
    for n in range(min(info.mNumVehicles, 104)):
        row = h.lmuScorVeh(n)
        if row.mIsPlayer:
            return row
    return current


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


def watch_data(resource, size=262144):
    conn = HTTPConnection("127.0.0.1", 6397, timeout=.45)
    try:
        conn.request("GET", "/rest/watch/" + resource)
        resp = conn.getresponse()
        if resp.status == 200:
            return json.loads(resp.read(size))
    except (OSError, HTTPException, ValueError, TypeError, AttributeError, ArithmeticError):
        pass
    finally:
        conn.close()


def fetch_limits(track, length, session):
    data = watch_data("sessionInfo")
    if isinstance(data,dict):
        return race_limits(data,track,length,session)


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
    return (type(seconds) in (int,float) and 0 < seconds < 6000 and math.isfinite(seconds)
            and (length <= 0 or 30 <= length*3.6/seconds <= 350))


def projected_laps(duration, limit, pace):
    if pace and 1 < duration < 3600000:
        projection = duration / pace
        if not limit or projection < limit:
            return math.floor(projection*10 + .5 + 1e-9)/10
    return limit or None


def setup_from_watch():
    """Cold garage fallback, called off the UI thread only on the Basic setup tab."""
    info = watch_data("sessionInfo")
    if not isinstance(info,dict) or info.get("gamePhase") not in (0,1,2,3,4,9):
        return None
    session = info.get("session")
    track, length = info.get("trackName"), info.get("lapDistance")
    if (session not in ("RACE1","RACE2","RACE3","RACE4") or not track
            or type(length) not in (float,int) or not 0 < length < 1000000):
        return None
    limits = race_limits(info,track,length,9+int(session[-1]))
    if not limits:
        return None
    duration, limit = limits
    if not duration:
        return limit
    rows = watch_data("standings",2097152)
    if not isinstance(rows,list):
        return None
    rows = [r for r in rows if isinstance(r,dict)]
    player = next((r for r in rows if r.get("player") is True),None)
    if (not player or player.get("lapsCompleted") != 0
            or player.get("finishStatus") != "FSTAT_NONE"):
        return None
    qual = qualifying_pace(track,length,player.get("driverName"),player.get("vehicleName"))
    pace = next((p for p in (qual,player.get("bestLapTime"),player.get("estimatedLapTime"))
                 if usable_pace(p,length)),None)
    if not pace and player.get("carClass"):
        peers = [r["estimatedLapTime"] for r in rows if r.get("carClass")==player["carClass"]
                 and usable_pace(r.get("estimatedLapTime"),length)]
        if peers:
            pace = median(peers)
    return projected_laps(duration,limit,pace) if pace else None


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
