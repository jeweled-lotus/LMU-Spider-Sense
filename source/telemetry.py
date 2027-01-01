# LMU Mono HUD, 2026-12-27. GPL-3.0-or-later. Uses TinyPedal 2.54.0 LMU adapter.
from dataclasses import dataclass
from classboard import Board, sample_board, read_board, LapFlashes
from damage import DamageFeed, Benchmarks
from proximity import Clearance, scan
from stint import reach, Reach, RangeNotice
from grid import GridPlan, before_green, garage_player, garage_race, projected_laps, usable_pace
from statistics import median
from collections import deque
import math
from tinypedal.adapter import lmu_reader as api
from tinypedal.calculation import end_timer_laps_remain
from lap_delta import LapDelta


def unit(x):
    return min(1.0, max(0.0, x)) if math.isfinite(x) else 0.0


@dataclass
class Frame:
    track_limits: tuple | None = None
    finish_range: Reach = Reach()
    range_light: str = ""
    range_message: str = ""
    session: str = "Practice"
    total: float = 2700
    remain: float = 1902
    elapsed: float = 798
    maxlaps: int = 0
    lap: int = 7  # completed laps
    # Float for a clock-based projection, integer for a known lap count.
    finish_lap: int | float | None = 25.1
    current: float = 79.482
    last: float = 109.724
    best: float = 109.306
    delta: float | None = -0.238
    sector: int = 2
    splits: tuple = (34.167, 32.458, 12.857)
    gear: int = 4
    speed: float = 176
    rpm: int = 6310
    shift_flash: bool = False
    limit: int = 8000
    fuel: float = 92.4
    tank: float = 120.0
    energy: float = 0.742
    fuel_laps: float | None = 20.4
    energy_laps: float | None = 18.7
    fuel_full: float | None = 26.5
    energy_full: float | None = 25.2
    temperature: tuple = (92, 88, 91, 89)
    wheels: tuple = (0, 0, 0, 0)
    suspension: tuple = (0.0, 0.0, 0.0, 0.0)
    body: tuple = (0,) * 8
    wing_detached: bool = False
    overheating: bool = False
    stalled: bool = False
    motor: int = 0
    battery: float | None = None
    split_mark: tuple = ("purple", "green", "white")
    last_mark: str = "white"
    best_mark: str = "white"
    wear: tuple = (0.963, 0.972, 0.958, 0.963)
    lights: bool = False
    limiter: bool = False
    penalties: tuple = ()
    traffic: tuple | None = None
    warnings: tuple = ()
    retired: tuple | None = None
    field_record: tuple[str | None,float] | None = None
    sides: tuple | None = (None,None,None)
    tc: bool = False
    abs: bool = False
    gas: float = 0.83
    brake: float = 0.0
    steering_angle: float = 0.0
    # Each point retains the corresponding ABS and TC intervention bits.
    history: tuple = ()
    board: Board = Board()


def example():
    # Representative inputs used by preview only, in seconds relative to now.
    points = [
        (0, 0.86, 0),
        (0.43, 1, 0),
        (1.27, 1, 0),
        (1.43, 0.77, 0),
        (1.61, 0.04, 0),
        (1.69, 0, 0.13),
        (1.85, 0, 0.91),
        (2.04, 0, 0.96),
        (2.4, 0, 0.78),
        (2.6, 0, 0.75),
        (2.94, 0, 0.48),
        (3.22, 0, 0.37),
        (3.62, 0, 0.11),
        (3.96, 0, 0),
        (4.12, 0.06, 0),
        (4.52, 0.34, 0),
        (4.75, 0.37, 0),
        (5.04, 0.58, 0),
        (5.26, 0.52, 0),
        (5.67, 0.77, 0),
        (6, 0.83, 0),
    ]
    history = []
    for a, b in zip(points, points[1:]):
        n = round((b[0] - a[0]) * 40)
        for j in range(n):
            t = j / n
            f = t * t * (3 - 2 * t)
            history.append((a[0] + (b[0] - a[0]) * t - 6, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f))
    return Frame(
        board=sample_board(),
        track_limits=(1.25,5.),
        history=tuple((t,g,b,-4.12<=t<=-3.77 or -3.52<=t<=-3.42,
                       -1.01<=t<=-.74 or -.23<=t<=0) for t,g,b in history + [(0,0.83,0)]),
        steering_angle=-18,
        tc=True,
        body=(1, 0, 0, 0, 0, 0, 0, 0),
        suspension=(0.07, 0.0, 0.0, 0.0),
        wear=(0.929, 0.952, 0.918, 0.939),
    )


