# GPL-3.0-or-later. Integration check using the original LMU structures in process memory.
from unittest.mock import patch
from types import SimpleNamespace
from pyLMUSharedMemory import lmu_data as l
from telemetry import Reader, api

i = l.LMUScoringInfo()
v = l.LMUVehicleTelemetry()
s = l.LMUVehicleScoring()
s.mIsPlayer = True
i.mInRealtime = True
i.mGamePhase = 5
i.mLapDist = 5000
i.mSession = 1
i.mEndET = 2700
s.mSector = 1
v.mEngineRPM = 6341
v.mGear = 4
v.mMaxGears = 6
v.mEngineMaxRPM = 8000
v.mLocalVel.z = -50
v.mFuel = 65.5
v.mFuelCapacity = 100
v.mVirtualEnergy = 0.75
v.mLapStartET = 75
v.mLapNumber = 1
s.mTotalLaps = 1
s.mBestLapTime = 105.3
s.mLastLapTime = 105.7
v.mDeltaBest = -0.25
h = SimpleNamespace(
    lmuScorInfo=i,
    lmuTeleVeh=lambda index=None: v,
    lmuScorVeh=lambda index=None: s,
    isActive=True,
    isPaused=False,
    lmuGeneric=l.LMUGeneric(),
    lmuLastLapTime=lambda index=None: 105.7,
    start=lambda: None,
    stop=lambda: None,
)
with patch("damage.garage",return_value=(None,None)), patch.object(api, "LMUInfo", return_value=h), patch("damage.service_data", return_value=((0.1, 0, 0, 0),(None,None))):
    r = Reader()
    for k in range(321):
        t = k / 40
        v.mElapsedTime = i.mCurrentET = 75 + t
        s.mLapDist = 50 * t
        v.mUnfilteredThrottle = min(1, t / 4)
        v.mUnfilteredBrake = max(0, 1 - t / 4)
        v.mABSActive = 96<=k<108
        v.mTCActive = k==303
        v.mFilteredSteering = -.25
        v.mPhysicalSteeringWheelRange = 540
        f = r.sample(t)
    assert not f.shift_flash
    v.mEngineRPM=7680
    assert r.sample(t+.01).shift_flash
    v.mSpeedLimiterActive=True
    assert not r.sample(t+.02).shift_flash
    v.mSpeedLimiterActive=False
    v.mEngineRPM=6341
    assert sum(pt[3] for pt in f.history)==12
    assert sum(pt[4] for pt in f.history)==1
    assert abs(next(pt[0] for pt in f.history if pt[4]) + .425)<.001
    assert not f.abs and not f.tc
    assert abs(f.steering_angle+67.5)<.001
    assert f is not None and f.lap == 1 and f.current == 8 and f.delta == -0.25
    assert f.finish_lap == 25.8
    assert f.gas == 1 and f.brake == 0 and f.speed == 180 and f.rpm == 6341
    assert f.gear == 4 and f.energy == 0.75 and f.fuel == 65.5 and f.tank == 100 and f.remain == 2617
    with patch.object(api,"LMUInfo",return_value=h):
        lean=Reader()
        lean.mirror=lean.badge=False
        with patch.object(lean.grid,"sample",side_effect=AssertionError), \
             patch.object(lean.damage,"sample",side_effect=AssertionError), \
             patch.object(lean.damage,"prepare",side_effect=AssertionError), \
             patch("telemetry.scan",return_value=(None,None,None)) as sense:
            original_et=v.mElapsedTime
            lean.sample(t)
            v.mElapsedTime+=.01
            live=lean.sample(t+.01)
            assert live.speed==180 and live.gear==4 and live.gas==1 and len(live.history)==1
            lean.trace=False
            v.mElapsedTime+=.01
            assert lean.sample(t+.02).sides and len(lean.history)==1 and sense.call_count==2
            lean.trace=True
            lean.sense=False
            assert lean.sample(t+.03).sides is None and sense.call_count==2
            v.mElapsedTime=original_et
        lean.close()
        print("PASS mirror off bypasses grid, setup, damage and timing, independent traces and proximity")
    assert len(f.history) == 241 and f.history[0][0] == -6 and f.history[-1][0] == 0
    assert r.sample(t + 0.5) is None
    for field, obj, bad, good in [
        ("mInRealtime", i, False, True),
        ("mInGarageStall", s, True, False),
        ("mGamePhase", i, 9, 5),
        ("mControl", s, 1, 0),
    ]:
        setattr(obj, field, bad)
        t += 1
        v.mElapsedTime += 0.1
        assert r.sample(t) is None
        setattr(obj, field, good)
        v.mElapsedTime += 0.1
        assert r.sample(t + 0.1) is not None
    v.mWheels[0].mFlat = True
    v.mWheels[3].mDetached = True
    v.mWheels[2].mTireCarcassTemperature = 273.15 + 83
    v.mDentSeverity[1] = 2
    f = r.sample(t + 0.2)
    assert f.wheels == (1, 0, 0, 2) and f.body[0] == 2 and round(f.temperature[2]) == 83
    for j,tire in enumerate(v.mWheels):
        for k in range(3):
            tire.mTemperature[k]=273.15+60+j*8+k
    f=r.sample(t+.21)
    assert tuple(round(x) for x in f.temperature)==(61,69,77,85)
    assert f.wheels == (1, 0, 0, 2) and f.body[0]==2
    v.mDentSeverity[4]=2
    v.mHeadlights=True
    v.mSpeedLimiterActive=True
    v.mElectricBoostMotorState=3
    v.mBatteryChargeFraction=.62
    v.mOverheating=True
    with patch.object(r.damage,"sample",return_value=(.1,.01,None,0)):
        f=r.sample(t+.22)
    assert f.body[6]==2 and not f.wing_detached and f.overheating
    assert f.suspension==(.1,.01,None,0) and not f.warnings
    assert not f.wing_detached and f.wheels[3]==2
    assert f.lights and f.limiter and f.motor==3 and f.battery==.62
    v.mDetached=True
    v.mDentSeverity[4]=0
    v.mElectricBoostMotorState=0
    v.mEngineRPM=0
    v.mIgnitionStarter=1
    f=r.sample(t+.23)
    assert f.wing_detached and not f.warnings
    assert f.body[6]==0 and f.wing_detached and f.stalled and f.battery is None
    v.mElapsedTime += 7
    assert r.sample(t+7.21) is None
    v.mElapsedTime += .025
    g=r.sample(t+7.235)
    assert not any(row[3] or row[4] for row in g.history)
    # Real Reader resets its counters when mEndET changes on the green flag.
    i.mSession=10
    i.mEndET=1
    i.mGamePhase=9
    i.mInRealtime=False
    s.mTotalLaps=0
    s.mBestLapTime=-1
    s.mEstimatedLapTime=112.802
    with patch.object(r.grid,"sample",return_value=(None,None)):
        assert r.sample(t+7.24) is None and r.setup_laps is None
    with patch.object(r.grid,"sample",return_value=((600,0),None)):
        assert r.sample(t+7.25) is None and r.setup_laps==5.3
    i.mGamePhase=2
    i.mInRealtime=True
    i.mMaxLaps=1
    s.mTotalLaps=0
    v.mLapNumber=1
    s.mBestLapTime=-1
    s.mEstimatedLapTime=111.64
    s.mControl=1
    with patch.object(r.grid,"sample",return_value=((900,0),111.5983)):
        v.mElapsedTime += .025
        grid=r.sample(t+7.26)
        assert (grid.lap,grid.finish_lap,grid.remain)==(0,8.1,900) and r.setup_laps is None
    i.mGamePhase=5
    s.mControl=0
    v.mLapNumber=0
    i.mMaxLaps=2147483647
    i.mEndET=0
    v.mElapsedTime += .025
    green=r.sample(t+7.285)
    assert (green.lap,green.finish_lap)==(0,8.1)
    i.mEndET=i.mCurrentET+899
    s.mLapDist=20
    s.mLastLapTime=-1
    v.mElapsedTime += .025
    started=r.sample(t+7.31)
    assert started.lap==0 and started.remain==899 and started.finish_lap>7
    print("PASS native grid, simulator control, green clock lag, session reset and running race")
    # A short race needs ceil(5.4) = 6 laps even though 4.2 is above the
    # legacy two-lap low-fuel threshold. Exercise the full scoring path.
    i.mGamePhase=3
    i.mEndET=600
    s.mVehicleClass=b"GT3"
    s.mControl=1
    s.mFinishStatus=0
    v.mFuel=12.6
    v.mVirtualEnergy=.36
    v.mFuelCapacity=100
    def rate_sample(now):
        r.damage.rates=(3.,.04)
        return (0.,)*4
    with patch.object(r.grid,"sample",return_value=((600,0),111.1)),patch.object(r.damage,"sample",rate_sample):
        for step in range(51):
            v.mElapsedTime+=.025
            frame=r.sample(t+8+step*.025)
        assert frame.finish_lap==5.4 and abs(frame.fuel_laps-4.2)<.001
        assert frame.range_light==frame.range_message=="fuel" and not frame.warnings
        assert abs(frame.finish_range.deficit-1.8)<.001
        i.mGamePhase=4
        v.mElapsedTime+=.025
        assert r.sample(t+9.28).range_message=="fuel"
    print("PASS grid 5.4 vs loaded fuel 4.2 with 9 laps VE, shared lamp and shortfall of 1.8 laps")
    i.mGamePhase=5
    i.mEndET=i.mCurrentET+599
    i.mMaxLaps=2147483647
    s.mControl=0
    with patch.object(r.damage,"sample",rate_sample):
        v.mElapsedTime+=.025
        assert not r.sample(t+9.29).range_message
    v.mFuel=2
    v.mVirtualEnergy=.03
    with patch.object(r.damage,"sample",rate_sample):
        for step in range(60):
            v.mElapsedTime+=.025
            frame=r.sample(t+9.3+step*.025)
            assert not frame.range_message and not set(("Low fuel","Low energy")).intersection(frame.warnings)
        assert frame.range_light=="both",frame.finish_range
    i.mGamePhase=3
    i.mEndET=4200
    s.mControl=1
    with patch.object(r.grid,"sample",return_value=((4200,0),111.1)),patch.object(r.damage,"sample",rate_sample):
        for step in range(51):
            v.mElapsedTime+=.025
            frame=r.sample(t+11+step*.025)
        assert r.notice.long and not frame.range_light and not frame.range_message
        assert not set(("Low fuel","Low energy")).intersection(frame.warnings)
    print("PASS shortfall through countdown, icons only at green, long-race silence")
    r.close()
    print(
        "PASS native structures, 321 frames, 6s unfiltered traces, time, speed, session, stale/menu/garage/pause/AI, resume"
    )

from telemetry import ShiftCue
cue=ShiftCue()
for gear in (-1,0,6):
    assert not cue.update(0,7900,8000,gear,6,False)
assert not cue.update(0,7900,8000,3,0,False)
assert not cue.update(0,7900,0,3,6,False)
assert not cue.update(0,7679,8000,3,6,False)
assert cue.update(.1,7680,8000,3,6,False)
assert not cue.update(.3,7800,8000,3,6,False)
assert cue.update(.51,7920,8000,3,6,False)
assert not cue.update(.53,7920,8000,3,6,True)
assert cue.update(.54,7920,8000,3,6,False)
assert not cue.update(.6,6200,8000,4,6,False)
print("PASS TinyPedal RPM LED 96% trigger, phase, limiter, gear and missing telemetry")

from telemetry import track_limits
i.mTrackLimitsStepsPerPoint=4
i.mTrackLimitsStepsPerPenalty=20
v.mTrackLimitsSteps=1
assert track_limits(i,v)==(.25,5)
v.mTrackLimitsSteps=0
i.mTrackLimitsStepsPerPenalty=12
assert track_limits(i,v)==(0,3)
i.mTrackLimitsStepsPerPoint=0
assert track_limits(i,v) is None
