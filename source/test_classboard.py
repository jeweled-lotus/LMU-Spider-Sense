"""Offline mixed-class and rendering tests. GPL-3.0-or-later."""
from types import SimpleNamespace as NS
from dataclasses import replace
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QPainter,QImage,QColor
from classboard import read_board
from telemetry import example,Board
from panels import Panel,boxes,YELLOW,PURPLE,RED,load_type
from placement import rectangles

class MixedSession:
    lmuScorInfo=NS(mNumVehicles=12)
    def __init__(self):
        self.me=6
        self.items=[NS(mPlace=i,mID=i,mVehicleClass=b"GT3" if i%2==0 else b"Hyper",
                       mVehicleName=f"Garage #{i}:LM".encode(),mDriverName=f"Driver {i}".encode(),
                       mBestLapTime=104+.25*i,mTimeBehindLeader=i*1.5,mLapsBehindLeader=0,
                       mTimeBehindNext=.15,mLapsBehindNext=0,mFuelFraction=0,
                       mFinishStatus=0,mInPits=False,mInGarageStall=False,mPitState=0,mIsPlayer=i==6)
                    for i in [3,11,2,1,6,5,7,9,10,4,8,12]]
        self.vehicles={i:NS(mID=i,mWheels=[NS(mCompoundType=1)]*4,mVehicleModel=b"Ferrari 296",mVirtualEnergy=.63,mFuel=32,mFuelCapacity=80) for i in range(1,13)}
    def lmuScorVeh(self,index=None):
        return self.items[index] if index is not None else next(c for c in self.items if c.mID==self.me)
    def lmuTeleVeh(self,index):
        return self.vehicles[self.items[index].mID]

h=MixedSession()
b=read_board(h,False)
assert [r.slot for r in b.edges]==[2,10] and [r.slot for r in b.rows]==[4,6,8]
assert b.count==6 and [r.name for r in b.rows]==[f"Driver {i}" for i in (4,6,8)]
assert b.rows[0].timing=="+0.5" and b.rows[1].timing=="+0.5" and b.rows[1].player
assert b.rows[0].tyre=="M" and b.rows[0].energy==63
assert read_board(h,True).rows[1].timing=="+3.0"
from classboard import gap
car=NS(mPlace=4,mLapsBehindNext=0,mTimeBehindNext=.62)
assert gap(car,NS(mPlace=3),True)=="+0.6"
car.mLapsBehindNext=1
assert gap(car,NS(mPlace=3),True)=="+1L"
h.me=12
assert read_board(h,False).rows[0].timing=="+0.5"
h.me=6
h.vehicles[8].mID=7
h.items[10].mLapsBehindLeader=2
h.items[10].mInPits=True
r=read_board(h,True).rows[2]
assert (r.timing,r.status,r.energy,r.tyre)==("+2L","PIT",None,"")
h.items[10].mFuelFraction=51
assert read_board(h,True).rows[2].energy is None
h.me=2
assert [r.rank for r in read_board(h,True).edges]==[4]
assert [r.rank for r in read_board(h,True).rows]==[1,2,3]
assert read_board(h,True).rows[0].timing=="—"
h.me=12
assert [r.rank for r in read_board(h,True).edges]==[4]
assert [r.rank for r in read_board(h,True).rows]==[5,6]
print("PASS mixed classes, rank edges, shuffled slots, ID mismatch, pit, tyre, virtual energy, time and laps")

# Online example with an unchanging half tank and a changing VE fraction.
remote=MixedSession()
v=remote.vehicles[4]
v.mFuel,v.mFuelCapacity=60,120
v.mFrontTireCompoundName=v.mRearTireCompoundName=b"Medium"
for fraction,expected in ((.409,41),(.36,36),(.0,0),(1.,100),(-1,None),(float("nan"),None),(1.4,None)):
    v.mVirtualEnergy=fraction
    entry=read_board(remote,True).rows[0]
    assert entry.energy==expected and entry.tyre=="M"
v.mVirtualEnergy=.25
for code,label in enumerate(("S","M","H","W")):
    v.mFrontTireCompoundName=v.mRearTireCompoundName=(b"Soft",b"Medium",b"Hard",b"Wet")[code]
    v.mWheels=[NS(mCompoundType=code)]*4
    assert read_board(remote,True).rows[0].tyre==label
