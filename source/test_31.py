# GPL-3.0-or-later
from dataclasses import replace
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QPainter, QImage, QColor
from damage import setup_rates
from telemetry import session_laps, range_left, example, lap_pace, LapCounter
from panels import Panel, BOXES, GREEN, RED, lap_time

app=QApplication([])
assert lap_time(119.96)=="1:59.96" and lap_time(73.14)=="1:13.14"
assert lap_time(119.995)=="2:00.00" and lap_time(60)=="1:00.00"
from math import isclose
from panels import lap_count
def check_projection(args, result):
    done, forecast=session_laps(*args)
    assert done==args[0] and isclose(forecast,result,abs_tol=1e-8), (args,forecast)
check_projection((3,.409,112.296,2013.4,0,True),21.3384008691)
check_projection((3,.409,100,2013.4,0,True),23.543)
assert session_laps(3,.409,100,2013.4,16,True)==(3,16)
assert session_laps(3,.409,0,0,16,False)==(3,16)
assert session_laps(3,.409,0,0,0,False)==(3,None)
assert session_laps(3,.409,0,200,0,True)==(3,None)
assert session_laps(3,.409,100,0,0,True)==(3,4)
assert session_laps(4,0,100,0,0,True,finished=True)==(4,4)
check_projection((6,0,100,200,0,True),8.)
check_projection((7,0,100,100,0,True),8.)
check_projection((10,.85,100,10,0,True,(.6,95,False)),11.23)
check_projection((10,.95,100,0,0,True,(.7,95,False)),11.235)
assert session_laps(10,.95,100,0,0,True,(0,95,True))==(10,11)
for args,expected in (
    ((0,0,100,530,0,True),"0/5.3"),
    ((4,.9,100,40,0,True),"4/5.3"),
    ((5,.1,100,20,0,True),"5/5.3"),
    ((5,.1,100,90,0,True),"5/6.0"),
    ((5,.1,100,120,6,True),"5/6"),
    ((5,.1,100,0,6,False),"5/6"),
    ((6,0,100,0,0,True,None,True),"6/6"),
    ((0,0,0,600,0,True),"0/—")):
    done, projected=session_laps(*args)
    assert lap_count(replace(example(),lap=done,finish_lap=projected))==expected
assert lap_pace(250,100,105)==100 and lap_pace(-1,-1,110)==110
from types import SimpleNamespace as NS
info=NS(mSession=1,mEndET=1800,mLapDist=5000)
car=NS(mTotalLaps=1,mLapDist=2400,mEstimatedLapTime=100,mTimeIntoLap=0,mFinishStatus=0)
lc=LapCounter()
def estimate(t,remain):
    return lc.update(t,None,info,car,1,remain,0,100,99)
assert estimate(1,255)==(1,4.0)
assert estimate(2,245)==(1,4.0)
assert estimate(3,254)==(1,4.0)
assert estimate(4,245)==(1,4.0)
assert estimate(5.55,244)==(1,3.9)
car.mTotalLaps=4
car.mLapDist=4950
assert lc.update(6,None,info,car,5,30,0,100,99)==(5,5.3)
car.mTotalLaps=5
car.mLapDist=100
assert lc.update(6.1,None,info,car,5,28,0,100,99)==(5,5.3)
car.mFinishStatus=1
assert lc.update(6.2,None,info,car,6,0,0,100,99)==(6,6)
print("PASS completed/estimated tenths, leader and lap caps, last lap and finish")
rates=setup_rates({"VM_FUEL_CAPACITY":{"stringValue":"85.0l (0.0 圈)","lastSavedStringValue":"85.0l (25.9 圈)"},
                   "VM_VIRTUAL_ENERGY":{"stringValue":"100% (24,2 laps)"}})
assert abs(range_left(None,42.5,rates[0])-12.95)<.001
assert abs(range_left(None,.5,rates[1])-12.1)<.001
assert range_left(7,42.5,rates[0])==7
assert range_left(None,-1,rates[1]) is None
assert setup_rates({})==(None,None)
for val in (None,0,.25,-.25,5,-5):
    img=QImage(800,248,QImage.Format_ARGB32)
    img.fill(0)
    p=QPainter(img)
    Panel(p,"timing",replace(example(),delta=val))
    p.end()
    assert (img.pixelColor(220,181)==QColor(GREEN))==bool(val and val<0)
    assert (img.pixelColor(293,181)==QColor(RED))==bool(val and val>0)
assert all(2*BOXES[k][0]+BOXES[k][2]==3840 for k in ("drive","pedals"))
print("PASS signed delta bar, timing, lap estimates, range fallbacks, centering")