class Consumption:
    """Use only complete laps without stops. Record fuel and NRG independently."""

    def __init__(self):
        self.anchor = None
        self.previous = None
        self.costs = [deque(maxlen=3), deque(maxlen=3)]

    def capacity(self, fuel_max):
        return tuple(
            n * len(q) / sum(q) if q and n > 0 else None for q, n in zip(self.costs, (fuel_max, 1.0))
        )

    def update(self, lap, levels, pit):
        prev = self.previous
        self.previous = lap, *levels
        if (
            pit
            or prev is None
            or lap < prev[0]
            or lap > prev[0] + 1
            or levels[0] > prev[1] + 0.2
            or levels[1] > prev[2] + 0.005
        ):
            self.anchor = None
        elif lap > prev[0]:
            if self.anchor is not None:
                for i in range(2):
                    used = self.anchor[i] - levels[i]
                    if levels[i] >= 0 and used > (0.05, 0.0005)[i]:
                        self.costs[i].append(used)
            self.anchor = levels
        return tuple(n * len(q) / sum(q) if q and n >= 0 else None for q, n in zip(self.costs, levels))


def lap_pace(last, best, typical):
    """Ignore obvious in/out laps and fall back to the simulator's estimated pace."""
    reference = best if 0 < best < 6000 else typical
    if 0 < last < 6000 and (not 0 < reference < 6000 or .80*reference <= last <= 1.15*reference):
        return last
    return reference if 0 < reference < 6000 else 0.0


def lap_fraction(car, length):
    if 0 < car.mTimeIntoLap <= car.mEstimatedLapTime < 6000:
        return car.mTimeIntoLap / car.mEstimatedLapTime
    return unit(car.mLapDist / length) if length > 0 else 0.0


def session_laps(done, fraction, pace, remaining, limit, timed, leader=None, finished=False):
    """Completed laps and personal distance projected at the finish horizon."""
    done = max(0, done)
    if finished:
        return done, done
    if not timed:
        return done, limit or None
    horizon = max(0, remaining)
    if leader is not None:
        lead_progress, lead_pace, lead_done = leader
        if lead_done:
            horizon = 0
        elif lead_pace > 0 and horizon > 0:
            # The overall leader takes the flag on crossing the line at/after time zero.
            at_zero = end_timer_laps_remain(lead_progress, lead_pace, horizon)
            horizon += (math.ceil(at_zero-1e-9) - at_zero) * lead_pace
        elif lead_pace > 0 and 0 < lead_progress < 1:
            horizon = (1-lead_progress)*lead_pace
    if horizon <= 0:
        # Time or the leader's race has ended. The next crossing is the finish.
        return done, min(done+1, limit) if limit else done+1
    if not pace:
        return done, limit or None
    # Only the leader's flag time needs an integer crossing. Preserve the
    # player's fractional distance, even when already on the final lap.
    projected = done + end_timer_laps_remain(fraction, pace, horizon)
    if limit and projected >= limit:
        return done, limit
    return done, projected


