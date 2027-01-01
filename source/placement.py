"""HUD placement in screen-independent coordinates. Normal windows always pass through clicks."""
import ctypes as C
from ctypes import wintypes as W
from PySide6.QtCore import Qt,QPoint,QRect,QRectF
from PySide6.QtGui import QColor,QPainter,QPen
from PySide6.QtWidgets import QWidget,QMenu,QPushButton
from panels import boxes, MIRROR_RETURN, MIRROR_MODES

MOVABLE = ("row",)
GROUPS={"row":("drive","pedals"),"mfd":("dash",),"clock":("clock",),"standings":("standings",)}


def bounded(v,maximum):
    return max(0,min(v,max(0,maximum)))


def snapped(x,span,pad,tolerance):
    """Snap each axis separately, including both axes in a corner."""
    center=span/2
    if tolerance>0:
        if x<=pad+tolerance:
            return min(center,pad)
        if x>=span-pad-tolerance:
            return max(center,span-pad)
        if abs(x-center)<=tolerance:
            return center
    return bounded(x,span)


def storage_group(group,variant):
    if variant=="corner" and group=="mfd":
        return "corner_mfd"
    if variant=="short" and group not in ("row",):
        return "short_"+group
    if group=="clock" and variant=="corner":
        return "corner_clock"
    if group=="mfd":
        return {"above":"mfdAbove","split":"mfdSplit"}.get(variant,group)
    return group


def physical_bounds(widget):
    """Snap both edges only after converting the target to native pixels."""
    r=widget.target
    screen=widget.screen().geometry()
    dpr=widget.devicePixelRatioF()
    origin=W.POINT()
    if not C.windll.user32.ClientToScreen(W.HWND(int(widget.winId())),C.byref(origin)):
        return r.translated(-widget.x(),-widget.y())
    def edge(pos,base,actual):
        return (base+round((pos-base)*dpr)-actual)/dpr
    if getattr(widget,"snap_edges",False):
        # Round both absolute edges once, keeping the seam closed at fractional DPI.
        x=edge(r.x(),screen.x(),origin.x)
        y=edge(r.y(),screen.y(),origin.y)
        return QRectF(x,y,edge(r.x()+r.width(),screen.x(),origin.x)-x,
                      edge(r.y()+r.height(),screen.y(),origin.y)-y)
    return QRectF(edge(r.x(),screen.x(),origin.x),edge(r.y(),screen.y(),origin.y),
                  round(r.width()*dpr)/dpr,round(r.height()*dpr)/dpr)


def rectangles(area,zoom,variant,single,enabled,prefs,targets=None):
    ox,oy,vw,vh=area
    scale=min(vw/3840,vh/2160)
    dims=boxes(variant,single,variant=="corner" or (enabled["drive"] and enabled["pedals"]))
    result={}
    outer={}
    for group,names in GROUPS.items():
        if variant=="corner" and group=="row":
            continue
        if group=="clock" and variant not in MIRROR_MODES+("corner",):
            continue
        if group=="standings" and variant not in MIRROR_MODES:
            continue
        k=scale if group=="clock" else scale*zoom
        visible=[dims[n] for n in names if enabled[n]] or [dims[n] for n in names]
        l=min(r[0] for r in visible)
        t=min(r[1] for r in visible)
        w=max(r[0]+r[2] for r in visible)-l
        h=max(r[1]+r[3] for r in visible)-t
        # The short mirror must cover the full glass height even at 80% zoom.
        ky=scale if variant=="short" and group in ("standings","mfd") else k
        sx,sy=vw-w*k,vh-h*ky
        if variant in MIRROR_MODES and group in ("standings","mfd"):
            # Anchor the body, not the curved corner masks, to the mirror.
            if group=="standings":
                x=vw/2+(l+w-MIRROR_RETURN-1920)*scale-(w-MIRROR_RETURN)*k
            else:
                x=vw/2+(l+MIRROR_RETURN-1920)*scale-MIRROR_RETURN*k
            y=t*scale
        elif variant=="corner" and group=="mfd":
            x=sx-40*scale
            y=sy-40*scale
        elif group=="clock":
            x=sx/2
            y=t*scale
        elif group=="row":
            x=sx/2
            y=vh/2+236*scale
        elif variant in ("above","split"):
            # Keep the lower edge 4 design pixels above the game MFD at every zoom.
            x=l*scale
            y=vh-(2160-t-h)*scale-h*k
        else:
            # The stock MFD ends at x=840 and y=2120. Zoom only the extension.
            x=844*scale+(l-844)*k
            y=vh-40*scale-(2120-t)*k
        for axis in ('x','y'):
            key=f'placement/{storage_group(group,variant)}/{axis}'
            if group in MOVABLE and prefs is not None and prefs.contains(key):
                ratio=prefs.value(key,type=float)
                if axis=='x':
                    x=sx*ratio
                else:
                    y=sy*ratio
        x=ox+bounded(x,sx)
        y=oy+bounded(y,sy)
        def rect(u,v,a,b):
            return QRect(round(u),round(v),round(u+a)-round(u),round(v+b)-round(v))
        if targets is not None:
            targets[group]=QRectF(x,y,w*k,h*ky)
        outer[group]=rect(x,y,w*k,h*ky)
        for name in names:
            u,v,a,b=dims[name]
            result[name]=rect(x+(u-l)*k,y+(v-t)*ky,a*k,b*ky)
    return result,outer


