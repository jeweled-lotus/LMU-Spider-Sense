# GPL-3.0-or-later
"""Input-transparent peripheral lights."""
import time
from PySide6.QtCore import Qt, QRectF, QTimer
from PySide6.QtGui import QColor, QPainter, QRadialGradient
from PySide6.QtWidgets import QWidget

from proximity import EdgeState


def projection(path,w,h):
    """Distance from the nearest corner and tangential spread in screen space."""
    p=abs(path)
    if p>=1:
        return (p-1)*h,1.
    # Preserve the original centre and corner velocities per screen height.
    # Spread excess width through the middle of the sweep, easing both joins.
    ratio=max(1.,w/(h*16/9))
    t=p+(1-1/ratio)*p*(1-p)*(2*p-1)
    spread=1+min(.42,(ratio-1)*.38)*4*p*(1-p)
    return (t-1)*w/2,spread


class SideLight(QWidget):
    def __init__(self,edge):
        super().__init__(None, Qt.Tool|Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint|
                         Qt.WindowTransparentForInput|Qt.WindowDoesNotAcceptFocus|Qt.NoDropShadowWindowHint)
        for attr in (Qt.WA_TranslucentBackground,Qt.WA_ShowWithoutActivating,Qt.WA_TransparentForMouseEvents):
            self.setAttribute(attr)
        self.edge=edge  # -1 left, +1 right, 0 bottom
        self.blooms=[]

    def render_edge(self, area, states):
        x,y,w,h=area
        # Each strip sees the same continuous path unfolded around its
        # corner. The part past the corner is drawn on the adjoining strip.
        # Fixed small windows avoid allocating a full-screen 4K surface.
        old=self.blooms
        self.blooms=[]
        side=self.edge
        if side:
            width=min(round(w),max(1,round(.236*h)))
            bounds=(round(x+w)-width if side>0 else round(x),round(y),width,round(h))
        else:
            depth=max(1,round(.182*h))
            bounds=(round(x),round(y+h)-depth,round(w),depth)
        for s in states:
            if s.brightness<.009:
                continue
            along,spread=projection(s.path,w,h)
            if side:
                if side*s.path<=0:
                    continue
                center=h-along
                radius=h*(.22+.215*s.size)
                depth=h*(.092+.14*s.size)
                if center-radius>=h:
                    continue
            else:
                center=w+along if s.path>0 else -along
                radius=h*(.29+.25*s.size)*spread
                depth=h*(.080+.098*s.size)
                if center+radius<=0 or center-radius>=w:
                    continue
            self.blooms.append((center,radius,depth,s.opacity()))
        if not self.blooms:
            if self.isVisible():
                self.hide()
            return
        if self.geometry().getRect()!=bounds:
            self.setGeometry(*bounds)
            self.update()
        elif self.isVisible():
            # Repaint both footprints so a fast lateral move leaves no trail.
            for center,radius,_,_ in old+self.blooms:
                rect=(QRectF(0,center-radius,self.width(),radius*2) if side else
                      QRectF(center-radius,0,radius*2,self.height()))
                self.update(rect.toAlignedRect())
        if not self.isVisible():
            self.show()

    def paintEvent(self,event):
        p=QPainter(self)
        try:
            p.setPen(Qt.NoPen)
            for center,radius,depth,alpha in self.blooms:
                p.save()
                if self.edge:
                    p.translate(self.width() if self.edge>0 else 0,center)
                    p.scale(-self.edge*depth,radius)
                else:
                    p.translate(center,self.height())
                    p.rotate(-90)
                    p.scale(depth,radius)
                # Diffuse wash, inner reflection and narrow rim. Keep white
                # at every stop so fading never darkens the scene.
                for width,length,power in ((1.,1.,.68),(.44,.78,.76),(.075,.49,.98)):
                    p.save()
                    p.scale(width,length)
                    glow=QRadialGradient(0,0,1)
                    for offset,f in ((0,1),(.22,.84),(.52,.35),(.78,.073),(1,0)):
                        glow.setColorAt(offset,QColor(255,255,255,round(255*power*alpha*f)))
                    p.setBrush(glow)
                    p.drawRect(QRectF(0,-1,1,2))
                    p.restore()
                p.restore()
        finally:
            p.end()


class Sides:
    def __init__(self):
        self.lights=tuple(SideLight(edge) for edge in (-1,1,0))
        self.states={}
        self.timer=QTimer()
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self.animate)
        self.targets={}
        self.area=None
        self.sample_time=0.
        self.restack=None

    def reset(self):
        self.timer.stop()
        self.states.clear()
        self.targets.clear()
        self.area=None
        for light in self.lights:
            if light.isVisible():
                light.hide()
            light.blooms=[]

    def update(self,area,signals,now):
        self.area=area
        self.targets={s.slot:s for s in signals if s is not None}
        self.sample_time=now
        if self.targets and not self.timer.isActive():
            self.advance(now)
            self.timer.start(16)

    def animate(self):
        self.advance(time.monotonic())

    def advance(self,now):
        if self.area is None or now-self.sample_time>.25:
            self.reset()
            return
        for slot,signal in self.targets.items():
            if slot not in self.states:
                self.states[slot]=EdgeState()
            self.states[slot].step(signal,now)
        for slot,state in list(self.states.items()):
            if slot not in self.targets:
                state.step(None,now)
                if state.brightness<.009:
                    del self.states[slot]
        if not self.states:
            self.reset()
            return
        before=tuple(light.isVisible() for light in self.lights)
        for light in self.lights:
            light.render_edge(self.area,self.states.values())
        if self.restack and before!=tuple(light.isVisible() for light in self.lights):
            self.restack(now)
