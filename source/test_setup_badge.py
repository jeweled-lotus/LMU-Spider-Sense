# GPL-3.0-or-later
from unittest.mock import patch
from types import SimpleNamespace as NS
from concurrent.futures import ThreadPoolExecutor
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt,QRect
from PySide6.QtGui import QImage,QPainter
from setup_badge import badge_path, badge_text, paint_badge, setup_edge, SetupBadge
from grid import GridPlan, garage_race
from telemetry import LapCounter

info=NS(mSession=10,mGamePhase=9,mInRealtime=False,mLapDist=5780.64,
        mTrackName=b"Monza",mEndET=5.,mNumVehicles=1)
car=NS(mTotalLaps=0,mFinishStatus=0,mIsPlayer=True,mDriverName=b"A",
       mVehicleName=b"B",mEstimatedLapTime=112.80)
feed=GridPlan()
with ThreadPoolExecutor(1) as worker,patch("grid.fetch_limits",return_value=(600,0)),patch("grid.qualifying_pace",return_value=None):
    feed.sample(0,worker,info,car)
    worker.submit(lambda:None).result(timeout=2)
    plan=feed.sample(1,worker,info,car)
    assert LapCounter.projection(None,info,car,1,-1,plan)==5.3
    info.mGamePhase=3
    assert LapCounter().update(1,None,info,car,0,0,1,-1,-1,plan)==(0,5.3)
    info.mInRealtime=True
    assert not garage_race(info,car)
    info.mGamePhase=5
    assert feed.sample(2,worker,info,car) is None
    info.mGamePhase=9
    info.mInRealtime=False
    car.mTotalLaps=1
    assert feed.sample(3,worker,info,car) is None
    car.mTotalLaps=0
    info.mSession=1
    assert feed.sample(4,worker,info,car) is None
print("PASS pre-race menu and grid share projection, suppress practice and racing")

app=QApplication([])
for scale in (.5,2/3,1):
    def strip(x,y,w,h):
        im=QImage(round(750*scale),round(24*scale),QImage.Format_ARGB32)
        im.fill(Qt.black)
        p=QPainter(im)
        p.scale(scale,scale)
        p.fillRect(QRect(x,y,w,h),Qt.white)
        p.end()
        return im
    assert abs(setup_edge(strip(232,8,188,8))-.56)<.004
    for x,y,w,h in ((0,8,140,8),(230,0,190,24),(235,8,4,8),(0,0,750,24)):
        assert setup_edge(strip(x,y,w,h)) is None
print("PASS active setup underline at 1080p, 1440p and 2160p, ignore other tabs and solid backgrounds")
assert badge_text(5.4,"zh")=="5.4 LAPS"
assert badge_text(6,"en")=="6 LAPS"
for lang in ("zh","en"):
    w,path=badge_path(badge_text(5.4,lang))
    im=QImage(w,76,QImage.Format_ARGB32_Premultiplied)
    im.fill(0)
    p=QPainter(im)
    paint_badge(p,w,path)
    p.end()
    assert im.pixelColor(20,38).alpha()>230
    assert sum(im.pixelColor(x,y).alpha()==0 for x in range(24,w-24) for y in range(12,64))>500
badge=SetupBadge()
with patch("setup_badge.find_setup",side_effect=(2615,None,2615)):
    area=(0,0,3840,2160)
    badge.sync(area,5.4,"zh",0)
    assert badge.isVisible() and badge.x()==2657 and badge.y()==767
    assert badge.windowFlags() & Qt.WindowTransparentForInput
    badge.sync(area,5.4,"zh",.3)
    assert not badge.isVisible()
    badge.sync(area,5.4,"en",.6)
    assert badge.isVisible() and badge.label=="5.4 LAPS"
    badge.sync(None,None,"en",.61)
    assert not badge.isVisible()
print("PASS glyph alpha cutouts in both languages, position, click-through and hide on tab switch")

from setup_badge import setup_rect,find_setup
for width,height in ((1920,1080),(2560,1440),(3840,2160),(3440,1440)):
    area=(80,40,width,height)
    scale=min(width/3840,height/2160)
    basic=True
    def sample(rect):
        img=QImage(rect.size(),QImage.Format_ARGB32)
        img.fill(Qt.black)
        p=QPainter(img)
        if rect.y()==setup_rect(area,1820,111,750,24).y():
            p.fillRect(setup_rect(area,2051,119,188,8).translated(-rect.topLeft()),Qt.white)
        elif rect.y()==setup_rect(area,670,272,600,24).y() and basic:
            p.fillRect(setup_rect(area,880,280,105,8).translated(-rect.topLeft()),Qt.white)
        else:
            for a,b in heading:
                p.fillRect(setup_rect(area,a,783,b,44).translated(-rect.topLeft()),Qt.white)
            if badge.isVisible():
                p.fillRect(badge.geometry().translated(-rect.topLeft()),Qt.white)
        p.end()
        return img
    with patch('setup_badge.sample_strip',side_effect=sample):
        for lang,heading,end in (("zh",[(2432,43),(2479,43),(2526,42),(2573,42)],2615),
                                 ("en",[(2432,155),(2602,165)],2767)):
            for now in (1.,1.4):
                badge.sync(area,5.4,lang,now)
                assert badge.isVisible()
                assert abs(badge.x()-(80+width/2+(end+42-1920)*scale))<2
                assert abs(badge.y()+badge.height()/2-(40+805*scale))<1
                assert badge.y()+badge.height()<40+872*scale
            badge.sync(None,None,lang,1.5)
        basic=False
        assert find_setup(area) is None
print("PASS Virtual Energy alignment, repeat reads, slider clearance and Basic-only gate at four resolutions")

with patch("setup_badge.find_setup",return_value=2615) as locate, \
        patch("setup_badge.setup_from_watch",side_effect=[None,8.1]) as fetch:
    area=(0,0,3840,2160)
    badge.sync(area,None,"zh",2.)
    badge.pending.result(timeout=2)
    badge.sync(area,None,"zh",2.3)
    assert not badge.isVisible()
    badge.sync(area,None,"zh",3.3)
    badge.pending.result(timeout=2)
    badge.sync(area,None,"zh",3.6)
    assert badge.isVisible() and badge.label=="8.1 LAPS"
    badge.sync(area,5.4,"zh",3.9)
    assert badge.worker is None and badge.label=="5.4 LAPS"
    locate.return_value=None
    badge.sync(area,None,"zh",4.2)
    assert not badge.isVisible() and badge.fallback is None
    assert fetch.call_count==2
print("PASS asynchronous fallback, retry, native handover and cleanup on tab exit")
