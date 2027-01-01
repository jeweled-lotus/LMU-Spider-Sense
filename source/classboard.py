"""Read-only class standings for LMU Mono. GPL-3.0-or-later."""
import math
from brands import manufacturer
from notices import NOTICE_SECONDS
from dataclasses import dataclass


@dataclass(frozen=True)
class Entry:
    rank: int
    name: str
    timing: str
    tyre: str
    energy: int | None
    status: str
    player: bool = False
    last_lap: float | None = None
    lap_mark: str = "white"
    brand: str = ""
    slot: int | None = None
    pitting: bool = False


@dataclass(frozen=True)
class Board:
    group: str = ""
    count: int = 0
    rows: tuple[Entry,...] = ()
    edges: tuple[Entry,...] = ()


def sample_board():
    # Sample data is only used in previews and when positioning without a car.
    return Board("GT3",26,(
        Entry(7,"A Farfus","+1.3","M",8,"PIT",brand="BMW",slot=7),
        Entry(8,"Alex Reed#1234","+1.5","M",77,"",True,brand="McLaren",slot=8),
        Entry(9,"F Heriau","+2.8","S",24,"",brand="Ferrari",slot=9),
    ),(
        Entry(6,"J Adam","+0.8","M",63,"",brand="Aston Martin",slot=6),
        Entry(10,"R Lietz","+0.4","M",54,"",brand="Porsche",slot=10),
    ))


def decode(value):
    return value.decode("utf-8","replace").strip()


def gap(car,ahead,race):
    """Compare adjacent class ranks, including the car just outside the window."""
    if ahead is None:
        return "—"
    if race:
        # The native interval is to the previous OVERALL position. A different
        # class may sit between the pair, so never use it across that gap.
        if car.mPlace==ahead.mPlace+1:
            if car.mLapsBehindNext>0:
                return f"+{car.mLapsBehindNext}L"
            if car.mLapsBehindNext==0 and 0<car.mTimeBehindNext<3600000:
                return f"+{car.mTimeBehindNext:.1f}"
        laps=car.mLapsBehindLeader-ahead.mLapsBehindLeader
        if laps>0:
            return f"+{laps}L"
        if laps<0:
            return "—"
        a,b=car.mTimeBehindLeader,ahead.mTimeBehindLeader
        if not 0<=b<a<3600000:
            return "—"
    else:
        a,b=car.mBestLapTime,ahead.mBestLapTime
        if not 0<b<=a<6000:
            return "—"
    return f"+{a-b:.1f}"


def compounds(v):
    """Prefer LMU's per-wheel types. Axle names can fill missing wheel data."""
    names = {b"soft":"S", b"medium":"M", b"hard":"H", b"wet":"W"}
    result = []
    for offset, field in ((0,"mFrontTireCompoundName"), (2,"mRearTireCompoundName")):
        name = getattr(v,field,b"").strip().lower()
        axle = names.get(name)
        types = [w.mCompoundType for w in v.mWheels[offset:offset+2]]
        codes = ["SMHW"[t] for t in types if 0 <= t <= 3]
        if len(codes) < 2:
            if not axle:
                return ""
            codes.append(axle)
        # Mixed tyres are possible. A single axle name cannot describe both.
        if len(set(codes)) == 1 and axle and codes[0] != axle:
            return ""  # conflicting telemetry e.g. while fitting tyres
        result.extend(codes)
    return "".join(dict.fromkeys(result))


def details(h,index,car):
    v=h.lmuTeleVeh(index)
    # The native leaderboard compares virtual energy across the entire class.
    # Remote petrol telemetry can be a fixed half tank even during a race.
    if v.mID != car.mID or not (v.mVehicleModel or getattr(v,"mVehicleName",b"")):
        return "",None,""
    name=getattr(v,"mVehicleName",b"")
    if name and car.mVehicleName and name != car.mVehicleName:
        return "",None,""
    fraction=v.mVirtualEnergy
    energy=round(fraction*100) if 0 <= fraction <= 1 and math.isfinite(fraction) else None
    return compounds(v),energy,manufacturer(v.mVehicleModel)


class Retirements:
    """Accept a scored DNF only while following the same driver in a race."""
    def __init__(self):
        self.previous={}
        self.pending=[]
        self.poll=None
        self.until=0
        self.active=None

    def update(self,h,info,player,now,busy):
        if info.mSession<10 or info.mGamePhase not in (5,6):
            if self.poll is not None:
                self.__init__()
            return None
        if self.poll is not None and not 0<=now-self.poll<1.5:
            self.__init__()
        if self.poll is None or now-self.poll>=.25:
            self.poll=now
            current={}
            for n in range(min(info.mNumVehicles,104)):
                car=h.lmuScorVeh(n)
                key=(car.mID,car.mDriverName)
                if key[0]==player.mID or not key[1]:
                    continue
                current[key]=car.mFinishStatus
                if current[key]==2 and self.previous.get(key)==0:
                    try:
                        v=h.lmuTeleVeh(n)
                        brand=manufacturer(v.mVehicleModel) if v.mID==key[0] else ""
                    except IndexError:
                        brand=""
                    self.pending.append((now+20,decode(key[1]),brand))
            self.previous=current
        if now>=self.until:
            self.active=None
        if not busy and self.active is None:
            while self.pending:
                expires,name,brand=self.pending.pop(0)
                if expires>now:
                    self.active=(name,brand)
                    self.until=now+NOTICE_SECONDS
                    break
        return None if busy else self.active