class LapCounter:
    """Do not flip the total back and forth at lap boundaries."""
    def __init__(self):
        self.total = self.candidate = None
        self.since = self.next_leader = 0
        self.leader_index = None

    def leader(self, now, h, info):
        if now >= self.next_leader:
            self.next_leader = now + 1
            self.leader_index = next((n for n in range(min(info.mNumVehicles,104))
                                      if h.lmuScorVeh(n).mPlace == 1), None)
        if self.leader_index is None or self.leader_index >= info.mNumVehicles:
            return None
        v = h.lmuScorVeh(self.leader_index)
        if v.mPlace != 1 or v.mIsPlayer:
            return None
        return (lap_fraction(v, info.mLapDist),
                lap_pace(v.mLastLapTime, v.mBestLapTime, v.mEstimatedLapTime),
                v.mFinishStatus == 1)

    @staticmethod
    def projection(h,info,car,limit,best,grid):
        # Formation progress, pre-start ET and provisional lap numbers do
        # not count. The race clock runs for the full scheduled duration.
        limits, qualifying = grid or (None, None)
        duration = limits[0] if limits else info.mEndET
        if limits:
            limit = limits[1]
        elif limit == 1 and 0 < duration < 3600000:
            # A provisional one-lap cap is not a confirmed timed race limit.
            limit = 0
        pace = next((p for p in (qualifying, best, car.mEstimatedLapTime)
                     if usable_pace(p, info.mLapDist)), None)
        if not pace and h is not None:
            group = (h.lmuScorVeh(n) for n in range(min(info.mNumVehicles, 104)))
            peers = [c.mEstimatedLapTime for c in group if c.mVehicleClass==car.mVehicleClass
                     and usable_pace(c.mEstimatedLapTime, info.mLapDist)]
            if peers:
                pace = median(peers)
        return projected_laps(duration,limit,pace)

    def update(self, now, h, info, car, completed, remain, limit, last, best, grid=None):
        timed = 0 < info.mEndET < 3600000
        if before_green(info):
            target = self.projection(h,info,car,limit,best,grid)
            self.total = self.candidate = target
            self.since = now
            return 0, target
        if (info.mSession >= 10 and info.mGamePhase in (5,6) and completed <= 0
                and remain <= 0 and car.mFinishStatus != 1 and not limit):
            # The phase may flip to green before the race clock is published.
            return 0, self.total
        leader = None
        if timed and info.mSession >= 10 and car.mPlace > 1:
            leader = self.leader(now, h, info)
        progress = lap_fraction(car, info.mLapDist)
        if completed > car.mTotalLaps and progress > .9:
            progress = 0.0  # telemetry crossed the line before scoring caught up
        done, target = session_laps(completed, progress,
            lap_pace(last, best, car.mEstimatedLapTime), remain, limit, timed, leader,
            car.mFinishStatus == 1)
        # Debounce the displayed tenth rather than a continuously changing
        # float. A timed estimate of 5.3 must stay 5.3 after crossing lap 5.
        if isinstance(target, float):
            target = math.floor(target*10 + .5 + 1e-9)/10
        if self.candidate != target:
            self.candidate, self.since = target, now
        if (self.total is None or not isinstance(target, float) or remain <= 0
            or self.total <= done or now-self.since >= 1.5
            or (limit and self.total > limit)):
            self.total = target
        return done, self.total


def range_left(actual, level, cost):
    if level < 0:
        return None
    if actual is not None:
        return actual
    return level / cost if cost and cost > 0 else None


def driving(info, car, active, paused, advancing):
    return bool(
        active
        and not paused
        and advancing
        and info.mInRealtime
        and info.mGamePhase not in (7, 9)
        and car.mIsPlayer
        and (car.mControl == 0 or (car.mControl == 1 and before_green(info)))
        and not car.mInGarageStall
    )


def sector_times(car, sec, clock):
    a, b = car.mCurSector1, car.mCurSector2
    if sec == 0:
        return (clock, 0, 0)
    if sec == 1:
        return (max(0, a), clock - a if 0 < a < clock else 0, 0)
    return (max(0, a), b - a if 0 < a < b else 0, clock - b if 0 < b < clock else 0)


class ShiftCue:
    """TinyPedal 2.54 rpm_led defaults, as fractions of LMU mEngineMaxRPM."""
    SAFE = .88
    REDLINE = .92
    CRITICAL = .96

    def __init__(self):
        self.gear = 0
        self.start = 0.

    def update(self,now,rpm,limit,gear,maximum,limiter):
        if not (0 < gear < maximum and not limiter and limit > 0 and rpm >= self.CRITICAL*limit):
            self.gear=0
            return False
        if gear != self.gear or now < self.start:
            self.gear=gear
            self.start=now
        return (now-self.start) % .4 < .16