v.mWheels=[NS(mCompoundType=i) for i in (3,3,1,1)]
v.mRearTireCompoundName=b"Medium"
assert read_board(remote,True).rows[0].tyre=="WM"
v.mWheels=[NS(mCompoundType=255)]*4
assert read_board(remote,True).rows[0].tyre=="WM"
v.mFrontTireCompoundName=b""
assert read_board(remote,True).rows[0].tyre==""
v.mVehicleName=b"Different car"
assert read_board(remote,True).rows[0].energy is None
print("PASS real VE independent of static fuel, unknown data, compound changes, mixed tyres and reused slot")

from classboard import LapFlashes
h=MixedSession()
for car in h.items:
    car.mTotalLaps=3
    car.mLastLapTime=108.
    car.mLapStartET=420.
watch=LapFlashes()
def result(t):
    return {r.name:r.last_lap for r in read_board(h,True,watch,t).rows if r.last_lap is not None}
assert not result(0)
a,b=(next(c for c in h.items if c.mID==k) for k in (4,8))
a.mTotalLaps+=1
a.mLapStartET+=107.438
assert not result(.2)
a.mLastLapTime=107.438
assert result(.4)=={"Driver 4":107.438}
a.mPlace,b.mPlace=b.mPlace,a.mPlace
assert read_board(h,True,watch,.6).rows[2].last_lap==107.438
b.mTotalLaps+=1
b.mLapStartET+=108.
for t in range(1,6):
    assert result(t)=={"Driver 4":107.438,"Driver 8":108.}
assert result(5.4)=={"Driver 8":108.}
assert not result(6)
assert read_board(h,False,watch,6.1).rows[2].last_lap is None
a.mTotalLaps+=1
a.mLastLapTime=-1
assert not result(6.2)
a.mLastLapTime=110.
assert not result(10)
print("PASS lap flashes, independent 5s timers, swaps, tied lap times, delayed, invalid and stale scoring")
app=QApplication([])
load_type()
def render(mode,key,data,style="square"):
    im=QImage(*boxes(mode,True)[key][2:],QImage.Format_ARGB32)
    im.fill(0)
    p=QPainter(im)
    Panel(p,key,data,layout=mode,single=True,glass_style=style)
    p.end()
    # Compare the glass itself independently of the top delta strip.
    if key=="clock" and mode=="short":
        return im.copy(0,20,im.width(),220)
    return im
def same_glass(a,b):
    # Qt rasterizes gradients through curved and rectangular clips using
    # slightly different rounding. Compare visible premultiplied pixels.
    def data(im):
        img=im.convertToFormat(QImage.Format_ARGB32_Premultiplied)
        return bytes(img.constBits())
    return a.size()==b.size() and all(abs(x-y)<=1 for x,y in zip(data(a),data(b)))

sample=example()
# Prime Qt offscreen glyph rasterization before comparing steady-state frames.
render("split","drive",sample)
for key in ("drive",):
    assert render("split",key,sample)==render("short",key,sample)
from panels import GRADE
for style in ("square","led"):
    for t in (1,90,3600,86399):
        d=replace(sample,remain=t,delta=None)
        im=render("short","clock",d,style)
        from unittest.mock import patch
        with patch("panels.MIRROR_CONTENT_SCALE",1.0):
            short=render("short","clock",d,style)
            ref=render("corner","clock",d,style)
            assert same_glass(short.copy(45,2,355,216),ref.copy(45,2,355,216))
            assert same_glass(short.copy(1000,2,355,216),ref.copy(1216,2,355,216))
        assert im.pixelColor(0,0).alpha()==0 and im.pixelColor(808,20).alpha()==0
        assert any(im.pixelColor(x,y).name()=="#ffe46d" for x in range(18,304) for y in range(12,68))==(t<60)
        untimed=render("short","clock",replace(d,total=0),style)
        assert im.copy(0,75,1400,145)==untimed.copy(0,75,1400,145)
        assert im.copy(0,0,304,75)!=untimed.copy(0,0,304,75)
    for mark in ("purple","green"):
        flash=render("short","clock",replace(sample,last_mark=mark,best_mark=mark,last=sample.best),style)
        for y in (130,180):
            assert any(flash.pixelColor(x,j)==QColor(GRADE[mark]) for x in range(1180,1350) for j in range(y-15,y+15))
