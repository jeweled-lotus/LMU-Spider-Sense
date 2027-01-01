# GPL-3.0-or-later
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace as NS
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from grid import GridPlan, qualifying_pace, race_limits, setup_from_watch
from telemetry import LapCounter

track = "Autodromo Nazionale Monza"
length = 5780.64
info = NS(mSession=10,mGamePhase=0,mTrackName=track.encode(),mLapDist=length,
          mEndET=1,mNumVehicles=2)
car = NS(mVehicleName=b"Car 17",mDriverName=b"Driver",mVehicleClass=b"GT3",mPlace=1,
         mEstimatedLapTime=111.64,mTimeIntoLap=100,mTotalLaps=0,mLapDist=5700,mFinishStatus=0)
payload = dict(session="RACE1",trackName=track,lapDistance=length,maxTime=900,maximumLaps=4294967295)
assert race_limits(payload,track,length,10)==(900,0)
assert race_limits(payload,track,length,11) is None
assert race_limits(payload,track,length-100,10) is None
assert race_limits(dict(payload,maxTime=0,maximumLaps=12),track,length,10)==(0,12)
with TemporaryDirectory() as temp:
    folder=Path(temp)
    f=folder/"testQ1.xml"
    f.write_text(f"<RaceResults><TrackCourse>{track}</TrackCourse><TrackLength>5780.6</TrackLength>"
                 "<Driver><Name>Other</Name><VehName>Car 17</VehName><BestLapTime>100</BestLapTime></Driver>"
                 "<Driver><Name>Driver</Name><VehName>Car 17</VehName><BestLapTime>111.5983</BestLapTime></Driver></RaceResults>")
    assert qualifying_pace(track,length,"Driver","Car 17",folder)==111.5983
    assert qualifying_pace(track,length,"Driver","Car 18",folder) is None
    assert qualifying_pace(track,length+3,"Driver","Car 17",folder) is None
    with patch("grid.time.time",return_value=f.stat().st_mtime-.000001):
        assert qualifying_pace(track,length,"Driver","Car 17",folder)==111.5983
    with patch("grid.time.time",return_value=f.stat().st_mtime-1):
        assert qualifying_pace(track,length,"Driver","Car 17",folder) is None
    with patch("grid.time.time",return_value=f.stat().st_mtime+3601):
        assert qualifying_pace(track,length,"Driver","Car 17",folder) is None
    f.write_text("<Incomplete>")
    assert qualifying_pace(track,length,"Driver","Car 17",folder) is None
print("PASS pre-grid race duration, session/track checks, matched qualifying result, stale and incomplete XML")

counter=LapCounter()
def calc(plan=None,limit=0,h=None):
    return counter.update(5,h,info,car,1,0,limit,-1,-1,plan)

with ThreadPoolExecutor(1) as pool, patch("grid.fetch_limits",return_value=(900,0)) as fetch, patch("grid.qualifying_pace",return_value=111.5983):
    feed=GridPlan()
    feed.sample(1,pool,info,car)
    pool.submit(lambda:None).result(timeout=2)
    for phase in range(5):
        info.mGamePhase=phase
        plan=feed.sample(phase+2,pool,info,car)
        assert plan==((900,0),111.5983)
        assert calc(plan,1)==(0,8.1)
    assert fetch.call_count==1
    info.mGamePhase=5
    assert feed.sample(10,pool,info,car) is None
    assert counter.update(10,None,info,car,0,0,0,-1,-1)==(0,8.1)
    assert counter.update(12,None,info,car,8,0,0,112,111)==(8,9)
    car.mFinishStatus=1
    assert counter.update(13,None,info,car,9,0,0,112,111)==(9,9)
print("PASS five pre-green phases, provisional one lap, asynchronous session lookup, green handover and finish")

info.mGamePhase=3
car.mFinishStatus=0
assert calc(((0,12),None))==(0,12)
assert calc(((900,6),None))==(0,6)
assert calc(limit=1)==(0,None)
assert calc()==(0,None)
info.mEndET=900
assert calc()==(0,8.1)
car.mEstimatedLapTime=900
assert calc()==(0,None)
others=[NS(mVehicleClass=b"Hyper",mEstimatedLapTime=90),NS(mVehicleClass=b"GT3",mEstimatedLapTime=120)]
assert calc(h=NS(lmuScorVeh=others.__getitem__))==(0,7.5)
assert calc(((900,0),111.5983))==(0,8.1)
assert calc(((900,0),0))==(0,None)
print("PASS lap-only, combined cap, missing timer, invalid pace, same-class fallback and no fabricated lap")

# Before the first drive the matching telemetry array can be entirely absent.
event = dict(payload,gamePhase=9,inRealtime=False)
player = dict(player=True,carClass="GT3",lapsCompleted=0,finishStatus="FSTAT_NONE",
              bestLapTime=-1,estimatedLapTime=111.68)
def setup(data=event,rows=None):
    with patch("grid.watch_data",side_effect=[data,rows]),patch("grid.qualifying_pace",return_value=None):
        return setup_from_watch()

assert setup(rows=[player])==8.1
assert setup(dict(event,maxTime=600),[player])==5.4
assert setup(dict(event,maxTime=0,maximumLaps=7))==7
assert setup(dict(event,session="QUALIFY1"),[player]) is None
assert setup(dict(event,gamePhase=5),[player]) is None
assert setup(dict(event,maxTime=0),[player]) is None
assert setup(rows=[dict(player,lapsCompleted=1)]) is None
assert setup(rows=[dict(player,player=False)]) is None
assert setup(rows=[dict(player,estimatedLapTime=0)]) is None
assert setup(rows=[dict(player,estimatedLapTime=None),
                   dict(player,player=False,carClass="Hyper",estimatedLapTime=90),
                   dict(player,player=False,estimatedLapTime=120)])==7.5
for invalid in (None,[],{},[None],["loading"]):
    assert setup(rows=invalid) is None
print("PASS cold menu REST fallback, lap cap, unavailable data, class and phase filters")
