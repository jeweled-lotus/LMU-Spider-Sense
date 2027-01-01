"""Integrated mirror delta. Verify signs, colours and actual lit pixels."""
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QPainter,QImage,QColor
from panels import Panel,GREEN,RED,boxes,ACTIVE,delta_value,delta_extent,segment_path
from telemetry import example
from dataclasses import replace
app=QApplication([])
assert "delta" not in ACTIVE
for mode in ("short",):
    w,h=boxes(mode,True)["clock"][-2:]
    mid=w//2
    def draw(dt,sector=1):
        img=QImage(w,h,QImage.Format_ARGB32_Premultiplied)
        img.fill(0)
        p=QPainter(img)
        try:
            Panel(p,"clock",replace(example(),delta=dt,sector=sector),140,mode,True,True,None,"led")
        finally:
            p.end()
        return img
    empty=draw(None)
    assert draw(-.24,sector=0)==draw(-.24,sector=2)
    assert h==240 and empty.pixelColor(mid,10).alpha()==0
    for dt in (float("nan"),float("inf")):
        assert draw(dt)==empty
    for raw,ink in ((-.24,GREEN),(.24,RED)):
        im=draw(raw)
        assert im.pixelColor(mid-184,10)==QColor(ink)
        assert im.pixelColor(mid,10)!=QColor(ink)
        assert any(im.pixelColor(x,y)==QColor(ink) for x in range(mid-100,mid+100) for y in range(30,66))
        assert im.copy(0,80,w,160)==empty.copy(0,80,w,160)
        sign=1 if raw>0 else -1
        full=draw(sign*3)
        assert full.pixelColor(mid,10).alpha()>120
        assert full.pixelColor(mid,239)==empty.pixelColor(mid,239)
        assert sum(full.pixelColor(mid,y)==QColor(ink) for y in range(20))==11
        assert full.copy(0,0,390,100)==empty.copy(0,0,390,100)
        for sec in (2.995,3,3.01,69.54,184.06):
            dt=sign*sec
            assert delta_value(dt)==sign*max(3,sec)
            assert delta_extent(delta_value(dt))==1
            image=draw(dt)
            assert image.copy(0,0,w,20)==full.copy(0,0,w,20)
            assert (image.copy(mid-140,20,280,59)==full.copy(mid-140,20,280,59))==(sec<=3)
        for amount in (.24,.5,1,2,3):
            pic=draw(amount*sign)
            pixels=[x for x in range(w) if pic.pixelColor(x,10)==QColor(ink)]
            assert pixels[0]==mid-200 and abs(pixels[-1]-(mid-200+400*delta_extent(amount)))<=3
    assert segment_path("+",32)[0].boundingRect().height()>segment_path("-",32)[0].boundingRect().height()
print("PASS signed LED mirror delta, stable three-second rightward scale and no standalone overlay")

from panels import glass_digit
digit=glass_digit("4",32,False,"led","red")[0]
colors=[digit.pixelColor(x,y) for x in range(digit.width()) for y in range(digit.height())]
assert QColor(RED) in colors
assert not any(c.green()>55 or c.blue()>55 for c in colors if c.alpha()>10)
print("PASS vivid red LED without glow, unobstructed lap digits and bar above mirror")