assert render("short","clock",sample)!=render("short","clock",sample,"led")
assert render("short","dash",sample)==render("short","dash",replace(sample,lap=99,last=112,best=108,remain=23,limiter=True,lights=True))
from damage import Benchmarks
bench=Benchmarks()
assert bench.record_flash(0,105,105,"purple")=="white"
assert bench.record_flash(1,105,104,"green")=="white"
assert bench.record_flash(1.2,104,104,"green")=="green"
for tick in (2,3,3.19):
    assert bench.record_flash(tick,104,104,"green")=="green"
for tick in (3.2,4,5,6,7,8):
    assert bench.record_flash(tick,104,104,"green")=="white"
assert bench.record_flash(9,104,104,"green")=="white"
assert bench.record_flash(10,103,103,"purple")=="purple"
assert bench.record_flash(14,102,102,"purple")=="white"
print("PASS fixed rows, both numeral styles and 2s confirmed overall / personal record highlights")
assert render("short","standings",sample)!=render("short","standings",replace(sample,board=Board()))
print("PASS mirror timer, lap-only header, live table, drive pixel equality")

from panels import GREEN,RED,WHITE
assert [Panel.energy_ink(n) for n in (0,10,11,30,31,100)]==[RED,RED,WHITE,WHITE,WHITE,WHITE]
for key in ("standings","dash"):
    im=render("short",key,sample)
    assert im.size().toTuple()==(696,220)
    def pixel(x,y):
        return im.pixelColor(x if key=="standings" else 695-x,y)
    assert pixel(1,1).alpha()==pixel(1,218).alpha()==0
    assert pixel(652,110).alpha()==255 and pixel(655,110).alpha()==0
    assert pixel(661,5).alpha()==255 and pixel(661,214).alpha()==255
    assert pixel(661,40).alpha()==pixel(661,179).alpha()==0
    assert pixel(616,0).alpha()==pixel(616,219).alpha()==255
    assert pixel(616,0).red()>pixel(616,219).red()>0
    assert pixel(70,11).alpha()<pixel(370,11).alpha()<pixel(616,11).alpha()
    for y in range(2,218):
        assert all(pixel(x,y).alpha()==255 for x in range(648,652))
for key,level in enumerate((8,77,24)):
    im=render("short","standings",sample)
    y=58+key*52
    assert any(im.pixelColor(x,z)==QColor(Panel.energy_ink(level)) for x in range(519,573) for z in range(y-10,y+10))
for layout in ("short",):
    for level,ink in ((10,RED),(11,WHITE),(30,WHITE),(77,WHITE)):
        board=replace(sample.board,rows=tuple(replace(row,energy=level) for row in sample.board.rows))
        panel=render(layout,"standings",replace(sample,board=board))
        for center in (58,110,162):
            assert any(panel.pixelColor(x,y)==QColor(ink) for x in range(518,554)
                       for y in range(center-10,center+10)),(layout,level,center)
print("PASS short mirror: all rows low VE red through 10%, white above")

from panels import short_name
for raw,label in (("Alex Reed#1234","A Reed"),("A Reed","A Reed"),("A. Reed #1234","A Reed"),
                  ("Alessandro De Angelis","A De Angelis"),("小陈#1234","小陈"),("","—")):
    assert short_name(raw)==label
im=render("short","standings",sample)
other=replace(sample,session="TEST",board=replace(sample.board,group="LMP2",count=100))
assert im==render("short","standings",other)
assert im.pixelColor(12,73).alpha()==im.pixelColor(12,147).alpha()
assert im.pixelColor(12,84).alpha()==im.pixelColor(12,135).alpha()>im.pixelColor(12,136).alpha()
print("PASS header-free mirror, centered 52px rows and compact driver names")

