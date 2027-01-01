# GPL-3.0-or-later
from dataclasses import replace
from types import SimpleNamespace as NS
from math import cos,sin

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage,QPainter
from proximity import nearby,scan,EdgeState
from sidelight import Sides
from telemetry import example
from classboard import Retirements
from damage import Benchmarks

app=QApplication([])
def position(x,y,z):
    return NS(x=x,y=y,z=z)
def vehicle(slot,x,z):
    return NS(mID=slot,mElapsedTime=120,mOri=[None,None,position(0,0,1)],
              mPos=position(x,0,z),mVehicleModel=b"BMW M4")
def score(slot):
    return NS(mID=slot,mControl=2,mInGarageStall=False,mInPits=False,mFinishStatus=0,
              mDriverName=f"Driver {slot}#481".encode(),mVehicleClass=b"GT3")
cars=[score(i) for i in range(5)]
cars[2].mVehicleClass=b"Hyper"
vs=[vehicle(0,0,0),vehicle(1,2.5,0),vehicle(2,-2.5,5),vehicle(3,0,6),vehicle(4,1,40)]
h=NS(lmuScorVeh=cars.__getitem__,lmuTeleVeh=vs.__getitem__)
info=NS(mNumVehicles=5,mSession=10,mGamePhase=5)
def read():
    return scan(h,info,cars[0],vs[0])
left,right,rear=read()
assert rear.slot==3 and rear.path==0
assert left.slot==1 and right.slot==2 and left.height<right.height
from proximity import Clearance
mem=Clearance()
for session in (5,6,7,8):
    info.mSession=session
    mem.cars[1]=1
    # No vehicle reads at all, even if scoring shows a crowded grid.
    assert scan(None,info,None,None,mem) is None and not mem.cars and mem.last is None
for session in (1,4,9,10):
    info.mSession=session
    assert read()==(left,right,rear)
print("PASS no qualifying proximity reads and automatic practice, warmup and race return")
# Rotate the entire field in the X / -Z plane, using TinyPedal's yaw convention.
for angle in (1.57,2.45,-.93):
    for i,(x,z) in enumerate(((0,0),(2.5,0),(-2.5,5),(0,6),(1,40))):
        vs[i].mOri[2]=position(sin(angle),0,cos(angle))
        vs[i].mPos=position(x*cos(angle)-z*sin(angle),0,x*sin(angle)+z*cos(angle))
    a,b,c=read()
    assert c.slot==3 and abs(c.path)<1e-6
    assert a.slot==1 and b.slot==2 and abs(a.gap-left.gap)<1e-5
vs[1].mPos.y=5
vs[2].mElapsedTime-=1
assert read()[:2]==(None,None)
vs[1].mPos.y=0
cars[1].mInPits=True
assert read()[:2]==(None,None)
cars[1].mInPits=False
vs[1].mID=91
assert read()[:2]==(None,None)
vs[1].mID=1
info.mGamePhase=3
assert read()==(None,None,None)
info.mGamePhase=5
assert nearby(4,2.6,5.9) and not nearby(4,2.6,8) and not nearby(4,2.6,-5)
assert nearby(4,0,5.1).path==0 and not nearby(4,6,0)
assert nearby(4,2.5,0).strength>nearby(4,4.5,0).strength
print("PASS radar rotation, left and right, mixed class, pre-overlap, height, stale and pit exclusions")

state=EdgeState()
for k in range(240):
    assert state.step(left,k/40) is None
assert state.brightness>.5
for k in range(240,280):
    state.step(None,k/40)
assert state.brightness<.009
for k in range(280,360):
    state.step(left,k/40)
