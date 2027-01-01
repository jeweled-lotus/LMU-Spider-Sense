"""Local, short-lived handover of confirmed LMU penalty events."""
import hashlib
import json
import logging
import time


class PenaltyCache:
    def __init__(self, path, pid):
        self.path, self.pid = path, pid
        self.next_check = 0
        self.first = True
        self.saved = None
        self.saved_at = 0

    def update(self, scoring, results):
        now = time.time()
        if now < self.next_check:
            return
        self.next_check = now + .5
        try:
            self._update(scoring, results, now)
        except Exception:
            self.next_check = now + 15
            logging.exception("Penalty handover unavailable")

    def _update(self, scoring, results, now):
        i = scoring.scoringInfo
        et = i.mCurrentET
        if not i.mNumVehicles or not i.mTrackName or et <= 0:
            return
        key = [self.pid, i.mTrackName.hex(), i.mSession, i.mStartET, i.mEndET]
        prior = {}
        if self.first:
            self.first = False
            try:
                d = json.loads(self.path.read_text("utf8"))
                if (d["key"] == key and 0 <= now-d["time"] < 90 and
                        0 <= et-d["et"] < 60 and isinstance(d["active"],dict)):
                    prior = d["active"]
            except (OSError, ValueError, TypeError, KeyError):
                pass
        active = {}
        for index in range(min(128, i.mNumVehicles)):
            v = scoring.vehScoringInfo[index]
            count = v.mNumPenalties
            name = v.mDriverName
            if not count or not name or v.mFinishStatus:
                continue
            token = f"{v.mID}:{v.mTotalLaps}:" + hashlib.sha256(name).hexdigest()[:24]
            codes = results.data.get(name, {}).get("penalty","")
            if not codes and token in prior:
                old = prior[token]
                if isinstance(old,str) and len(old)==count and set(old)<={"D","S"}:
                    codes = results._get_driver(name)["penalty"] = old
            if len(codes)==count and set(codes)<={"D","S"}:
                active[token] = codes
        if not active:
            if self.saved != {}:
                self.path.unlink(missing_ok=True)
                self.saved = {}
            return
        if self.saved == (key,active) and now-self.saved_at < 15:
            return
        temp = self.path.with_suffix(".tmp")
        temp.write_text(json.dumps(dict(key=key, time=now, et=et, active=active)), "utf8")
        temp.replace(self.path)
        self.saved, self.saved_at = (key,active), now