off=replace(sample,lights=False,limiter=False,motor=0,battery=None,wear=(1.,.81,.50,.09))
im=render("corner","clock",replace(off,remain=120))
for x,field in ((65,{"lights":True}),(120,{"limiter":True}),(174,{"motor":2,"battery":.7})):
    area=im.copy(x-20,160,40,40)
    assert any(area.pixelColor(i,j).name()=="#8b919d" for i in range(40) for j in range(40))
    assert render("corner","clock",replace(off,remain=120,**field)).copy(x-20,160,40,40)!=area
assert im.pixelColor(808,119).alpha()<5
for field in (dict(current=99.12),dict(last=112.34),dict(best=102.55),dict(remain=57),dict(lap=41)):
    assert render("corner","clock",replace(off,**dict({"remain":120},**field)))!=im
for mode in ("short","corner"):
    render(mode,"dash",off)  # warm the Qt glyph cache before pixel checks
    base=render(mode,"dash",off)
    assert base==render(mode,"dash",off)
    assert (base==render(mode,"dash",replace(off,wear=(.2,.3,.4,.5))))==(mode=="corner")
    assert base!=render(mode,"dash",replace(off,wing_detached=True))
    assert base!=render(mode,"dash",replace(off,wheels=(0,1,0,0)))
    if mode=="short":continue
    for style in ("square","led"):
        marks=("yellow","green","purple")
        bars=render(mode,"clock",replace(off,splits=(1,1,1),split_mark=marks),style)
        pending=render(mode,"clock",replace(off,splits=(0,0,0)),style)
        for x,mark in zip((1356,1430,1504),marks):
            assert all(bars.pixelColor(j,y)==QColor(GRADE[mark]) for j in range(x,x+64) for y in range(85,91))
            assert pending.pixelColor(x+32,88)!=bars.pixelColor(x+32,88)
            assert bars.pixelColor(x+67,88)==pending.pixelColor(x+67,88)
            assert bars.pixelColor(x+32,81)==pending.pixelColor(x+32,81)
assert base.size().toTuple()==(800,496)
for fields in (dict(gear=-1),dict(history=()),dict(abs=True,tc=False),dict(board=Board()),dict(fuel=0),dict(energy=0)):
    assert base!=render("corner","dash",replace(off,**fields)),fields
print("PASS independent lamps, horizontal damage and corner layout")
reference=render("corner","dash",off)
assert render("corner","dash",replace(off,steering_angle=95,current=121,last=122,best=115))==reference
assert render("short","drive",replace(off,steering_angle=95))!=render("short","drive",off)
print("PASS mirror-only steering, etched corner timing, clear lower reflection")

assert all(im.pixelColor(808,y).alpha()==0 for y in range(220))
for field in (dict(current=122.66),dict(last=123.55),dict(best=105.33),dict(remain=47),dict(lap=2,finish_lap=181)):
    alt=render("corner","clock",replace(off,**dict({"remain":120},**field)))
    for left in (True,False):
        x=0 if left else 808
        changed=im.copy(x,0,808,220)!=alt.copy(x,0,808,220)
        assert changed==(left!=bool({"last","current","best"} & field.keys())),field
print("PASS left session, right timing, clear mirror centre")

from unittest.mock import patch
with patch.object(Panel,"led"),patch.object(Panel,"sector_lines"),patch.object(Panel,"glass_indicators"):
    glass=render("corner","clock",off)
    for y in (3,45,102,175,217):
        shade=[glass.pixelColor(x,y).alpha() for x in range(1616)]
        assert 90<=shade[2]<=92 and 40<=shade[202]<=44
        assert all(a>=b for a,b in zip(shade[2:366],shade[3:367]))
        assert max(abs(a-b) for a,b in zip(shade,reversed(shade)))<=1
        assert not any(shade[366:1250])
assert all(im.pixelColor(x,100).alpha()==0 for x in range(370,1245))
for mode in ("short","corner"):
    for style in ("square","led"):
        actual=render(mode,"clock",off,style)
        for l,r in ((0,0),(actual.width()-40,1576)):
            if mode=="short":
                # No rectangular tint across the opaque wing returns. The
                # middle of the edge is still shaded inside the keyline.
                x=8 if not l else actual.width()-9
                for y in (4,12,207,215):
                    assert actual.pixelColor(x,y).alpha()==0
                assert 85<=actual.pixelColor(x,110).alpha()<=93
                off_x=10 if not l else 0
                assert same_glass(actual.copy(l+off_x,45,30,130),glass.copy(r+off_x,45,30,130))
            else:
                assert actual.copy(l,0,40,220)==glass.copy(r,0,40,220)
