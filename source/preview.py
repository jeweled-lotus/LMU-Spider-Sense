"""Render anonymized sample telemetry for the README, without LMU assets."""
from dataclasses import replace
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QColor, QImage, QPainter, QLinearGradient
from panels import Panel, boxes
from telemetry import example

app=QApplication([])
data=example()
names=("A Price","M Reed","J Grant")
board=replace(data.board,edges=tuple(replace(r,brand="") for r in data.board.edges),rows=tuple(replace(row,brand="",name=name)
                                    for row,name in zip(data.board.rows,names)))
data=replace(data,board=board)
image=QImage(3000,470,QImage.Format_ARGB32)
painter=QPainter(image)
gradient=QLinearGradient(0,0,0,470)
gradient.setColorAt(0,QColor("#646464"))
gradient.setColorAt(.55,QColor("#474747"))
gradient.setColorAt(1,QColor("#292929"))
painter.fillRect(image.rect(),gradient)
rects=boxes("short",True,True)
for key in ("standings","dash","clock","drive"):
    x,y,w,h=rects[key]
    if key=="drive":
        x,y=1602,310
    painter.save()
    painter.translate(x-420,y+18)
    painter.setClipRect(0,0,w,h)
    Panel(painter,key,data,140,"short",True,True,None,"led")
    painter.restore()
painter.end()
assert image.save(str(Path(__file__).parent/"docs"/"preview.png"))
