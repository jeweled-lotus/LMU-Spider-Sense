# GPL-3.0-or-later
"""Estimate race distance and optional post-stop range without touching the MFD."""
from dataclasses import dataclass
from notices import NOTICE_SECONDS
import math
import re


def pit_targets(payload):
    """LMU PMC 6 is target VE (%), PMC 7 is L/% with VE, otherwise litres."""
    rows=(payload.get("pitMenu") or {}).get("pitMenu") or []
    by_id={}
    for row in rows:
        if not isinstance(row,dict):
            continue
        name=str(row.get("name","")).strip().upper().rstrip(":")
        code=row.get("PMC Value", {"VIRTUAL ENERGY":6,"FUEL":7,"FUEL RATIO":7}.get(name))
        if code in (6,7):
            by_id[code]=row
    energy=by_id.get(6,{}).get("currentSetting")
    if 6 in by_id and (type(energy) is not int or not 0<=energy<=100):
        return None,None
    level=None
    fuel=by_id.get(7,{})
    idx=fuel.get("currentSetting")
    if type(idx) is int and idx>=0:
        try:
            text=fuel["settings"][idx]["text"].strip().lower().replace(",",".")
            match=re.match(r"^(\d+(?:\.\d+)?)",text)
            if match:
                amount=float(match.group(1))
                if energy is not None and 0<amount<5:
                    level=energy*amount
                elif energy is None and amount<=500:
                    level=amount*(3.7854118 if "gal" in text else 1)
        except (KeyError, IndexError, TypeError, AttributeError):
            pass
    return level,None if energy is None else energy/100


@dataclass(frozen=True)
class Reach:
    distance: int = 0
    remaining: float = 0.
    single: bool | None = None
    shortage: str = ""
    planned_margin: float | None = None
    deficit: float = 0.
    surplus: tuple = ()  # (resource index, spare laps), for the grid reminder
    risk: str = ""  # enough for the projection, but not one more timed lap
    sufficient: bool = False
    has_ve: bool = True


def reach(total, done, progress, full, left, has_ve, pit_targets=(None,None),
          levels=(None,None), tank=0, pit_state=0, lap_cap=0):
    if total is None or not math.isfinite(total) or total<=0:
        return Reach()
    distance=math.ceil(total-1e-9)
    remaining=max(0.,distance-done-max(0.,min(1.,progress)))
    count=2 if has_ve else 1
    capacities=full[:count]
    # One known limiting resource already proves that a stop is required.
    if any(v is None or not math.isfinite(v) or v<=0 for v in capacities):
        known_short=any(v is not None and 0<v<distance-1e-8 for v in capacities)
        return Reach(distance,remaining,False if known_short else None)
    # Classification uses the *entire* event, including after a pit stop.
    single=min(capacities)+1e-8>=distance
    missing=[n for n,value in enumerate(left[:count])
             if value is not None and 0<=value<remaining-1e-8]
    shortage=""
    if single and missing:
        shortage="both" if len(missing)>1 else ("fuel","energy")[missing[0]]
    surplus=()
    risk=""
    sufficient=False
    if single and remaining>0 and not shortage and all(
            v is not None and math.isfinite(v) and v>=0 for v in left[:count]):
        # A float means a timed projection; an integer is a confirmed lap
        # count. Never add a lap past the official cap or move the goalposts
        # on the percentage bars and actual shortfall calculation.
        if isinstance(total,float) and (not lap_cap or distance<lap_cap):
            tight=[n for n,v in enumerate(left[:count]) if v<remaining+1-1e-8]
            if tight:
                risk="both" if len(tight)>1 else ("fuel","energy")[tight[0]]
        sufficient=not risk
        if sufficient:
            surplus=tuple((n,v-remaining) for n,v in enumerate(left[:count]) if v-remaining>=3.-1e-8)
    margin=None
    if pit_state in (1,2,3) and tank>0:
        # A requested stop is projected at the next line crossing. At the
        # pit box use actual progress. Targets are absolute, not additions.
        to_stop=min(remaining,1-progress) if pit_state in (1,2) else 0.
        usable=[]
        for target,cap,maximum,amount in zip(pit_targets,capacities,(tank,1.),levels):
            if target is None or amount is None or not 0<=target<=maximum+.05 or amount<0:
                break
            usable.append(max(min(1.,target/maximum)*cap,amount/maximum*cap-to_stop))
        if len(usable)==count:
            margin=min(usable)-(remaining-to_stop)
    deficit=max((remaining-left[i] for i in missing),default=0.)
    return Reach(distance,remaining,single,shortage,margin,deficit,surplus,risk,sufficient,has_ve)


class RangeNotice:
    """Only grid text. Keep the short-race resource icons live after green."""
    def __init__(self):
        self.long=False
        self.candidate=None
        self.since=0.
        self.published=None
        self.until=0.

    def update(self,now,estimate,prestart,visible=True):
        if self.long:
            return "",""
        excess=tuple(i for i,_ in estimate.surplus)
        key=(estimate.single,estimate.shortage,estimate.risk,estimate.sufficient,excess)
        if key!=self.candidate:
            self.candidate=key
            self.since=now
        if now-self.since<1.:
            return "",""
        if estimate.single is False:
            self.long=True
        if estimate.single is not True or not visible:
            return "",""
        light=estimate.shortage
        if not prestart:
            return light,""
        # Time a change of assessment, not each decimal update to the
        # amount. Surplus replaces the all-clear instead of chaining it.
        message=light or ("risk" if estimate.risk else "extra" if estimate.surplus else
                          "ok" if estimate.sufficient else "")
        if not message:
            return light,""
        event=(message,estimate.risk,excess)
        if self.published!=event:
            self.published=event
            self.until=now+NOTICE_SECONDS
        return light,message if now<self.until else ""
