"""Record feedback only changes the LAST and BEST digits."""
from dataclasses import replace
from PySide6.QtGui import QImage,QPainter
from PySide6.QtWidgets import QApplication
from damage import Benchmarks
from panels import ACTIVE,Panel,boxes
from telemetry import example

app=QApplication([])
assert "alerts" not in ACTIVE and "alerts" not in boxes("short",True)
b=Benchmarks()
assert b.record_flash(0,111,111,"purple")=="white" and b.record_at is None
assert b.record_flash(.2,111,109.23,"green")=="white" and b.record_at is None
assert b.record_flash(.4,109.23,109.23,"green")=="green" and b.record_at==.4
for t in (.5,1,2,3,4,5,6,7,8):
    assert b.record_flash(t,109.23,109.23,"purple")==("purple" if t<2.4 else "white")
    assert b.record_at==.4
assert b.record_flash(9,109.23,109.23,"purple")=="white"
assert b.record_flash(9.4,109,109,"purple")=="purple" and b.record_at==9.4
assert b.record_flash(14,109,109,"purple")=="white" and b.record_at is None
print("PASS single confirmation, score lag, grade change, expiry and no replay")

d=replace(example(),current=2.41,last=109.23,best=109.23)
assert d.last_mark==d.best_mark=="white"
def draw(scale,data=d):
    w,h=boxes("short",True)["clock"][2:]
    im=QImage(round(w*scale),round(h*scale),QImage.Format_ARGB32_Premultiplied)
    im.fill(0)
    p=QPainter(im)
    p.scale(im.width()/w,im.height()/h)
    try:
        Panel(p,"clock",data,140,"short",True,True,None,"led")
    finally:
        p.end()
    return im

for zoom in (.5,2/3,1):
    live=draw(zoom)
    assert live==draw(zoom,replace(d,field_record=("Rival",97.),warnings=("Low fuel",),traffic=("pit","BMW")))
    for mark,ink in (("green","#3be17c"),("purple","#d15aff")):
        data=replace(d,last_mark=mark,best_mark=mark)
        image=draw(zoom,data)
        # The live lap timer and sectors must stay visible and unchanged.
        y=round(120*zoom)
        x=round(1140*zoom)
        assert image.copy(0,0,image.width(),y)==live.copy(0,0,image.width(),y)
        assert image.copy(0,0,x,image.height())==live.copy(0,0,x,image.height())
        assert image!=draw(zoom,replace(data,current=4.41))
        for center in (150,198):
            assert any(image.pixelColor(i,j).name()==ink for i in range(round(1180*zoom),round(1350*zoom))
                       for j in range(round((center-18)*zoom),round((center+18)*zoom)))
print("PASS white by default, only LAST and BEST highlight, live timer unobstructed at three scales")

for scale in (.5,2/3,1):
    base=draw(scale)
    for code in ("fuel","energy","both"):
        alert=draw(scale,replace(d,range_message=code))
        gutter=round(400*scale)
        edge=alert.width()-gutter
        assert alert!=base
        assert alert.copy(0,0,gutter,base.height())==base.copy(0,0,gutter,base.height())
        assert alert.copy(edge,0,gutter,base.height())==base.copy(edge,0,gutter,base.height())
        assert alert.copy(0,0,alert.width(),round(140*scale))==base.copy(0,0,base.width(),round(140*scale))
    assert draw(scale,replace(d,range_light="both"))==base
print("PASS grid alerts clear timers, view and delta, icons alone never draw a message")
