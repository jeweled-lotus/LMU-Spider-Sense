# GPL-3.0-or-later
"""Rear and side proximity in TinyPedal's radar coordinates (right +x, rear +y)."""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Signal:
    slot: int
    path: float     # 0 rear centre, +/-1 corners, then screen heights up each side
    gap: float      # estimated lateral clearance, in metres
    strength: float

    @property
    def height(self):
        return min(1.,2.-abs(self.path))


def clamp(v):
    return max(0., min(1., v))


def smoothstep(t):
    t=clamp(t)
    return t*t*(3.-2.*t)


def footprint(x,y,yaw):
    length, width = 4.6, 2.2
    c,s=abs(math.cos(yaw)),abs(math.sin(yaw))
    half_length=(length*c+width*s)/2
    half_width=(width*c+length*s)/2
    nose=y-half_length
    back=y+half_length
    gap=max(0., abs(x)-width/2-half_width)
    return gap,nose,back


# Estimate time gap from longitudinal separation and the following car's
# speed. Relative speed would lose a side-by-side car at matching speeds.
ENTER_SECONDS = .20
EXIT_SECONDS = .25
MIN_APPROACH = 3.0  # metres between bumpers, even in slow corners
MIN_RELEASE = 4.0


def track_speed(v):
    vel=getattr(v,"mLocalVel",None)
    if vel is None:
        return 0.
    speed=math.hypot(vel.x,vel.z)
    return speed if math.isfinite(speed) and speed<150 else 0.


def nearby(slot,x,y,yaw=0.,speed=0.,held=False):
    if not all(map(math.isfinite,(x,y,yaw,speed))):
        return None
    gap,nose,back=footprint(x,y,yaw)
    if gap>=(3.8 if held else 3.4):
        return None
    # Rear approach has a wider release gate. A passing car only
    # contributes while some part of its body still overlaps ours.
    lateral=1.-.7*clamp(gap/3.8)**1.4
    if y>=0:
        space=nose-2.3
        length=y-space
        entry=max(MIN_APPROACH, speed*ENTER_SECONDS-length)
        release=max(entry+MIN_RELEASE-MIN_APPROACH, speed*EXIT_SECONDS-length)
        if space>(release if held else entry):
            return None
        overlap=clamp(-space/length)
        approach=clamp(space/entry)
        tail=clamp((space-entry)/(release-entry))
        # Bring the bottom glow up without blowing out the side at overlap.
        strength=.72-.26*smoothstep(approach)-.31*smoothstep(tail)+.28*smoothstep(overlap)
        turn=smoothstep((abs(x)-.08)/2.15)
        path=turn*(1.14-.36*approach+.48*overlap)
    else:
        if back<=-2.3:
            return None
        overlap=(back+2.3)/(back+2.3-y)
        # No climb towards the upper screen once the opponent pulls ahead.
        # Half a car left alongside gives one quarter of peak intensity.
        path=1.62
        strength=smoothstep(overlap)**2
    return Signal(slot,math.copysign(path,x),gap,strength*lateral)


class Clearance:
    """Remember the warned side for each opponent until the wider exit gate."""
    def __init__(self):
        self.last=None
        self.cars={}

    def begin(self,now):
        old=self.cars if self.last is not None and 0<=now-self.last<=.22 else {}
        self.last=now
        self.cars={}
        return old


def scan(h,info,car,v,clearance=None):
    """Check all classes. Reject stale, unpaired or vertically separate cars."""
    # Qualifying can report cars which are invisible to the local driver.
    # None disables the effect immediately, without the usual fade-out.
    if 5<=info.mSession<=8:
        if clearance is not None:
            clearance.last=None
            clearance.cars.clear()
        return None
    previous=clearance.begin(v.mElapsedTime) if clearance is not None else {}
    if (info.mGamePhase not in (5,6) or car.mInPits or car.mFinishStatus
            or car.mInGarageStall or not info.mNumVehicles):
        return (None,None,None)
    p=v.mPos
    px,py,pz=p.x,p.y,p.z
    forward=v.mOri[2]
    if math.hypot(forward.x,forward.z)<.5:
        return (None,None,None)
    yaw=math.atan2(forward.x,forward.z)
    cos,sin=math.cos(yaw-math.pi),math.sin(yaw-math.pi)
    sides=[None,None,None]  # strongest on left, right and directly behind
    own_speed=track_speed(v)
    for n in range(min(info.mNumVehicles,104)):
        other=h.lmuScorVeh(n)
        slot=other.mID
        if (slot==car.mID or other.mInGarageStall or other.mInPits
                or other.mFinishStatus in (2,3) or other.mControl<0):
            continue
        try:
            t=h.lmuTeleVeh(n)
        except IndexError:
            continue
        if t.mID!=slot or abs(t.mElapsedTime-v.mElapsedTime)>.35:
            continue
        pos=t.mPos
        dx,dy=pos.x-px,pz-pos.z
        if dx*dx+dy*dy>1600 or not abs(pos.y-py)<2.4:
            continue
        axis=t.mOri[2]
        if math.hypot(axis.x,axis.z)<.5:
            continue
        x,y=cos*dx-sin*dy,cos*dy+sin*dx
        angle=math.atan2(axis.x,axis.z)-yaw
        if not all(map(math.isfinite,(x,y,angle))):
            continue
        held=slot in previous
        if y<0 and abs(x)<.85:
            # Once a passing car merges ahead, keep fading it on the
            # original side. Do not sweep back across the bottom.
            if not held or previous[slot]==2:
                continue
            x=-.85 if previous[slot]==0 else .85
        side=2 if abs(x)<1.30 else int(x>0)
        if y<0:
            side=int(x>0)
        speed=(track_speed(t) or own_speed) if y>=0 else own_speed
        cue=nearby(slot,x,y,angle,speed,held)
        if cue is None:
            continue
        if clearance is not None:
            clearance.cars[slot]=side
        if sides[side] is None or cue.strength>sides[side].strength:
            sides[side]=cue
    return tuple(sides)


class EdgeState:
    """Smooth a single car along the perimeter, including across corners."""
    def __init__(self):
        self.last=None
        self.brightness=self.envelope=0.
        self.path=self.size=0.
        self.slot=None

    def step(self, signal, now):
        dt=.016 if self.last is None else max(0.,min(.1,now-self.last))
        self.last=now
        goal=0.
        if signal:
            if self.slot!=signal.slot:
                self.slot=signal.slot
                self.path=signal.path
            # Interpolate the arc, not screen XY. A sudden lane change
            # travels round the rim rather than cutting through the road.
            shift=(signal.path-self.path)*(1-math.exp(-dt/.052))
            self.path+=max(-dt*9,min(dt*9,shift))
            goal=signal.strength
            size=(.65+.35*clamp(1-signal.gap/3.4))*goal
            self.size+=(size-self.size)*(1-math.exp(-dt/.085))
        # Two cascaded low-pass stages integrated over the actual frame
        # interval. Ease in and out without any periodic brightness pulse.
        k=dt/(.034 if signal else .045)
        decay=math.exp(-k)
        self.brightness=goal+((self.brightness-goal)+k*(self.envelope-goal))*decay
        self.envelope=goal+(self.envelope-goal)*decay

    def opacity(self):
        return self.brightness
