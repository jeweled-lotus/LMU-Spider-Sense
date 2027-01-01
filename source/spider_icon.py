# GPL-3.0-or-later
"""Spider Sense tray glyph and multi-resolution Windows icon resource."""
from PySide6.QtCore import Qt,QRectF,QPointF,QBuffer,QIODevice
from PySide6.QtGui import QImage,QPainter,QColor,QPolygonF,QPixmap,QIcon
from pathlib import Path
import struct

# LMU site palette, shared by tray and Windows shell resources.
NAVY = "#000833"
RED = "#FF1D43"
SIZES=(16,20,24,28,32,36,40,48,64,96,128,256)

def glyph(size):
    im=QImage(size*4,size*4,QImage.Format_ARGB32_Premultiplied)
    im.fill(Qt.transparent)
    p=QPainter(im)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size/16,size/16)
    small=size<=24
    p.setBrush(QColor(NAVY))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(QRectF(0,0,64,64),14,14)
    p.setBrush(QColor(RED))
    if small:
        from PySide6.QtGui import QPen
        p.setPen(QPen(QColor(RED),.85,Qt.SolidLine,Qt.FlatCap,Qt.BevelJoin))
    for x in (1,-1):
        for y in (1,-1):
            p.save()
            p.translate(32,32)
            p.scale(x,y)
            def stroke(points):
                p.drawPolygon(QPolygonF([QPointF(u,v) for u,v in points]))
            stroke([(1.65,2.0),(15,14.05),(15,25.3),(11,21.5),(11,15.95),(1.65,7.1)])
            stroke([(6.6,0),(23.7,6.65),(26,16.6),(20.1,9.85),(9.2,2.3)])
            p.restore()
    p.end()
    return im.scaled(size,size,Qt.IgnoreAspectRatio,Qt.SmoothTransformation)

def icon():
    result=QIcon()
    for pixels in SIZES:
        result.addPixmap(QPixmap.fromImage(glyph(pixels)))
    return result

def build_icon():
    header=struct.pack("<HHH",0,1,len(SIZES))
    images=bytearray()
    for n in SIZES:
        buf=QBuffer()
        buf.open(QIODevice.WriteOnly)
        if not glyph(n).save(buf,"PNG"):
            raise RuntimeError("Could not encode icon")
        data=bytes(buf.data())
        offset=6+16*len(SIZES)+len(images)
        header+=struct.pack("<BBBBHHII",n%256,n%256,0,0,1,32,len(data),offset)
        images.extend(data)
    Path(__file__).with_name("spider.ico").write_bytes(header+images)

if __name__=="__main__":
    build_icon()
