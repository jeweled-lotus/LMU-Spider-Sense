# GPL-3.0-or-later
from dataclasses import replace
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage,QPainter,QColor
from damage import setup_rates
from panels import Panel,boxes,RED,YELLOW
from rank_motion import Reveal
from telemetry import example
from stint import RangeNotice,pit_targets,reach

def race(total=8.5,full=(10.,9.),left=(8.,9.),done=0,progress=0.,ve=True):
    return reach(total,done,progress,full,left,ve)

assert race().distance==9 and race().shortage=="fuel"
assert race(left=(9,8)).shortage=="energy"
assert race(left=(8,8)).shortage=="both"
assert race(left=(9,9)).single and not race(left=(9,9)).shortage
assert not race(full=(10,8.99)).single
assert race(total=8).distance==8 and not race(total=8).shortage
assert race(done=2,progress=.5,left=(6.5,6.5)).remaining==6.5
assert not race(done=2,progress=.5,left=(6.5,6.5)).shortage
assert race(done=2,progress=.5,left=(6.49,6.5)).shortage=="fuel"
assert race(ve=False,full=(10,None),left=(8,None)).shortage=="fuel"
assert race(full=(10,None),left=(8,0)).single is None
assert race(total=None).single is None
assert not race(total=33,full=(25,26),done=30,left=(2.,2.)).shortage
assert setup_rates({"VM_FUEL_LEVEL":{"stringValue":"30 L (10 laps)"}})==(3,None)
print("PASS 8.5 requires 9, exact tank cap, VE and fuel constraints, partial laps and missing data")

notice=RangeNotice()
assert notice.update(0,race(),True)==("","")
assert notice.update(1.1,race(),True)==("fuel","fuel")
assert notice.update(7,race(),True)==("fuel","fuel")
assert notice.update(9.2,race(),False)==("fuel","")
assert notice.update(10,race(left=(9,9)),True)==("","")
long=RangeNotice()
for t in (0,2,6):
    assert long.update(t,race(total=38),True)==("","")
assert long.update(8,race(),False)==long.update(10,race(),False)==("","")
print("PASS grid notice closes at green, live icon, long-race silence even in final stint")

def plan(*items):
    return pit_targets({"pitMenu":{"pitMenu":items}})
ve={"PMC Value":6,"currentSetting":60}
fuel={"PMC Value":7,"currentSetting":1,"settings":[{},{"text":"0.80"}]}
assert plan(fuel,ve)==(48.,.6)
assert plan(dict(name="FUEL:",currentSetting=0,settings=[{"text":"24 L"}]))==(24.,None)
assert plan() == (None,None)
assert plan(ve,dict(fuel,currentSetting=2))==(None,.6)
assert plan(dict(ve,currentSetting=-1))==(None,None)
planned=reach(32.2,22,.5,(20,20),(2,2),True,plan(ve,fuel),(10,.1),100,1)
assert planned.single is False and not planned.shortage
assert abs(planned.planned_margin+.4)<1e-6,planned
assert reach(32.2,22,.5,(20,20),(2,2),True,(None,.6),(10,.1),100,1).planned_margin is None
assert reach(32.2,22,.5,(20,20),(2,2),True,(48,.6),(10,.1),100,0).planned_margin is None
print("PASS MFD absolute targets, fuel ratio, fuel-only mode, insufficient plan and no stale targets")

app=QApplication([])
motion=Reveal()
motion.update(0.,2)
assert motion.amount(2)==0 and motion.moving(2)
first=motion.amount(2.12)
assert .45<first<.65
motion.update(-.3,2.12)
assert motion.amount(2.12)==first
assert motion.amount(2.3)==1 and not motion.moving(2.3)
motion.update(None,2.4)
assert motion.value==-.3 and 0<motion.amount(2.5)<1
motion.update(None,2.6)
assert motion.value is None
frame=replace(example(),range_light="fuel",range_message="fuel")
def draw(key,mode,progress,above=False):
    img=QImage(*boxes(mode,True)[key][2:],QImage.Format_ARGB32_Premultiplied)
    img.fill(0)
    p=QPainter(img)
    slide=(progress,frame.delta,above)
    try:Panel(p,key,frame,140,mode,True,True,None,"led",None,slide)
    finally:p.end()
    return img