class Grip(QWidget):
    def __init__(self,host,group):
        super().__init__(None,Qt.Tool|Qt.WindowDoesNotAcceptFocus|Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint|Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setCursor(Qt.OpenHandCursor)
        self.host=host
        self.group=group
        self.anchor=None
        self.setWindowTitle("Spider Sense · Move "+{"row":"Inputs","mfd":"Car status","clock":"Mirror clock","standings":"Standings"}[group])

    def paintEvent(self,e):
        painter=QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setBrush(QColor(255,255,255,2))
        painter.setPen(QPen(QColor("#aaffffff" if self.underMouse() else "#43ffffff"),1,Qt.DashLine))
        radius=self.height()/2-1 if self.group=="row" else 0
        bounds=physical_bounds(self) if self.group!="row" else QRectF(self.rect())
        painter.drawRoundedRect(bounds.adjusted(.5,.5,-.5,-.5),radius,radius)
        painter.end()

    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton:
            self.anchor=e.globalPosition().toPoint()-self.host.areas[self.group].topLeft()
            self.setCursor(Qt.ClosedHandCursor)
            e.accept()

    def mouseMoveEvent(self,e):
        if self.anchor is not None and e.buttons() & Qt.LeftButton:
            target=e.globalPosition().toPoint()-self.anchor
            self.host.place_group(self.group,target,not (e.modifiers() & Qt.ShiftModifier))
            e.accept()

    def mouseReleaseEvent(self,e):
        self.anchor=None
        self.setCursor(Qt.OpenHandCursor)
        self.host.settings.sync()
        if e.button()==Qt.RightButton:
            self.options(e.globalPosition().toPoint())

    def options(self,pos):
        menu=QMenu(self)
        local=self.host.local
        for title,m in (("水平居中","x"),("垂直居中","y"),("屏幕居中","xy")):
            menu.addAction(local(title),lambda checked=False,mode=m:self.host.center_group(self.group,mode))
        menu.addSeparator()
        menu.addAction(local("重置位置"),lambda:self.host.restore_positions(self.group))
        menu.addAction(local("锁定位置"),lambda:self.host.locked.setChecked(True))
        menu.exec(pos)

    def keyPressEvent(self,e):
        if e.key()==Qt.Key_Escape:
            self.host.locked.setChecked(True)

    def closeEvent(self,e):
        self.host.locked.setChecked(True)
        e.accept()


class ConfirmLock(QPushButton):
    """One click completes editing without giving focus to another window."""
    def __init__(self,host):
        super().__init__("Confirm && Lock")
        self.setWindowFlags(Qt.Tool|Qt.WindowDoesNotAcceptFocus|Qt.FramelessWindowHint|
                            Qt.WindowStaysOnTopHint|Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFocusPolicy(Qt.NoFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName("Confirm and lock HUD positions")
        self.setWindowTitle("Spider Sense · Confirm positions")
        self.host=host
        self.clicked.connect(lambda:host.locked.setChecked(True))

    def dock_top(self,area):
        x,y,w,h=area
        factor=max(1,min(w/1920,h/1080,1.6))
        width=min(w,round(180*factor))
        self.setGeometry(x+(w-width)//2,y+round(8*factor),width,round(40*factor))

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        unit=self.height()/40
        p.scale(unit,unit)
        w=self.width()/unit
        p.setPen(QPen(QColor("#c7cfda"),1))
        p.setBrush(QColor("#202832" if self.isDown() else "#394451" if self.underMouse() else "#141920"))
        p.drawRoundedRect(QRectF(.5,.5,w-1,39),10,10)
        p.setPen(QPen(QColor("#3be17c"),2.5,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
        p.drawLine(16,20,21,25)
        p.drawLine(21,25,30,15)
        font=self.font()
        zh=self.host.lang=="zh"
        font.setFamily("Microsoft YaHei UI" if zh else "Segoe UI")
        font.setPixelSize(16)
        font.setBold(True)
        p.setFont(font)
        p.setPen(Qt.white)
        p.drawText(QRectF(36,0,w-46,40),Qt.AlignCenter,"确认并锁定" if zh else "Confirm & Lock")
        p.end()

    def closeEvent(self,event):
        self.host.locked.setChecked(True)
        event.accept()


class Positioning:
    def init_positions(self):
        self.grips={key:Grip(self,key) for key in MOVABLE}
        self.confirm=ConfirmLock(self)
        self.last_view=None
        self.edit_area=None
        self.areas={}
        self.locked.toggled.connect(lambda checked:self.toggle_edit(not checked))
        self.enabled.toggled.connect(self.toggle_display)
        self.locked.setEnabled(self.enabled.isChecked() and self.trace.isChecked())

    def toggle_display(self,on):
        self.settings.setValue("display",on)
        self.hide_at=0
        self.locked.setEnabled(on and self.trace.isChecked())
        if not on:
            self.locked.setChecked(True)
        self.settings.sync()
        self.tick()

    def toggle_edit(self,on):
        self.hide_at=0
        self.layout=None
        if on:
            self.edit_area=self.last_view
        else:
            self.confirm.hide()
            for grip in self.grips.values():
                grip.hide()
            self.settings.sync()
        self.tick()

    def reflow(self):
        area,zoom,variant,single,switches=self.layout
        self.confirm.dock_top(area)
        active=dict(switches)
        targets={}
        geo,self.areas=rectangles(area,zoom,variant,single,active,self.settings,targets)
        # Transparent guard pixel on each side for fractional Qt scaling.
        for group,key in (("mfd","dash"),("clock","clock"),("standings","standings")):
            if group in targets:
                self.widgets[key].snap_edges=variant in MIRROR_MODES and group in ("standings","mfd","clock")
                self.widgets[key].target=targets[group]
                # The top delta strip starts at the viewport edge. Its guard
                # pixel must not spill onto the monitor above the game.
                pad_top=0 if key=="clock" and variant in MIRROR_MODES else -1
                panel=targets[group].toAlignedRect().adjusted(-1,pad_top,1,1)
                geo[key]=panel
                if group in self.grips:
                    self.grips[group].target=targets[group]
                    self.grips[group].setGeometry(panel)
        if "row" in self.areas:
            self.grips["row"].setGeometry(self.areas["row"])
        for key,w in self.widgets.items():
            w.variant=variant
            w.single=single
            w.joined=active["drive"] and active["pedals"]
            if key in geo:
                w.setGeometry(geo[key])
                w.update()
            else:
                w.hide()
        for key,w in self.grips.items():
            if key not in self.areas:
                w.hide()
            w.update()

    def show_controls(self):
        for key,grip in self.grips.items():
            if key in self.areas and not grip.isVisible():
                grip.show()
                grip.raise_()
        if not self.confirm.isVisible():
            self.confirm.show()
            self.confirm.raise_()

    def place_group(self,key,pos,snap):
        if key not in MOVABLE:
            return
        ox,oy,vw,vh=self.layout[0]
        scale=min(vw/3840,vh/2160)
        r=self.areas[key]
        for axis,delta,span in (('x',pos.x()-ox,vw-r.width()),('y',pos.y()-oy,vh-r.height())):
            v=snapped(delta,span,40*scale,max(10,36*scale) if snap else 0)
            self.settings.setValue(f"placement/{storage_group(key,self.layout[2])}/{axis}",v/span if span>0 else 0)
        self.reflow()

    def center_group(self,key,mode):
        if key not in MOVABLE:
            return
        for axis in mode:
            self.settings.setValue(f"placement/{storage_group(key,self.layout[2])}/{axis}",.5)
        self.settings.sync()
        self.reflow()

    def restore_positions(self,key=None):
        if key:
            if key not in MOVABLE:
                return
            self.settings.remove("placement/"+storage_group(key,self.layout[2]))
        else:
            for group in MOVABLE:
                self.settings.remove("placement/"+storage_group(group,self.layout[2]))
        self.settings.sync()
        if self.layout:
            self.reflow()