def track_limits(scoring, vehicle):
    # Read the live counter directly. Zero is valid after serving a penalty.
    step = getattr(scoring, "mTrackLimitsStepsPerPoint", 0)
    limit = getattr(scoring, "mTrackLimitsStepsPerPenalty", 0)
    current = getattr(vehicle, "mTrackLimitsSteps", -1)
    if step > 0 and limit > 0 and current >= 0:
        return current / step, limit / step
    return None


class Reader:
    sense = trace = mirror = badge = True
    def __init__(self, penalty_cache=None):
        self.h = api.LMUInfo()
        if penalty_cache is not None:
            self.h.set_penalty_cache(penalty_cache)
        for cls in (
            api.Engine,
            api.Session,
            api.State,
            api.Vehicle,
            api.Lap,
            api.Inputs,
            api.Switch,
            api.Timing,
            api.Tyre,
        ):
            setattr(self, cls.__name__.lower(), cls(self.h, None))
        self.history = deque(maxlen=500)
        self.clock = None
        self.changed = None
        self.session_id = None
        self.costs = Consumption()
        self.ref = LapDelta()
        self.shift = ShiftCue()
        self.last_elapsed = 0.0
        self.bench = Benchmarks()
        self.counter = LapCounter()
        self.damage = DamageFeed()
        self.grid = GridPlan()
        self.setup_laps = None
        self.on_track = False
        self.grid_total = None
        self.notice = RangeNotice()
        self.range_key = self.consumption_key = None
        self.prior_rates = (None,None)
        self.allow_notice = True
        self.show_board = False
        self.board = Board()
        self.clearance = Clearance()
        self.next_board = 0
        self.flashes = LapFlashes()
        self.h.start()

    def close(self):
        self.damage.close()
        self.h.stop()

    def drive_data(self,now,et,v):
        if not self.trace and not self.mirror:
            return {}
        limiter=bool(self.switch.speed_limiter() or v.mSpeedLimiterActive)
        if not self.trace:
            return dict(limiter=limiter)
        a, b = unit(self.inputs.throttle_raw()), unit(self.inputs.brake_raw())
        if not self.history or et > self.history[-1][0]:
            self.history.append((et, a, b, bool(self.switch.abs_active()), bool(self.switch.tc_active())))
        while self.history and self.history[0][0] < et - 6:
            self.history.popleft()
        angle = v.mFilteredSteering
        span = v.mPhysicalSteeringWheelRange
        if not 10 <= span <= 2160:
            span = 360
        steering_angle = max(-1,min(1,angle))*span*.5 if math.isfinite(angle) else 0
        gear,rpm,limit=self.engine.gear(),self.engine.rpm(),self.engine.rpm_max()
        return dict(limiter=limiter,
            gear=gear,
            speed=self.vehicle.speed() * 3.6,
            rpm=rpm,
            limit=limit,
            shift_flash=self.shift.update(now,rpm,limit,gear,self.engine.gear_max(),limiter),
            tc=self.switch.tc_active(),
            abs=self.switch.abs_active(),
            gas=a,
            brake=b,
            steering_angle=steering_angle,
            history=tuple((t-et,x,y,abs_on,tc_on) for t,x,y,abs_on,tc_on in self.history),
        )

    def sample(self, now):
        h = self.h
        i, s, v = h.lmuScorInfo, h.lmuScorVeh(), h.lmuTeleVeh()
        # Only the setup projection may use a scoring row before telemetry sync.
        # Never substitute it for the paired live data used by the driving HUD.
        player = garage_player(h,i,s) if self.badge else s
        in_setup = self.badge and garage_race(i,player)
        if self.mirror or in_setup:
            grid = self.grid.sample(now,self.damage.worker,i,player)
        else:
            # A second event can use the same car and track with a new duration.
            if self.grid.key is not None:
                self.grid = GridPlan()
            grid = None
        self.setup_laps = None
        if in_setup and grid and grid[0]:
            # Menu mEndET may be a five-second placeholder. Wait for the
            # event duration or lap cap confirmed by LMU for this circuit.
            target = self.counter.projection(h,i,player,0,player.mBestLapTime,grid)
            if target and target>0:
                self.setup_laps = target
        et = self.timing.elapsed()
        if self.clock is None or et < self.clock or et - self.clock > 1:
            self.changed = None
            self.history.clear()
        elif et > self.clock:
            self.changed = now
        self.clock = et
        cost_key=(i.mTrackName,round(i.mLapDist,1),v.mVehicleModel,s.mVehicleClass) if self.mirror else None
        self.on_track = v.mID == s.mID and driving(
            i,
            s,
            self.state.active(),
            self.state.paused(),
            self.changed is not None and now - self.changed < 0.42,
        )
        if not self.on_track:
            self.history.clear()
            self.shift.gear=0
            if self.mirror and v.mID==s.mID and s.mIsPlayer and i.mLapDist>0 and v.mVehicleModel:
                if cost_key!=self.consumption_key:
                    self.damage.reset()
                    self.prior_rates=(None,None)
                    self.consumption_key=cost_key
                self.damage.prepare(now)
                self.prior_rates=tuple(new or old for new,old in zip(self.damage.rates,self.prior_rates))
            return None
        if not self.mirror:
            if not (self.sense or self.trace):
                return None
            sid=(i.mSession,i.mTrackName,s.mID)
            if self.session_id!=sid:
                self.history.clear()
                self.clearance=Clearance()
                self.shift=ShiftCue()
                self.session_id=sid
            return Frame(**self.drive_data(now,et,v),
                         sides=scan(h,i,s,v,self.clearance) if self.sense else None)
        # Preserve a usable practice/qualifying rate while the garage feed
        # loads on the grid. Never carry it to a different circuit or model.
        if cost_key!=self.consumption_key:
            self.prior_rates=(None,None)
            self.consumption_key=cost_key
        race_key=(cost_key,i.mSession,s.mID)
        if self.range_key!=race_key or (self.session.elapsed()<self.last_elapsed-1 and before_green(i)):
            self.notice=RangeNotice()
            self.range_key=race_key
        sid = (i.mSession, i.mTrackName, i.mEndET, v.mVehicleModel, s.mID)
        if sid != self.session_id or self.session.elapsed() < self.last_elapsed - 1:
            self.costs = Consumption()
            self.ref = LapDelta()
            self.shift = ShiftCue()
            self.bench = Benchmarks()
            self.counter = LapCounter()
            self.damage.reset()
            self.session_id = sid
            self.next_board = 0
            self.flashes = LapFlashes()
            self.board = Board()
            self.clearance = Clearance()
            self.history.clear()
        self.last_elapsed = self.session.elapsed()
        lap = self.lap.completed()
        fuel = self.engine.fuel()
        energy = self.engine.virtual_energy()
        if not (0 <= energy <= 1.01):
            energy = -1
        fl, el = self.costs.update(lap, (fuel, energy), s.mInPits)
        suspension = self.damage.sample(now)
        rates=tuple(garage or old for garage,old in zip(self.damage.rates,self.prior_rates))
        self.prior_rates=tuple(sum(q)/len(q) if q else r for q,r in zip(self.costs.costs,rates))
        fl = range_left(fl, fuel, rates[0])
        el = range_left(el, energy, rates[1])
        sec = self.lap.sector_index()
        current = self.timing.current_laptime() if v.mLapStartET > 0 else 0
        best = self.timing.best_laptime()
        last = self.timing.last_laptime()
        delta = self.ref.compare(
            et,
            current,
            v.mLapStartET,
            self.lap.distance(),
            self.lap.track_length(),
            self.vehicle.speed(),
            last,
            best,
            s.mInPits,
            v.mDeltaBest,
            invalid=v.mLapInvalidated,
        )
        stalled = self.switch.ignition() == 1 and self.vehicle.speed() > 3
        maximum = self.lap.maximum()
        maximum = maximum if 0 < maximum <= 999999 else 0
        remain = self.session.remaining()
        total = i.mEndET
        if grid is not None:
            if grid[0]:
                total, maximum = grid[0]
            remain = total if 1 < total < 3600000 else 0
        if grid is None and self.grid_total is not None:
            prior, forecast = self.grid_total
            if (i.mGamePhase in (5,6) and lap <= 0 and remain <= 0 and
                    prior == (i.mSession, i.mTrackName, v.mVehicleModel, s.mID)):
                self.counter.total = forecast
            else:
                self.grid_total = None
        completed_laps, finish_lap = self.counter.update(now, h, i, s, lap, remain, maximum, last, best, grid)
        if grid is not None:
            self.grid_total = ((i.mSession, i.mTrackName, v.mVehicleModel, s.mID), finish_lap)
        tank = self.engine.tank_capacity()
        full, full_energy = self.costs.capacity(tank)
        full = range_left(full,tank,rates[0]) if tank>0 else None
        full_energy = range_left(full_energy,1.,rates[1])
        estimate=Reach()
        light=""
        if i.mSession>=10 and 0<=i.mGamePhase<=6 and not s.mFinishStatus:
            progress=0. if grid is not None else lap_fraction(s,i.mLapDist)
            if completed_laps>s.mTotalLaps and progress>.9:
                progress=0.
            # LMP2/3 do not use a virtual energy allocation. Do not
            # mistake an absent GT3/Hypercar VE rate for unlimited range.
            cls=s.mVehicleClass.upper()
            has_ve=(b"GT3" in cls or b"HYPER" in cls or
                    (not cls.startswith((b"LMP2",b"LMP3")) and (energy>0 or full_energy is not None)))
            estimate=reach(finish_lap,completed_laps,progress,(full,full_energy),(fl,el),
                           has_ve,self.damage.targets,(fuel,energy),tank,s.mPitState,
                           lap_cap=maximum if maximum>1 else 0)
            # Use the same debounced shortfall as the gauges, until green.
            light,_=self.notice.update(now,estimate,prestart=False,visible=self.allow_notice)
        prev = None
        if sec == 0 and 0 < current < 5 and 0 < s.mLastSector1 < s.mLastSector2 < last:
            prev = (s.mLastSector1, s.mLastSector2 - s.mLastSector1, last - s.mLastSector2)
        marks, last_mark, best_mark = self.bench.read(h, i, s, now, sec, prev)
        skin = self.tyre.surface_temperature_avg()
        temps = self.tyre.carcass_temperature()
        inner = self.tyre.inner_temperature_avg()
        temperatures = tuple(next((v for v in row if 0 < v < 300), None)
                             for row in zip(skin, temps, inner))
        body = self.vehicle.damage_severity()
        body = (*body[:6], v.mDentSeverity[4], body[7])
        if self.show_board and now>=self.next_board:
            self.next_board=now+.2
            try:
                self.board=read_board(h,self.session.session_type()==4,self.flashes,now)
            except (IndexError,ValueError,OverflowError):
                self.board=Board()
        return Frame(
            board=self.board,
            track_limits=track_limits(i,v),
            session=("Test", "Practice", "Qualifying", "Warmup", "Race", "Time trial")[self.session.session_type()],
            total=total,
            remain=remain,
            finish_lap=finish_lap,
            elapsed=self.session.elapsed(),
            maxlaps=maximum,
            lap=completed_laps,
            current=current,
            last=last,
            best=best,
            delta=delta,
            sector=sec,
            splits=prev or sector_times(s, sec, current),
            fuel=fuel,
            tank=tank,
            energy=energy,
            fuel_laps=fl,
            energy_laps=el,
            fuel_full=full,
            energy_full=full_energy if energy >= 0 else None,
            wheels=tuple(2 if w.mDetached else 1 if w.mFlat else 0 for w in v.mWheels),
            suspension=suspension,
            # TinyPedal uses severity 3 at the rear for a detached wing.
            # Preserve the actual rear dent independently of that flag.
            body=body,
            wing_detached=bool(v.mDetached),
            overheating=bool(v.mOverheating),
            stalled=stalled,
            motor=v.mElectricBoostMotorState,
            battery=(v.mBatteryChargeFraction if v.mElectricBoostMotorState in (1,2,3)
                     and 0<=v.mBatteryChargeFraction<=1 else None),
            split_mark=marks,
            last_mark=last_mark,
            best_mark=best_mark,
            temperature=temperatures,
            wear=self.tyre.wear(),
            lights=self.switch.headlights(),
            **self.drive_data(now,et,v),
            finish_range=estimate, range_light=light,
            range_message=light if before_green(i) else "",
            sides=scan(h,i,s,v,self.clearance) if self.sense else None,
        )