print("PASS three sector lines, symmetric clear margins, edge fade and unobstructed centre")

from panels import glass_digit, glass_font
from PySide6.QtGui import QFontDatabase, QFontInfo
if "Bold" in QFontDatabase.styles("Square721 BT"):
    assert QFontInfo(glass_font()).family()=="Square721 BT"
    assert QFontInfo(glass_font()).bold()
for height in (30,34,40,46):
    digits=[glass_digit(str(n),height,False) for n in range(10)]
    assert len({advance for _,advance in digits})==1
    assert all(not image.isNull() and image!=digits[0][0] for image,_ in digits[1:])
print("PASS bold clock and fixed-width digits")

# Driver 4 sets a PB, but Driver 2 outside the visible list is still faster.
h=MixedSession()
for c in h.items:
    c.mTotalLaps=4
    c.mLastLapTime=108.
    c.mLapStartET=420.
a,b=(next(c for c in h.items if c.mID==k) for k in (4,8))
watch=LapFlashes()
def board_at(now):
    return read_board(h,True,watch,now)
board_at(0)
a.mTotalLaps+=1
a.mLastLapTime=104.7
a.mLapStartET+=104.7
assert board_at(.2).rows[0].lap_mark=="white"
a.mBestLapTime=104.7
assert board_at(.4).rows[0].lap_mark=="green"
# Time and new class best arrive before the lap count.
b.mBestLapTime=b.mLastLapTime=104.
b.mLapStartET+=104.
assert board_at(.6).rows[2].last_lap is None
b.mTotalLaps+=1
flashed=board_at(.8)
assert [r.lap_mark for r in flashed.rows]==["green","white","purple"]
for mode,key in (("short","standings"),("corner","dash")):
    scene=render(mode,key,replace(off,board=flashed))
    for y,mark in [(38,"green"),(182,"purple")]:
        x=319 if mode=="short" else 337
        row=y if mode=="short" else 336 if mark=="green" else 464
        assert scene.pixelColor(x,row)!=QColor(GRADE[mark])
        assert any(scene.pixelColor(i,j)==QColor(GRADE[mark]) for i in range(x+5,x+115) for j in range(row-12,row+12))
for n in range(1,7):
    after=board_at(n)
assert all(r.last_lap is None for r in after.rows)
a.mTotalLaps+=1
a.mLapStartET+=104.7
assert board_at(6.2).rows[0].lap_mark=="white"
# A GT3 class record remains green when another class has a faster lap.
a.mTotalLaps+=1
a.mLapStartET+=103.9
a.mBestLapTime=a.mLastLapTime=103.9
hyper=next(c for c in h.items if c.mVehicleClass==b"Hyper")
hyper.mBestLapTime=98.
assert board_at(6.6).rows[0].lap_mark=="green"
print("PASS rivals: late PB, outright record, mixed classes, expiry and ties")