for mode in ("short",):
    pic=draw("dash",mode,1)
    for code in ("","fuel","energy","both"):
        frame=replace(frame,range_light=code)
        im=draw("dash",mode,1)
        for name,y in (("fuel",54),("energy",111)):
            assert any(im.pixelColor(x,j)==QColor(RED) for x in range(380,419)
                       for j in range(y-15,y+16))==(code in (name,"both"))
        assert im.copy(340,68,26,24)==pic.copy(340,68,26,24)
    # Range changes affect the leading readout only. With a full tank,
    # even a three-digit range must leave the right-side percent intact.
    frame=replace(frame,fuel=100,tank=100,energy=1.,fuel_laps=3.2,energy_laps=4.8)
    short=draw("dash",mode,1)
    frame=replace(frame,fuel_laps=102.3,energy_laps=None)
    long=draw("dash",mode,1)
    for y in (32,89):
        assert short.copy(420,y,128,44)!=long.copy(420,y,128,44)
        assert short.copy(558,y,85,44)==long.copy(558,y,85,44)
    ims=[draw("clock",mode,t) for t in (0,.5,1)]
    assert ims[0]!=ims[1]!=ims[2]
    assert ims[2].pixelColor(ims[2].width()//2,10).alpha()>0
    assert 0<ims[1].pixelColor(ims[1].width()//2,2).alpha()<255
print("PASS resource icons and continuous reveal while delta changes")

assert setup_rates({"VM_FUEL_CAPACITY":{"stringValue":"100 L"},"VM_FUEL_LEVEL":{"stringValue":"30 L (10 laps)"}})==(3,None)
def loaded(fuel,energy):
    return race(full=(15,15),left=(fuel,energy))
assert loaded(11.99,11.99).surplus==()
assert loaded(12,10).surplus==((0,3.),)
assert loaded(11,12).surplus==((1,3.),)
assert not loaded(12,8).surplus and not loaded(12,None).surplus
assert not race(32.2,full=(23,25),left=(20,21),done=20).surplus
notice=RangeNotice()
for t,expected in [(0,""),(1.1,"extra"),(4,"extra"),(7,"extra"),(9.2,"")]:
    assert notice.update(t,loaded(12,13.2),True)==("",expected)
assert notice.update(10,loaded(13,7),True)==("","")
assert notice.update(11.2,loaded(13,7),True)==("energy","energy")
print("PASS three spare laps inclusive, no surplus lamp, shortage priority")
assert abs(reach(5.4,0,0,(25,25),(9,4.2),True).deficit-1.8)<.001

def timed(left,cap=0):
    return reach(5.4,0,0,(25,25),left,True,lap_cap=cap)
for left,expected in [((6,6.9),"both"),((8,6.5),"energy"),((6.99,7),"fuel")]:
    tight=timed(left)
    assert tight.risk==expected and not tight.shortage and not tight.sufficient
    n=RangeNotice()
    n.update(0,tight,True)
    assert n.update(1.2,tight,True)==("","risk")
    assert n.update(1.3,tight,False)==("","")
    short=timed((7,5.95))
    n.update(2,short,False)
    assert n.update(3.2,short,False)==("energy","")
    n.update(4,timed((7,7)),False)
    assert n.update(5.2,timed((7,7)),False)==("","")
    assert n.update(7,short,False)==("","")
    assert n.update(8.2,short,False)==("energy","")
for est in (timed((7,7)),timed((6,6),6),race(total=6,left=(6,6))):
    assert est.sufficient and not est.risk
    n=RangeNotice()
    n.update(0,est,True)
    assert n.update(1.2,est,True)==("","ok")
    assert n.update(1.25,est,False)==("","")
assert not timed((7,None)).sufficient and not timed((7,float("nan"))).sufficient
assert race(total=5.4,ve=False,left=(7,None)).sufficient
assert race(total=5.4,ve=False,left=(6,None)).risk=="fuel"
assert race(total=33,full=(25,None)).single is False
print("PASS grid reserve, green cutoff, changing shortage icons, fixed cap and unknown range")

for est,kind in ((timed((4.2,8)),"fuel"),(timed((8,6.5)),"risk"),(timed((7,7)),"ok"),(loaded(12,10),"extra")):
    n=RangeNotice()
    assert n.update(0,est,True)==("","")
    assert n.update(1,est,True)==(est.shortage,kind)
    assert n.update(8.99,replace(est,deficit=.3),True)==(est.shortage,kind)
    for t in (9.,12.,45.):
        assert n.update(t,est,True)==(est.shortage,"")
    assert n.update(46.,est,False)==(est.shortage,"")
print("PASS all four grid messages expire once without suppressing the resource icon")