assert state.brightness>.5
lights=Sides()
for size in ((1920,1080),(3440,1440),(3840,2160)):
    w,hgt=size
    for tick in range(20):
        lights.update((0,0,w,hgt),(left,right,rear),tick/40)
        lights.advance(tick/40)
    for i,light in enumerate(lights.lights):
        assert light.isVisible() and light.windowFlags() & Qt.WindowTransparentForInput
        im=light.grab().toImage()
        if i==2:
            assert im.pixelColor(w//2,im.height()-1).alpha()>60
            assert im.pixelColor(w//2,0).alpha()<3
            assert light.y()+light.height()==hgt
        else:
            edge=im.width()-1 if i else 0
            center=int((left,right)[i].height*im.height())
            assert im.pixelColor(edge,center).alpha()>5 and im.pixelColor(im.width()-1-edge,center).alpha()<3
            assert (light.x()+light.width()==w if i else light.x()==0)
    lights.reset()
    assert all(not win.isVisible() for win in lights.lights)
print("PASS silent side lights, fade-out, re-entry and transparent edge windows at three resolutions")

retire=Retirements()
cars[1].mFinishStatus=2
assert retire.update(h,info,cars[0],0,False) is None
cars[2].mFinishStatus=2
cars[3].mFinishStatus=3
assert retire.update(h,info,cars[0],.5,True) is None
assert retire.update(h,info,cars[0],1,False)==("Driver 2#481","BMW")
for i in range(2,7):
    result=retire.update(h,info,cars[0],i,False)
assert result==("Driver 2#481","BMW")
cars[4].mDriverName=b"Replacement"
cars[4].mFinishStatus=2
assert retire.update(h,info,cars[0],7,False)==("Driver 2#481","BMW")
assert retire.update(h,info,cars[0],8,False)==("Driver 2#481","BMW")
assert retire.update(h,info,cars[0],9,False) is None
print("PASS scored DNF only, brand and short notification, no replay, delayed by PB")

bench=Benchmarks()
assert bench.record_flash(1,115,113,"green")=="white"
assert bench.record_flash(1.1,115,112.5,"green")=="white"
assert bench.record_flash(1.2,112.5,112.5,"green")=="green"

for car in cars:
    car.mBestLapTime=105 if car.mVehicleClass==b"Hyper" else 112.5
    car.mLastLapTime=car.mBestLapTime
    car.mBestSector1=car.mBestLapSector1=car.mBestLapSector2=0
    car.mCountLapFlag=0
    car.mLastSector1=car.mLastSector2=car.mCurSector1=car.mCurSector2=0
bench.read(h,info,cars[0],1.25,0)
assert bench.overall==105 and bench.field[3]==112.5
assert bench.record_mark=="green"
cars[0].mLastLapTime=cars[0].mBestLapTime=111.
assert bench.read(h,info,cars[0],2,0)[1:]==("green","green")
assert bench.record_mark=="green" # class only
cars[2].mBestLapTime=104.5
bench.read(h,info,cars[0],2.5,0)
assert bench.overall==104.5
cars[2].mLastLapTime=104.5
bench.read(h,info,cars[0],3,0)
assert bench.overall==104.5 and bench.overall_owner[0]==cars[2].mID
cars[1].mLastLapTime=cars[1].mBestLapTime=104.5
for tick in range(4,11):
    bench.read(h,info,cars[0],tick,0)
    assert bench.overall==104.5 and bench.overall_owner[0]==cars[2].mID
bench.read(h,info,cars[0],11,0)
assert bench.overall==104.5
cars[0].mLastLapTime=cars[0].mBestLapTime=104.
assert bench.read(h,info,cars[0],12,0)[1:]==("purple","purple")
assert bench.overall==104. and bench.record_mark=="purple"
for tick in range(13,22):
    _,last,best=bench.read(h,info,cars[0],tick,0)
    assert last==best==("purple" if tick<14 else "white")
cars[0].mTotalLaps=5
assert bench.read(h,info,cars[0],21.1,0)[1:]==("white","white")
cars[0].mLastLapTime=109.
assert bench.read(h,info,cars[0],21.2,0)[1:]==("white","white")
bench.read(h,info,cars[0],25,0)
assert bench.record_mark=="white"
print("PASS class vs overall record, delayed confirmation, ties, mirror highlight expiry and no replay")
from proximity import Clearance
info.mNumVehicles=3
for v in vs:
    v.mOri[2]=position(0,0,1)
cars[1].mFinishStatus=cars[2].mFinishStatus=0
vs[2].mPos=position(3,0,100)
def sample(mem,distance,speed,x=2.5,stale=False):
    for v in vs:
        v.mElapsedTime=vs[0].mElapsedTime if v is not vs[0] else v.mElapsedTime+.04
        v.mLocalVel=position(0,0,-speed)
    vs[1].mPos=position(x,0,distance)
    if stale:vs[1].mElapsedTime-=.9
    return scan(h,info,cars[0],vs[0],mem)

for speed in (0.,12.,50.,85.):
    enter=max(7.6,.20*speed)
    release=max(8.6,.25*speed)
    for direction in (1,-1):
        mem=Clearance()
        assert not sample(mem,enter+.1,speed)[0]
        pre=sample(mem,enter-.1,speed)[0]
        assert pre and pre.height>.8 and pre.strength>.25
        assert sample(mem,enter+.1,speed)[0]
        close=sample(mem,0,speed)[0]
        assert close.strength>pre.strength and close.height<pre.height
        if direction<0:
            assert sample(mem,-4.5,speed)[0].strength<.01
            assert not sample(mem,-4.6,speed)[0]
            assert not sample(mem,-4.7,speed)[0]
        else:
            for distance in (4.5,4.7,release-.1):
                assert sample(mem,distance,speed)[0]
            assert not sample(mem,release+.1,speed)[0]
            assert not sample(mem,release-.1,speed)[0]
print("PASS early white cue and separate release thresholds at 0, 43, 180 and 306 km/h, no forward release delay")

mem=Clearance()
assert sample(mem,-5,50)==(None,None,None)
assert sample(mem,8,50)[0]
assert sample(mem,10,50,x=0)[2]
assert sample(mem,11,50,stale=True)==(None,None,None)
assert sample(mem,11,50)==(None,None,None)
assert sample(mem,0,50)[0]
vs[2].mPos=position(3,0,0)
assert sample(mem,14,50)[0].slot==2
vs[2].mPos=position(-3,0,0)
a,b,c=sample(mem,0,50)
assert a.slot==1 and b.slot==2
vs[2].mPos=position(-3,0,40)
assert sample(mem,15,50)==(None,None,None)
assert sample(mem,8,50,x=-2.5)[1]
vs[0].mElapsedTime+=1
assert sample(mem,11,50,x=-2.5)==(None,None,None)
print("PASS no advance front cue, tuck-in, stale telemetry, multiple cars, both sides and reset")

light=Sides()
def advance(signal,t):
    light.update((0,0,1920,1080),(signal,),t)
    light.advance(t)

for i,signal in enumerate((nearby(3,2.3,0),nearby(3,4.5,3),nearby(3,2.5,7.5),nearby(3,2.5,8.5,held=True))):
    light.reset()
    for t in range(16):
        advance(signal,t*.025)
    glyph=light.lights[1 if signal.path>=1 else 2]
    assert glyph.isVisible()
    frame=glyph.grab().toImage()
    if signal.path>=1:
        col=frame.pixelColor(frame.width()-1,int(signal.height*1080))
    else:
        col=frame.pixelColor(int((1+signal.path)*960),frame.height()-1)
    assert col.green()==col.red()==col.blue()==255 and col.alpha()>55
    if i==0:large=light.states[3].size
    if i==1:assert light.states[3].size<large
for t in range(16,32):
    advance(None,t*.025)
assert not any(w.isVisible() for w in light.lights) and not light.timer.isActive()
print("PASS white only, stronger early bloom, size changes and fade to transparent")

for direction in (-1,1):
    mem=Clearance()
    assert sample(mem,10.05,50,0)==(None,None,None)
    cue=sample(mem,10.,50,0)[2]
    assert cue.slot==1 and cue.path==0
    assert sample(mem,12.45,50,0)[2]
    assert sample(mem,12.55,50,0)==(None,None,None)
    light.reset()
    paths=[]
    for k in range(91):
        x=direction*min(2.4,k*.054)
        y=10*(1-k/90)
        cue=next(v for v in sample(mem,y,50,-x) if v)
        advance(cue,k/60)
        assert len(light.states)==1
        state=light.states[1]
        paths.append(state.path*direction)
        if k==10:
            early_size=state.size
        if abs(paths[-1]-1)<.035:
            assert light.lights[int(direction>0)].isVisible() and light.lights[2].isVisible()
    assert paths[0]==0 and paths[-1]>1.57 and state.size>early_size*1.7
    assert all(-.001<=b-a<.1 for a,b in zip(paths,paths[1:]))
    assert any(abs(p-1)<.035 for p in paths)
    assert not light.lights[2].isVisible()
    assert not light.lights[int(direction<0)].isVisible()
    light.advance(2)
    assert not light.states and not any(w.isVisible() for w in light.lights)
print("PASS continuous rear-to-corner-to-side overtakes, 0.20s trigger, 0.25s release, stale cleanup")

vs[2].mPos=position(-2.5,0,0)
info.mNumVehicles=4
cars[3].mFinishStatus=0
vs[3].mPos=position(0,0,8)
three=sample(Clearance(),0,50)
assert [c.slot for c in three]==[1,2,3]
light.update((100,70,1920,1080),three,0.)
assert len(light.states)==3 and all(w.isVisible() for w in light.lights)
assert light.lights[2].y()+light.lights[2].height()==1150
light.reset()
print("PASS three opponents simultaneous and offset viewport")

for sign in (1,-1):
    parallel=nearby(9,sign*2.3,0)
    ahead=[nearby(9,sign*2.3,-d,speed=60,held=True) for d in (1,2.3,3.5,4.2)]
    assert all(abs(a.height-parallel.height)<1e-8 for a in ahead)
    assert parallel.strength>ahead[0].strength>ahead[1].strength>ahead[2].strength>ahead[3].strength
    assert abs(ahead[1].strength/parallel.strength-.25)<1e-6
    assert nearby(9,sign*2.3,-4.61,speed=60,held=True) is None
for fps in (30,60,120):
    state=EdgeState()
    signal=nearby(1,0,10,speed=50)
    assert signal.strength>=.45
    values=[]
    for i in range(3*fps):
        state.step(signal,i/fps)
        values.append(state.opacity())
    assert all(a<=b+1e-8 for a,b in zip(values,values[1:]))
    assert max(values[fps:])-min(values[fps:])<1e-6
    assert 0<values[0]<.05 and values[fps//5]>.44
    for i in range(3*fps,4*fps):
        prev=state.opacity()
        state.step(None,i/fps)
        assert 0<=state.opacity()<=prev
    assert state.opacity()<.001
print("PASS brighter rear, steady light without flicker, eased transitions and quarter brightness at half overlap")
