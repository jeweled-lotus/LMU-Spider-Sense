# GPL-3.0-or-later
"""Small click-through estimate beside the Virtual Energy heading in Basic setup."""
import re
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath
from PySide6.QtWidgets import QApplication, QWidget
from panels import face
from grid import setup_from_watch


def setup_rect(area,left,top,width,height):
    # LMU centres its garage panels, including on ultrawide displays.
    x,y,w,h=area
    scale=min(w/3840,h/2160)
    return QRect(round(x+w/2+(left-1920)*scale),round(y+top*scale),
                 round(width*scale),max(6,round(height*scale)))


def setup_edge(image):
    """Right edge of the expected tab underline as a fraction of the sampled strip."""
    if image.isNull() or image.width()<100 or image.height()<5:
        return None
    gray=image.convertToFormat(QImage.Format_Grayscale8)
    w,h=gray.width(),gray.height()
    stride=gray.bytesPerLine()
    buf=bytes(gray.constBits())
    for j in (h//2,h//2-1,h//2+1):
        row=buf[j*stride:j*stride+w]
        for match in re.finditer(rb"[\xd0-\xff]+",row):
            a,b=match.span()
            if not (.16*w<=a<=.49*w and .10*w<=b-a<=.49*w and b<.94*w):
                continue
            # Ignore large white panels, popups and the centred Timing tab.
            if all(buf[k*stride+(a+b)//2]<190 for k in (0,h-1)):
                return b/w
    return None


def sample_strip(r):
    screen=QApplication.screenAt(r.center())
    if screen is None or not screen.geometry().contains(r):
        return QImage()
    local=r.translated(-screen.geometry().topLeft())
    return screen.grabWindow(0,local.x(),local.y(),local.width(),local.height()).toImage()


def heading_end(image):
    """Find the end of the first text run, independent of the game language."""
    if image.isNull():
        return None
    gray=image.convertToFormat(QImage.Format_Grayscale8)
    w,h=gray.width(),gray.height()
    stride=gray.bytesPerLine()
    buf=bytes(gray.constBits())
    # Stop at a blank wider than word spacing but narrower than our 42 px
    # margin. This also excludes the badge itself on subsequent frames.
    end=0
    for x in range(w):
        if x-end>w*(.05 if end else .11):
            break
        if max(buf[x::stride])>=192:
            end=x+1
    return end/w if .14*w<=end<.95*w else None


def find_setup(area):
    # Avoid placing the estimate over controls on other setup subpages.
    for left,top,width in ((1820,111,750),(670,272,600)):
        if setup_edge(sample_strip(setup_rect(area,left,top,width,24))) is None:
            return None
    heading=setup_rect(area,2410,777,600,56)
    end=heading_end(sample_strip(heading))
    if end is None:
        return None
    return heading.x()+end*heading.width()


def badge_text(laps,lang):
    value=str(laps) if isinstance(laps,int) else f"{laps:.1f}"
    return f"{value} LAP" if float(value)==1 else f"{value} LAPS"


def badge_path(text):
    font,_=face(41,"圈" in text)
    letters=QPainterPath()
    letters.addText(0,0,font,text)
    letters.setFillRule(Qt.WindingFill)
    bounds=letters.boundingRect()
    width=round(bounds.width()+60)
    letters.translate(width/2-bounds.center().x(),38-bounds.center().y())
    return width,letters


def paint_badge(p,width,letters):
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(243,244,248,246))
    p.drawRoundedRect(QRectF(0,0,width,76),13,13)
    p.setCompositionMode(QPainter.CompositionMode_Clear)
    p.fillPath(letters,Qt.black)


class SetupBadge(QWidget):
    def __init__(self):
        super().__init__(None,Qt.Tool|Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint|
                         Qt.WindowTransparentForInput|Qt.WindowDoesNotAcceptFocus|Qt.NoDropShadowWindowHint)
        for attr in (Qt.WA_TranslucentBackground,Qt.WA_TransparentForMouseEvents,Qt.WA_ShowWithoutActivating):
            self.setAttribute(attr)
        self.setWindowTitle("Spider Sense · Setup")
        self.label=""
        self.next_check=0.
        self.worker = self.pending = self.fallback = None
        self.next_fetch = 0.

    def reset_lookup(self):
        if self.worker:
            self.worker.shutdown(wait=False, cancel_futures=True)
            self.worker = self.pending = self.fallback = None
            self.next_fetch = 0.

    def lookup(self, now):
        # Only a confirmed setup page without a usable shared-memory estimate
        # needs a worker. Discard its data as soon as the tab or session closes.
        if self.worker is None:
            self.worker = ThreadPoolExecutor(1, thread_name_prefix="LMU-setup")
        if self.pending and self.pending.done():
            self.fallback = self.pending.result()
            self.pending = None
            self.next_fetch = now + (3. if self.fallback else .8)
        if not self.pending and now >= self.next_fetch:
            self.pending = self.worker.submit(setup_from_watch)
        return self.fallback

    def sync(self,area,laps,lang,now):
        if not area:
            self.reset_lookup()
            self.next_check=0.
            self.hide()
            return
        if now<self.next_check:
            return
        self.next_check=now+.18
        edge=find_setup(area)
        if edge is None:
            self.reset_lookup()
            self.hide()
            return
        if laps:
            self.reset_lookup()
        else:
            laps=self.lookup(now)
        if not laps:
            self.hide()
            return
        label=badge_text(laps,lang)
        if self.label!=label:
            self.label=label
            self.span,self.letters=badge_path(label)
            self.update()
        rect=setup_rect(area,2410,767,self.span,76)
        rect.moveLeft(round(edge+42*min(area[2]/3840,area[3]/2160)))
        self.setGeometry(rect)
        if not self.isVisible():
            self.show()

    def paintEvent(self,event):
        p=QPainter(self)
        try:
            p.scale(self.width()/self.span,self.height()/76)
            paint_badge(p,self.span,self.letters)
        finally:
            p.end()