from panels import LAYOUTS,tyre_colour
assert len(set(map(tyre_colour,[70.3,59,72,65])))==4
for name,boxes in LAYOUTS.items():
    for key,(_,_,w,h) in boxes.items():
        img=QImage(w,h,QImage.Format_ARGB32)
        img.fill(0)
        p=QPainter(img)
        temps=(70.3,59,72,65)
        Panel(p,key,replace(example(),temperature=temps,suspension=(0,.04,.23,.6),
                            body=(0,1,2,3,0,1,2,0)),layout=name)
        p.end()
        if key=="state":
            for j,temp in enumerate(temps):
                x=w//2+(49 if j%2 else -49)
                y=h//2+(-55 if j<2 else 55)
                if name=="B":
                    x=w//2+(29 if j%2 else -29)
                    y=h//2+(-43 if j<2 else 37)
                assert img.pixelColor(x,y)==QColor(tyre_colour(temp))
        if key=="range" and name=="C":
            assert img.pixelColor(400,100).alpha()==0
print("PASS per-wheel thermal fills independent of each damage zone, all three layouts")

from panels import ABS_DOT,TC_DOT
def sensor_dots(on):
    h=((-6.,0,0,False,False),(-4.5,0,.75,on,False),(-1.5,.5,0,False,on),(0,.5,0,False,False))
    img=QImage(460,120,QImage.Format_ARGB32)
    img.fill(0)
    p=QPainter(img)
    Panel(p,"pedals",replace(example(),history=h,gas=.5,tc=False))
    p.end()
    assert (img.pixelColor(127,38)==QColor(ABS_DOT))==on
    assert (img.pixelColor(333,60)==QColor(TC_DOT))==on
sensor_dots(True)
sensor_dots(False)
print("PASS intervention marks at precise throttle and brake trace positions")

def drive_image(brake,gas,abs_on,tc_on):
    img=QImage(380,124,QImage.Format_ARGB32)
    img.fill(0)
    p=QPainter(img)
    Panel(p,"drive",replace(example(),brake=brake,gas=gas,abs=abs_on,tc=tc_on))
    p.end()
    return img

for level in (0,.5,1):
    base=drive_image(level,level,False,False)
    for a,t in ((False,True),(True,False),(True,True)):
        image=drive_image(level,level,a,t)
        for x,active,colour in [(208,a,ABS_DOT),(242,t,TC_DOT)]:
            for y in (22,45,75,99):
                value=image.pixelColor(x,y)
                assert (value!=base.pixelColor(x,y))==active
                if active:
                    assert (value==QColor(colour))==(y>106-88*level)
                    assert (value.blue()>value.red())==(x==208)
        assert image.pixelColor(208,12)==base.pixelColor(208,12)
        assert image.pixelColor(242,12)==base.pixelColor(242,12)
        assert image.copy(0,0,190,124)==base.copy(0,0,190,124)
        assert image.copy(265,0,115,124)==base.copy(265,0,115,124)
print("PASS brake and throttle independently switch the entire bar, preserving level and other instruments")

from panels import BLUE, YELLOW, ALARM, WHITE
def render(key,**kw):
    w,h=LAYOUTS["B"][key][-2:]
    image=QImage(w,h,QImage.Format_ARGB32)
    image.fill(0)
    p=QPainter(image)
    Panel(p,key,replace(example(),**kw),layout="B",single=True)
    p.end()
    return image
normal=render("state")
hot=render("state",overheating=True)
lost=render("state",wing_detached=True)
assert hot.pixelColor(208,89)==QColor(YELLOW)
assert lost.pixelColor(181,176)==QColor(RED) and lost.copy(0,0,416,168)==normal.copy(0,0,416,168)
for motor,c in [(3,GREEN),(2,BLUE)]:
    assert render("state",motor=motor,battery=.8).pixelColor(366,142)==QColor(c)
for x in (116,300):
    for y in (59,139):
        assert normal.pixelColor(x,y+18)==normal.pixelColor(10,10)
for k in ("lights","limiter","stalled"):
    assert render("state",**{k:True})!=normal
a=render("range",fuel=0,energy=0)
b=render("range",fuel=60,energy=.5)
for y in (44,95):
    assert a.pixelColor(80,y)!=b.pixelColor(80,y)
    assert a.pixelColor(235,y)==b.pixelColor(235,y)
assert render("range",tank=0,energy=-1).width()==416
print("PASS independent wing, engine, lights, limiter, battery, fuel and energy")