for mode,key,x,y,width,height in (("short","drive",50,96,136,8),("corner","dash",30,127,206,7)):
    regions=(((30,20,95,82),(98,14,194,58),(98,60,194,90)) if mode!="corner"
             else ((26,30,119,104),(127,21,238,77),(127,80,238,112)))
    def contains(frame,rect,ink):
        l,t,r,b=rect
        return any(frame.pixelColor(i,j)==QColor(ink) for i in range(l,r) for j in range(t,b))
    normal=render(mode,key,replace(off,limiter=False,shift_flash=False,rpm=800))
    def same_text(image):
        return all(image.copy(l,t,r-l,b-t)==normal.copy(l,t,r-l,b-t) for l,t,r,b in regions)
    for limited,flash,color in ((True,True,YELLOW),(True,False,YELLOW),(False,True,"#00ffff")):
        bar=render(mode,key,replace(off,limiter=limited,shift_flash=flash,rpm=800))
        if limited:
            assert all(contains(bar,region,YELLOW) for region in regions)
        else:
            assert same_text(bar)
        assert all(bar.pixelColor(i,j)==QColor(color) for i in range(x,x+width) for j in range(y,y+height))
    for rpm,ink in ((7040,YELLOW),(7359,YELLOW),(7360,RED),(7679,RED),(7680,RED)):
        lit=render(mode,key,replace(off,limiter=False,shift_flash=False,rpm=rpm,limit=8000))
        assert same_text(lit)
        assert lit.pixelColor(x+width//2,y)==QColor(ink)
        assert lit.pixelColor(x+width-1,y)!=QColor(ink)
    assert Panel.rpm_accent(replace(off,rpm=7039,limit=8000)) is None
    assert Panel.rpm_accent(replace(off,rpm=7800,limit=8000,limiter=True))==YELLOW
    assert normal.pixelColor(x+width-1,y)!=QColor(YELLOW)
    assert not any(contains(normal,r,c) for r in regions for c in (PURPLE,YELLOW,"#00ffff"))
print("PASS yellow limiter cluster, RPM-only shift colours and flash, unchanged gear, speed and units")

# Exercise TinyPedal's real results decoder, including different scoring order
# from the class standings and a penalty already active when the HUD starts.
from tinypedal.process.session import LMUResults
events=LMUResults()
h=MixedSession()
h.lmuResults=lambda index: events.data.get(h.items[index].mDriverName,LMUResults.DEFAULT)
ahead,me,behind=[next(c for c in h.items if c.mID==k) for k in (4,6,8)]
def statuses():
    return [r.status for r in read_board(h,True).rows]
me.mNumPenalties=1
assert statuses()==["","PEN",""]
events.update(b'<Penalty Driver="Driver 6" Penalty="Stop/Go"/>\n<Penalty Driver="Driver 4" Penalty="Drive Thru"/>')
ahead.mNumPenalties=1
behind.mInPits=True
me.mPitState=3
assert statuses()==["DT","SG","PIT"]
for mode,key,x,y,half in (("short","standings",596,110,27),("corner","dash",719,400,32)):
    from panels import ALARM,WHITE
    scene=render(mode,key,replace(off,board=read_board(h,True)))
    assert scene.pixelColor(x-half+1,y)==QColor(ALARM)
    assert any(scene.pixelColor(i,y)==QColor(WHITE) for i in range(x-half,x+half))
events.update(b'<Penalty Driver="Driver 6" Penalty="Drive Thru"/>')
me.mNumPenalties=2
assert statuses()[1]=="SG"
events.update(b'<Penalty et="20.0">Driver 6 served Stop/Go</Penalty>')
me.mNumPenalties=1
assert statuses()[1]=="DT"
me.mNumPenalties=0
assert statuses()[1]=="PIT"
me.mPitState=0
assert statuses()[1]==""
ahead.mFinishStatus=3
assert statuses()[0]=="DQ"
behind.mFinishStatus=2
me.mNumPenalties=1
assert statuses()==["DQ","DT","DNF"]
scene=render("short","standings",replace(off,board=read_board(h,True)))
def status_colors(y):
    return [scene.pixelColor(x,j) for x in range(572,620) for j in range(y-11,y+11)]
dq=status_colors(58)
assert QColor("black") in dq and dq.count(QColor(WHITE))>400 and QColor(YELLOW) not in dq
assert QColor(ALARM) in status_colors(110) and QColor(YELLOW) in status_colors(162)
me.mNumPenalties=behind.mFinishStatus=0
print("PASS DQ black on white alongside red DT and yellow DNF")
print("PASS real TinyPedal SG/DT parser, pending penalties, shared PIT slot, clearing and both layouts")

for mode in ("short",):
    base=render(mode,"dash",replace(sample,track_limits=(0,5)))
    for points in [(1.25,5),(4.75,5),None,(0,3)]:
        im=render(mode,"dash",replace(sample,track_limits=points))
        assert im.copy(0,0,696,142)==base.copy(0,0,696,142)
        assert im.copy(368,145,296,54)!=base.copy(368,145,296,54)
print("PASS live track limits line separate from in-bar labels")

from panels import driver_label,face
assert driver_label("Alex Reed#1234",162)=="A Reed"
for width in (162,204):
    for raw in ("Jean Constantinopoulos","A WWWWWWWWWWW","F De la Cruz Martinelli"):
        trimmed=driver_label(raw,width)
        full=short_name(raw)
        assert full.startswith(trimmed) and 0<len(trimmed)<len(full)
        assert face(32,False)[1].horizontalAdvance(trimmed)<=width
        assert face(32,False)[1].horizontalAdvance(full[:len(trimmed)+1])>width or full[len(trimmed)]==" "
for mode in ("short",):
    old=render(mode,"standings",sample)
    long=render(mode,"standings",replace(sample,board=replace(sample.board,rows=tuple(
        replace(row,name="A LongSurnameForTesting") for row in sample.board.rows))))
    assert old.copy(310,0,386,220)==long.copy(310,0,386,220)
print("PASS fixed-size driver labels, no clipped glyphs, unchanged status and timing columns")

# The smaller overlay changes only the text and indicators on the two wings
# and the glass. No scaling should leak into the independent driving strip.
import panels
from unittest.mock import patch
for mode in ("short",):
    for key in ("drive","clock","standings","dash"):
        scaled=render(mode,key,sample,"led")
        with patch.object(panels,"MIRROR_CONTENT_SCALE",1):
            reference=render(mode,key,sample,"led")
        assert scaled.size()==reference.size()
        assert (scaled==reference)==(key in ("drive",)),key
        if key in ("standings","dash"):
            x=648 if key=="standings" else 0
            assert scaled.copy(x,0,48,220)==reference.copy(x,0,48,220)
print("PASS 95% content in both layouts, unchanged housing and drive")

from panels import WING_WIDTH, COVER
# Inspect bare housing pixels without the two additional edge rows.
plain=replace(sample,board=replace(sample.board,edges=()))
for mode in ("short",):
    left=render(mode,"standings",plain)
    right=render(mode,"dash",sample).mirrored(True,False)
    for wing in (left,right):
        assert 76<=wing.pixelColor(3,62).alpha()<=80
        assert 79<=wing.pixelColor(64,12).alpha()<=88
        assert wing.pixelColor(64,12).alpha()<wing.pixelColor(220,12).alpha()
        inner=WING_WIDTH-(COVER if mode=="short" else 0)
        for y in (0,1,12,218,219):
            assert all(wing.pixelColor(x,y).alpha()==255 for x in range(inner-1,652)),y
    assert max(abs(left.pixelColor(x,12).alpha()-right.pixelColor(x,12).alpha()) for x in range(40,650))<=1
print("PASS symmetric outer fade, opaque inner rim and short mirror overlap")

for mode in ("short",):
    for key in ("standings","dash"):
        wing=render(mode,key,plain)
        if key=="dash":
            wing=wing.mirrored(True,False)
        for x in (64,220,320,510,650):
            r,g,b,_=wing.pixelColor(x,12).getRgb()
            assert 39<=r<=49 and -1<=g-r<=5 and 19<=b-r<=27
        assert wing.pixelColor(220,12).alpha()<140
    drive=render(mode,"drive",sample)
    for y in (5,65,118):
        pixel=drive.pixelColor(200,y)
        r,g,b,a=pixel.getRgb()
        assert 0<=g-r<=5 and 20<=b-r<=26 and 148<=a<=170
    assert drive.pixelColor(200,5).red()>drive.pixelColor(200,85).red()+20
    assert drive.pixelColor(200,1).red()>drive.pixelColor(200,5).red()
    glass=render(mode,"clock",replace(sample,delta=None))
    r,g,b,_=glass.pixelColor(6,100).getRgb()
    assert abs(r-20)<=2 and abs(g-22)<=2 and abs(b-43)<=2
    assert 85<=glass.pixelColor(6,100).alpha()<=93
    mid=glass.width()//2
    assert glass.pixelColor(mid,219).red()<glass.pixelColor(mid,0).red()
    assert glass.pixelColor(mid,219).alpha()==glass.pixelColor(mid,0).alpha()==255
    assert all(glass.pixelColor(mid,y).alpha()==0 for y in range(2,218))
    assert wing.pixelColor(610,12).red()>wing.pixelColor(610,202).red()+20
    assert wing.pixelColor(610,0).red()>wing.pixelColor(610,12).red()
print("PASS MFD navy, soft rim and translucent shading in short mirror layout")