class LapFlashes:
    """Briefly show each car's newly scored lap. Store snapshots, not shared views."""
    def __init__(self):
        self.poll = None
        self.previous = {}
        self.pending = {}
        self.shown = {}
        self.improved = {}
        self.overall = math.inf

    def update(self, cars, now, overall=None):
        if self.poll is None or not 0 <= now - self.poll < 1.5:
            self.previous.clear()
            self.pending.clear()
            self.shown.clear()
            self.improved.clear()
            self.overall=math.inf
        self.poll = now
        current = {c.mID:(c.mTotalLaps,c.mLapStartET,c.mLastLapTime,c.mBestLapTime) for c in cars}
        # The rows are class-filtered, but the purple time is outright.
        field=overall if overall is not None else min((v[3] for v in current.values() if 0<v[3]<6000),default=math.inf)
        prior_field=self.overall
        self.overall=min(field,prior_field)
        for slot,(count,start,last,best) in current.items():
            old = self.previous.get(slot)
            if old is None or count < old[0] or count > old[0]+1 or start < old[1]:
                self.pending.pop(slot,None)
                self.shown.pop(slot,None)
                self.improved.pop(slot,None)
                continue
            # Scoring may publish a new PB just before or after the lap counter.
            # Require an actual change to the official best, never a rounded tie.
            if 0 < best < 6000 and (not 0 < old[3] < 6000 or best < old[3]-.00051):
                fastest = best < prior_field-.00051 and best <= field+.00051
                self.improved[slot]=(best,now+5,"purple" if fastest else "green")
            if count == old[0]+1:
                self.pending[slot] = (old[2],old[1],now+3)
                self.shown.pop(slot,None)
            if slot in self.pending:
                prior,begin,limit = self.pending[slot]
                updated=self.improved.get(slot)
                confirmed=updated and now<updated[1] and abs(last-updated[0])<.00051
                if now > limit:
                    del self.pending[slot]
                elif 0 < last < 6000 and (last != prior or abs(start-begin-last)<.005 or confirmed):
                    self.shown[slot] = (last,now+5,"white")
                    del self.pending[slot]
            if slot in self.shown and slot in self.improved:
                scored,until,_=self.shown[slot]
                new_best,expires,mark=self.improved[slot]
                if now < expires and abs(scored-new_best)<.00051:
                    self.shown[slot]=(scored,until,mark)
                    del self.improved[slot]
        self.previous = current
        self.shown={k:v for k,v in self.shown.items() if k in current and now<v[1]}
        self.improved={k:v for k,v in self.improved.items() if k in current and now<v[1]}
        return {k:(v[0],v[2]) for k,v in self.shown.items()}


def pending_penalties(h,index,car):
    count=getattr(car,"mNumPenalties",0)
    if count<=0 or car.mFinishStatus:
        return ()
    codes=h.lmuResults(index).get("penalty","")
    if len(codes)>count:
        codes=""
    return tuple({"D":"DT","S":"SG"}.get(c,"PEN") for c in codes.ljust(count,"?"))


def race_status(h,index,car):
    """The scoring count gates TinyPedal's event-based penalty details."""
    final={1:"FIN",2:"DNF",3:"DQ"}.get(car.mFinishStatus)
    if final:
        return final
    pending=pending_penalties(h,index,car)
    if pending:
        return "SG" if "SG" in pending else "DT" if "DT" in pending else "PEN"
    return "PIT" if car.mInPits or car.mInGarageStall or car.mPitState in (2,3,4) else ""


def read_board(h,race,flashes=None,now=0.):
    current=h.lmuScorVeh()
    group=current.mVehicleClass
    player=current.mID
    if not group:
        return Board()
    cars=[]
    overall=math.inf
    for index in range(min(128,max(0,h.lmuScorInfo.mNumVehicles))):
        car=h.lmuScorVeh(index)
        if flashes is not None and 0<car.mBestLapTime<6000:
            overall=min(overall,car.mBestLapTime)
        if car.mVehicleClass==group and car.mPlace>0:
            cars.append((car.mPlace,index,car.mID,car))
    cars.sort(key=lambda c:c[0])
    me=next((i for i,c in enumerate(cars) if c[2]==player),None)
    if me is None:
        return Board()
    times=flashes.update((c[3] for c in cars),now,overall) if flashes is not None else {}
    rows,edges=[],[]
    # Match the displayed centre (P2 when leading), including the faded P4.
    center=max(1,me)
    for i in range(max(center-2,0),min(center+3,len(cars))):
        place,index,slot,car=cars[i]
        if car.mID!=slot or car.mPlace!=place or car.mVehicleClass!=group:
            return Board()
        ahead=cars[i-1][-1] if i else None
        if ahead is not None and (ahead.mID!=cars[i-1][2] or ahead.mVehicleClass!=group or ahead.mPlace>=place):
            return Board()
        status=race_status(h,index,car)
        if car.mID!=slot:
            return Board()
        tyre,energy,brand=details(h,index,car)
        bucket = rows if abs(i-center)<=1 else edges
        bucket.append(Entry(i+1,decode(car.mDriverName),gap(car,ahead,race),tyre,energy,status,slot==player,*times.get(slot,(None,"white")),brand=brand,slot=slot,
                            pitting=bool(car.mInPits or car.mPitState in (2,3,4))))
    return Board(decode(group),len(cars),tuple(rows),tuple(edges))