for i in range(4):
    dx=1 if i%2 else -1
    y=59 if i<2 else 139
    for failure in (1,2):
        f=render("state",wheels=tuple(failure if j==i else 0 for j in range(4)))
        assert f.pixelColor(208+dx*92,y-16)==QColor(ALARM)
        assert f.pixelColor(208+dx*29,y)==QColor(RED if failure==2 else "#ffffff")
        assert f.copy(0 if dx>0 else 208,0,208,204)==normal.copy(0 if dx>0 else 208,0,208,204)
assert normal.pixelColor(0,0).alpha()>0
def row():
    img=QImage(636,124,QImage.Format_ARGB32)
    img.fill(0)
    p=QPainter(img)
    Panel(p,"drive",replace(example(),history=((-6,.5,0,False,False),(0,.5,0,False,False)),
          gas=.5,brake=0,tc=False),layout="B",single=True)
    p.end()
    return img
img=row()
assert img.pixelColor(0,0).alpha()==0
assert img.pixelColor(194,40)==img.pixelColor(192,40)
assert img.pixelColor(486,105)==QColor(GREEN)
assert img.pixelColor(509,105)==QColor(GREEN)
assert img.pixelColor(214,62)==img.pixelColor(422,62)==QColor(GREEN)
assert img.pixelColor(185,102)==img.pixelColor(184,102)
print("PASS four flat and missing tyre positions, square gauges and central trace")

from panels import FUEL, boxes
for mode in ("B","above","split"):
    coords=boxes(mode,True)
    assert coords["drive"]==(1602,1316,636,124)
    assert coords["pedals"]==(1792,1316,256,124)
assert TC_DOT==YELLOW and ABS_DOT==BLUE
assert (GREEN,RED,YELLOW,BLUE,FUEL,ALARM)==("#3be17c","#ff1818","#ffd400","#3f7abe","#f3657e","#bd3546")
assert WHITE=="#ffffff" and tyre_colour(89)==GREEN
assert any(img.pixelColor(x,y)==QColor(YELLOW) for x in range(523,624) for y in range(18,105))
assert any(img.pixelColor(x,y)==QColor(WHITE) for x in range(46,87) for y in range(34,68))
assert b.pixelColor(100,44)==QColor(FUEL) and b.pixelColor(100,95)==QColor(BLUE)
assert img.pixelColor(50,103)==QColor(WHITE) and img.pixelColor(36,103).alpha()<245
for gear in [-1,0,1,4,7]:
    frame=replace(example(),gear=gear,steering_angle=0)
    dash=QImage(416,496,QImage.Format_ARGB32)
    dash.fill(0)
    p=QPainter(dash)
    Panel(p,"dash",frame,layout="B",single=True)
    p.end()
    assert all(dash.pixelColor(5,y).alpha()==192 for y in range(496))
print("PASS one MFD surface, matched status colours, RPM inset")

def third(key,dt):
    w,h=boxes("split",True)[key][-2:]
    img=QImage(w,h,QImage.Format_ARGB32)
    img.fill(0)
    painter=QPainter(img)
    Panel(painter,key,replace(example(),delta=dt),layout="split",single=True)
    painter.end()
    return img

assert third("dash",-.25)==third("dash",.25)
assert third("dash",0).size().toTuple()==(800,128)
for x in (596,668,740):
    assert third("dash",0).pixelColor(x,18)==third("dash",0).pixelColor(5,5)
assert third("dash",0).pixelColor(619,70)==QColor(FUEL)
assert third("dash",0).pixelColor(619,116)==QColor(BLUE)
assert third("dash",0).pixelColor(388,33)==QColor(GREEN)

from panels import delta_extent,delta_value
assert delta_value(-.004)==0 and delta_value(-.005)==-.01
for dt in (None,float("nan"),float("inf"),float("-inf")):
    assert delta_value(dt) is None
for dt,frac in [(0,0),(.5,.4),(1,.6),(2,.8),(3,1)]:
    assert abs(delta_extent(dt)-frac)<1e-6
print("PASS compact MFD, hundredths and nonlinear three-second scale")

# Brake takes the entire stroke at either pixel density.
for scale in (1.,.5):
    img=QImage(int(636*scale),int(124*scale),QImage.Format_ARGB32)
    img.fill(0)
    p=QPainter(img)
    p.scale(scale,scale)
    Panel(p,"drive",replace(example(),gas=.5,brake=.5,history=((-6,.5,.5),(0,.5,.5))),140,"short",True,True)
    p.end()
    x,y=int(310*scale),int(62*scale)
    assert img.pixelColor(x,y-1)==QColor(RED)
    assert img.pixelColor(x,y)==QColor(RED)
print("PASS brake covers throttle on coincident traces at 1080p and 4K")
