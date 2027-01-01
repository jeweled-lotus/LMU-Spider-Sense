# GPL-3.0-or-later. TinyPedal LMU Mono, revised 2026-12-27.
import os
import re
from math import isfinite
from brands import logos
from rank_motion import static_rows
from functools import lru_cache
from pathlib import Path
from PySide6.QtCore import Qt, QRectF, QPointF, QTextBoundaryFinder
from PySide6.QtGui import (
    QPainter,
    QBrush,
    QImage,
    QFont,
    QFontDatabase,
    QColor,
    QFontMetricsF,
    QPen,
    QPainterPath,
    QTransform,
    QLinearGradient,
    QPolygonF,
)
from telemetry import ShiftCue, unit

# Reference swatches sampled from the user's stock LMU HUD captures.
# Only accents are coloured. Use white for measurements and neutral controls.
WHITE = "#ffffff"
BLACK = "#000000"
STEEL = "#d8ffffff"


# Approximate the navy seen through the factory MFD over asphalt and dark trim.
# Keep the tint independent of alpha so the short mirror still masks its edges.
MFD_NAVY = (20, 22, 43)


def mfd_tint(alpha, lift=0):
    return QColor(*(channel+lift for channel in MFD_NAVY), min(255, round(alpha)))


GREEN = "#3be17c"  # warm tyre
# Bright red for marks on navy. Solid warning badges need a deeper
# companion shade to keep small white lettering legible.
RED = "#ff1818"
ALARM = "#bd3546"
YELLOW = "#ffd400"
BLUE = "#3f7abe"   # NRG
FUEL = "#f3657e"
# Intermediate damage and fastest-sector accents have no direct sample.
ORANGE = "#ff881f"
PURPLE = "#d15aff"
RULE = "#55ffffff"
GRADE = dict(red=RED,white=WHITE, green=GREEN, yellow=YELLOW, purple=PURPLE)
DIM = "#d8ffffff"
ABS_DOT = BLUE
TC_DOT = YELLOW
CENTER = {
    "pedals": (1690,1450,460,120),
    "drive": (1730,1316,380,124),
}
LAYOUTS = {
    "A": dict(CENTER, timing=(3000,1624,800,242), state=(3000,1878,392,242), range=(3404,1878,396,242)),
    "B": dict(CENTER, timing=(844,1624,416,176), state=(844,1802,416,204), range=(844,2008,416,112)),
    "C": dict(CENTER, timing=(3000,1624,800,242), range=(3000,1866,800,254), state=(3200,1866,400,254)),
}
TRACE_WIDTH = 208
SIDE_WIDTH = 214
ROW = dict(drive=(1920-SIDE_WIDTH-TRACE_WIDTH//2,1316,2*SIDE_WIDTH+TRACE_WIDTH,124),
           pedals=(1920-TRACE_WIDTH//2-24,1316,TRACE_WIDTH+48,124))
ROWS = {v:dict(items, **ROW) for v,items in LAYOUTS.items()}
SOLO = {v:dict(items, drive=CENTER["drive"]) for v,items in ROWS.items()}

ACTIVE = ("drive","pedals","dash","clock","standings")
DASH = (844,1624,416,496)
# The three-line chat ends at 1488, the stock MFD begins at 1624.
ABOVE = COMPACT = (40,1492,800,128)
DELTA_WIDTH = 400
DELTA_HEIGHT = 11
# The curved glass masks include a small bleed over the stock 2px rim.
MIRROR_RETURN = 48
# The native right panel starts one pixel further out than the left.
GLASS_LEFT, GLASS_RIGHT, GLASS_RADIUS = 5, 4, 40
WING_WIDTH = 648
WING_RADIUS = 50
MIRROR_CONTENT_SCALE = .95
GLASS = (1112,20,1616,220)
COVER = 108
MIRROR_MODES = ("short",)
SHORT = dict(ROW,
             standings=(1112+COVER-WING_WIDTH,20,WING_WIDTH+MIRROR_RETURN,220),
             dash=(2729-COVER-MIRROR_RETURN,20,WING_WIDTH+MIRROR_RETURN,220),
             clock=(GLASS[0]+COVER,0,GLASS[2]-2*COVER,GLASS[1]+GLASS[3]))
INSET = 18
CAR_SCALE = .60
COMPACT_SCALE = .43

CORNER = dict(dash=(3000,1624,800,496),clock=GLASS)

@lru_cache(None)
def boxes(variant, single, joined=True):
    if variant=="corner":
        return CORNER
    if variant=="short":
        return SHORT
    base="B" if variant in ("above","split") else variant
    dims=(ROWS if joined else SOLO)[base] if single else LAYOUTS[base]
    return dict(dims, dash={"above":ABOVE,"split":COMPACT}.get(variant,DASH))

BOXES = LAYOUTS["A"].copy()
# Keep the normal range green and preserve the continuous thermal scale.
STOPS = [(t,QColor(c).getRgb()[:3]) for t,c in
         ((45,"#254d94"),(73,BLUE),(82,GREEN),(95,GREEN),(103,YELLOW),(110,ORANGE),(120,RED))]


def tyre_colour(temp):
    if temp is None:
        return "#858b96"
    for (a,ca),(b,cb) in zip(STOPS, STOPS[1:]):
        if temp<=b:
            t=unit((temp-a)/(b-a))
            return QColor(*(round(x+(y-x)*t) for x,y in zip(ca,cb))).name()
    return QColor(*STOPS[-1][1]).name()


@lru_cache(1)
def load_type():
    if "Microsoft YaHei UI" not in QFontDatabase.families():
        # Offscreen Qt does not enumerate the normal Windows font collection.
        for name in ("msyh.ttc","msyhbd.ttc"):
            path=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"/name
            if path.is_file():
                QFontDatabase.addApplicationFont(str(path))
    return QFontDatabase.addApplicationFont(str(Path(__file__).with_name("Roboto.ttf")))


@lru_cache(128)
def face(size, cn):
    load_type()
    f = QFont("Microsoft YaHei UI" if cn else "Roboto")
    f.setPixelSize(size)
    f.setWeight(QFont.Bold)
    f.setKerning(False)
    f.setHintingPreference(QFont.PreferNoHinting)
    return f, QFontMetricsF(f)


def chrono(x):
    if not 0 <= x < 3600000:
        return "—"
    m, s = divmod(int(x + 0.0001), 60)
    return f"{m // 60}:{m % 60:02d}:{s:02d}" if m >= 60 else f"{m:02d}:{s:02d}"


@lru_cache(maxsize=256)
def short_name(raw):
    """Compact race display only; preserve the scoring name and vehicle ID."""
    name = re.sub(r"\s*#\d+$", "", raw.strip()) or raw.strip()
    parts = name.split()
    if len(parts) < 2 or not parts[0][0].isalpha():
        return name or "—"
    return " ".join([parts[0][0].upper(), *parts[1:]])


@lru_cache(512)
def driver_label(raw, width, size=32):
    """Trim to complete characters, leaving the leaderboard font unchanged."""
    name = short_name(raw)
    font, metrics = face(size, bool(re.search(r"[\u4e00-\u9fff]", name)))
    if metrics.horizontalAdvance(name) <= width:
        return name
    graphemes = QTextBoundaryFinder(QTextBoundaryFinder.Grapheme, name)
    data = name.encode("utf-16-le")
    result = ""
    while (pos := graphemes.toNextBoundary()) > 0:
        candidate = data[:2*pos].decode("utf-16-le")
        if metrics.horizontalAdvance(candidate) > width:
            break
        result = candidate
    return result.rstrip()


def lap_count(d):
    target = d.finish_lap
    if target is None:
        return f"{d.lap}/—"
    if isinstance(target, float):
        return f"{d.lap}/{target:.1f}"
    return f"{d.lap}/{target}"


def lap_time(x):
    if not 0 < x < 6000:
        return "—"
    m, cs = divmod(int(x*100+0.500000001),6000)
    return f"{m}:{cs // 100:02d}.{cs % 100:02d}"


def delta_value(seconds):
    """Round the signed readout. Only delta_extent limits the bar to 3 s."""
    if seconds is None or not isfinite(seconds):
        return None
    cs = int(abs(seconds)*100+0.500000001)
    return (-cs if seconds < 0 else cs)/100


def delta_extent(seconds):
    """Fraction of the line. Give small changes more room."""
    n=abs(seconds)
    if n<=.5:
        return .8*n
    if n<=1:
        return .4+.4*(n-.5)
    return min(1.,.6+.2*(n-1))


@lru_cache(1)
def glass_font():
    # Use the local Square 721 Bold face, with the existing bundled font
    # as a fallback on PCs without Square 721.
    load_type()
    if "Bold" in QFontDatabase.styles("Square721 BT"):
        font=QFontDatabase.font("Square721 BT","Bold",60)
    else:
        font=QFont("Roboto")
        font.setWeight(QFont.Bold)
    font.setPixelSize(140)
    font.setKerning(False)
    font.setHintingPreference(QFont.PreferNoHinting)
    return font


@lru_cache(48)
def glass_outline(ch):
    path=QPainterPath()
    path.addText(QPointF(0,0),glass_font(),ch)
    path.setFillRule(Qt.WindingFill)
    return path


@lru_cache(32)
def glass_metrics(height):
    scale=height/glass_outline("0").boundingRect().height()
    widest=max(glass_outline(c).boundingRect().width() for c in "0234589")
    return min(widest*scale+height*.105,height*.79)


def square_path(ch,height):
    ref=glass_outline("H" if ch.isalpha() else "0").boundingRect()
    scale=height/ref.height()
    outline=glass_outline(ch)
    box=outline.boundingRect()
    if ch.isalpha():
        advance=min(height*.96,box.width()*scale+height*.11)
    else:
        advance={":":height*.405,".":height*.36,"/":height*.62}.get(ch,glass_metrics(height))
    space=.16 if ch in ":." else .115 if ch.isdigit() else .078
    sx=min(scale,(advance-height*space)/max(box.width(),1))
    pad=10
    tr=QTransform()
    tr.translate(pad+advance/2,pad+height/2)
    tr.scale(sx,scale)
    tr.translate(-box.center().x(),-ref.center().y())
    path=tr.map(outline)
    path.setFillRule(Qt.WindingFill)
    return path,advance


def segment_path(ch,height):
    # 16% stroke, bevelled ends and a narrow unlit gap at each junction.
    if ch not in "0123456789.:—+-":
        return square_path(ch,height)
    advance=height*{":":.405,".":.36}.get(ch,.81)
    path=QPainterPath()
    path.setFillRule(Qt.WindingFill)
    if ch in "+-":
        path.addRect(QRectF(-.295,-.074,.59,.148))
        if ch=="+":
            path.addRect(QRectF(-.074,-.295,.148,.59))
    elif ch in ".:":
        for y in ((-.205,.205) if ch==":" else (.412,)):
            path.addEllipse(QPointF(0,y),.088,.088)
    else:
        mask=64 if ch=="—" else (63,6,91,79,102,109,125,7,127,111)[int(ch)]
        for i,(x,y) in enumerate(((0,-.42),(.26,-.21),(.26,.21),(0,.42),(-.26,.21),(-.26,-.21),(0,0))):
            if not (mask & (1<<i)):
                continue
            vertical=i in (1,2,4,5)
            length=.195 if vertical else .245
            z=length-.08
            pts=[(-length,0),(-z,-.08),(z,-.08),(length,0),(z,.08),(-z,.08)]
            if vertical:
                pts=[(-v,u) for u,v in pts]
            path.addPolygon(QPolygonF([QPointF(x+u,y+v) for u,v in pts]))
            path.closeSubpath()
    tr=QTransform()
    tr.translate(10+advance/2,10+height/2)
    tr.scale(height,height)
    return tr.map(path),advance


# Each frame reuses lit glyphs. Digits have equal advance in both faces.
@lru_cache(384)
def glass_digit(ch,height,amber=False,style="square",mark="white"):
    path,advance=(segment_path if style=="led" else square_path)(ch,height)
    pad=10
    im=QImage(int(advance)+1+pad*2,height+pad*2,QImage.Format_ARGB32_Premultiplied)
    im.fill(0)
    p=QPainter(im)
    p.setRenderHint(QPainter.Antialiasing)
    accent=GRADE.get(mark) if mark in ("green","purple","red") else None
    if mark!="red":
        glow=QColor(accent or ("#ffad18" if amber else WHITE))
        for stroke,alpha in ((16,13),(10,28),(6,48),(3,76)):
            glow.setAlpha(alpha)
            p.strokePath(path,QPen(glow,stroke,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
    p.strokePath(path,QPen(QColor("#c0000000"),2.2,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
    p.fillPath(path,QColor(accent or ("#ffe46d" if amber else "#ffffff")))
    p.end()
    return im,advance

# Share the same lighting profile across the rounded strip and mirror.
RIM_LIGHT = ((0,88),(.12,52),(.44,23),(.78,16),(1,40))
RIM_WIDTH = 1.35
FACE_LIGHT = ((0,29,.92),(.22,10,.95),(.62,0,.98),(.93,-6,.94),(1,3,.93))


def edge_light(y, height):
    grad=QLinearGradient(0,y,0,y+height)
    for stop,alpha in RIM_LIGHT:
        grad.setColorAt(stop,QColor(255,255,255,alpha))
    return grad


@lru_cache(4)
def wing_finish(w,h,opacity):
    """Apply vertical lighting before the lateral alpha mask. Both ends reuse this texture."""
    img=QImage(w+MIRROR_RETURN,h,QImage.Format_ARGB32_Premultiplied)
    img.fill(0)
    p=QPainter(img)
    try:
        fill=QLinearGradient(0,0,0,h)
        for stop,lift,_ in FACE_LIGHT:
            fill.setColorAt(stop,mfd_tint(255,lift))
        p.fillRect(img.rect(),fill)
        # Opaque underneath the entire overlap with the original mirror.
        edge=round(opacity*.55)
        fade=(w-COVER/.8-6)/w
        mask=QLinearGradient(0,0,w,0)
        for i in range(33):
            t=i/32
            density=.24*t+.76*t**4*(5-4*t)
            mask.setColorAt(t*fade,QColor(0,0,0,round(edge+(255-edge)*density)))
        p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        p.fillRect(img.rect(),mask)
    finally:
        p.end()
    return img


def mirror_opening(w,h,inset=1):
    # The shade and the sliding record share the same unscaled glass edge.
    glass=QPainterPath()
    glass.addRoundedRect(QRectF(GLASS_LEFT+inset,1+inset,w-GLASS_LEFT-GLASS_RIGHT-2*inset,h-2-2*inset),
                         GLASS_RADIUS-inset,GLASS_RADIUS-inset)
    return glass


GRID_WARNINGS = {
    "fuel": (("pump",), "预计燃油不足", "Not enough fuel"),
    "energy": (("bolt",), "预计能量不足", "Not enough energy"),
    "both": (("pump","bolt"), "预计油电不足", "Not enough fuel & energy"),
}


class Panel:
    def __init__(self, p, key, d, opacity=140, layout='A', single=False, joined=True, canvas_width=None, glass_style="square", poses=None,slide=None,language="en"):
        self.language=language
        self.slide=slide
        self.glass_style=glass_style
        self.p = p
        self.panel_key = key
        self.corner = layout=="corner"
        self.mirror = layout in MIRROR_MODES
        self.instruments = self.corner or self.mirror
        self.split = layout=="split" or self.instruments
        self.wide = layout=="above" or self.split
        self.variant = "B" if self.wide else layout
        self.combined = single and joined
        if (key=="clock" and not self.instruments) or (key=="standings" and not self.mirror):
            return
        if self.combined and key=="pedals":
            return  # The drive widget paints the entire row, including the centered plot.
        _, _, w, h = boxes(layout,single,joined)[key]
        if canvas_width is not None:
            w = canvas_width
        self.w, self.h = w, h
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.setClipRect(QRectF(0,0,w,h))
        if self.corner and key=="dash":
            self.corner_panel(d,opacity)
            p.restore()
            return
        if self.mirror and key in ("standings","dash"):
            if key=="dash":
                p.translate(MIRROR_RETURN,0)
            self.w=WING_WIDTH
            self.mirror_frame(key=="standings",opacity)
            if key=="standings":
                self.standings(d,poses)
            else:
                self.inset_contents(self.w/2, self.h/2)
                self.mirror_status(d)
            p.restore()
            return
        if key == "drive":
            self.surface(0,0,w,h,min(208,opacity+(28 if self.combined else 26)),h/2-1)
        elif key == "pedals":
            self.surface(0,0,w,h,min(208,opacity+18),0)
        elif key=="clock":
            pass  # No surface behind the windscreen readout.
        elif key=="dash":
            self.rect(0,0,w,h,QColor(0,0,0,min(255,opacity+52)))
        elif layout=="B" and key in ("timing","state","range"):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0,0,0,opacity+18))
            p.drawRect(QRectF(0,0,w,h))
            if key!="range":
                self.rect(0,h-1,w,1,RULE)
        elif layout=="C" and key=="timing":
            self.surface(0,0,w,h+48,opacity,42)
            self.rect(24,h-1,w-48,1,"#4affffff")
        elif layout=="C" and key=="range":
            p.save()
            cut = QPainterPath()
            cut.addRect(QRectF(0,0,200,h))
            cut.addRect(QRectF(600,0,200,h))
            p.setClipPath(cut,Qt.IntersectClip)
            self.surface(0,-48,w,h+48,opacity,42)
            p.restore()
            self.rect(199,26,1,h-52,"#38ffffff")
            self.rect(600,26,1,h-52,"#38ffffff")
        elif layout=="C" and key=="state":
            self.surface(-200,-48,800,h+48,opacity,42)
        else:
            self.surface(0,0,w,h,opacity,0)
        getattr(self,key)(d)
        p.restore()

    def surface(self,x,y,w,h,opacity,r):
        # A broad reflection at the top and a narrow lower lip give the
        # strip definition over both dark dashboards and sunlit asphalt.
        fill = QLinearGradient(0,y,0,y+h)
        for t,lift,strength in FACE_LIGHT:
            fill.setColorAt(t,mfd_tint(opacity*strength,lift))
        shape=QPainterPath()
        shape.addRoundedRect(QRectF(x+1,y+1,w-2,h-2),r,r)
        self.p.fillPath(shape,fill)
        self.p.strokePath(shape,QPen(QColor(5,7,16,130),2))
        self.p.strokePath(shape,QPen(edge_light(y,h),RIM_WIDTH))

    def text(self, x, y, s, size=30, color=WHITE, align="left", width=0):
        s = str(s)
        cn = any("\u4e00" <= c <= "\u9fff" for c in s)
        f, fm = face(size, cn)
        while width and fm.horizontalAdvance(s) > width and size > 14:
            size -= 1
            f, fm = face(size, cn)
        off = {"left": 0, "right": 1, "center": 0.5}[align]
        self.p.setFont(f)
        if color==RED or self.panel_key=="drive" or (self.mirror and ((self.panel_key=="standings" and color!=BLACK) or
                            (self.panel_key=="dash" and y>150 and x>300))):
            # Local contrast over bright skies, without darkening the entire wing.
            self.p.setPen(QColor(0,0,0,175))
            self.p.drawText(QPointF(x-fm.horizontalAdvance(s)*off,
                                   y+(fm.ascent()-fm.descent())/2+1),s)
        self.p.setPen(QColor(color))
        self.p.drawText(
            QPointF(x - fm.horizontalAdvance(s) * off, y + (fm.ascent() - fm.descent()) / 2 - 1), s
        )

    def rect(self, x, y, w, h, c):
        self.p.fillRect(QRectF(x, y, w, h), QColor(c))

    def pill(self, x, y, w, h, r, c):
        self.p.setPen(Qt.NoPen)
        self.p.setBrush(QColor(c))
        self.p.drawRoundedRect(QRectF(x, y, w, h), r, r)

    def poly(self, pts, color):
        self.p.setPen(Qt.NoPen)
        self.p.setBrush(QColor(color))
        self.p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in pts]))

    def line(self, pts, c, w):
        pen = QPen(QColor(c), w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        self.p.setPen(pen)
        self.p.setBrush(Qt.NoBrush)
        self.p.drawPolyline(QPolygonF([QPointF(x, y) for x, y in pts]))

    def gauge(self, x, w, val, color, top=19, bot=165, ticks=4, active=False):
        tint = QColor(color)
        tint.setAlpha(142 if active else 44)
        self.rect(x-1,top-1,w+2,bot-top+2,"#26ffffff")
        self.rect(x,top,w,bot-top,mfd_tint(81,-8))
        self.rect(x,top,w,bot-top,tint)
        if val is not None:
            height=unit(val)*(bot-top)
            self.rect(x,bot-height,w,height,color)
        if ticks==5:
            for i in range(1,5):
                self.rect(x,top+(bot-top)*i/5-1,w,2,"#37000000")

    def pedals(self, d, inset=None):
        # Leave equal room either side of the trace, even with fractional DPI scaling.
        lo = inset if inset is not None else SIDE_WIDTH if self.combined else 24
        # Inset the line centre by half the pen so the painted edge meets the bar.
        stroke=4.
        half_pen=stroke/2 if self.combined else 0
        right, top, bot = self.w-lo, INSET+half_pen, self.h-INSET-half_pen
        if not self.combined:
            top,bot=self.h/2-44,self.h/2+44
        def level(v):
            return bot - (bot-top)*unit(v)
        curves=[]
        for j,c,value in [(1,GREEN,d.gas),(2,RED,d.brake)]:
            path = QPainterPath()
            first = None
            for row in d.history:
                if row[0] >= 0:
                    break
                x = lo + (right-lo)*unit(1+row[0]/6)
                if first is None:
                    first = x
                    path.moveTo(x, level(row[j]))
                else:
                    path.lineTo(x, level(row[j]))
            y = level(value)
            if first is not None:
                path.lineTo(right, y)
                q = QPainterPath(path)
                q.lineTo(right,bot)
                q.lineTo(first,bot)
                q.closeSubpath()
                grad = QLinearGradient(0, top, 0, bot)
                tint = QColor(c)
                tint.setAlpha(89)
                grad.setColorAt(0,tint)
                tint.setAlpha(9)
                grad.setColorAt(1,tint)
                self.p.fillPath(q,grad)
            curves.append((path,c,y))
        # Brake is drawn last and owns the full stroke wherever inputs coincide.
        for path,c,y in curves:
            self.p.strokePath(path,QPen(QColor(12,13,14,96),stroke+1.4,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
        for path,c,y in curves:
            self.p.strokePath(path,QPen(QColor(c),stroke,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
            self.pill(right-4,y-4,8,8,4,c)
        # Highlight intervention samples on the exact traces. Space continuous runs so the line remains legible.
        for chan,flag,dot in [(2,3,ABS_DOT),(1,4,TC_DOT)]:
            prev=-100
            for row in d.history:
                if len(row)<=flag or not row[flag] or not -6<=row[0]<=0:
                    continue
                x=lo+(right-lo)*(1+row[0]/6)
                if x-prev<14:
                    continue
                self.dot(x,level(row[chan]),dot,5)
                prev=x

    def dot(self,x,y,c,r):
        self.pill(x-r-1.4,y-r-1.4,2*r+2.8,2*r+2.8,r+1.4,"#e7000000")
        self.pill(x-r,y-r,2*r,2*r,r,c)

    @staticmethod
    def rpm_accent(d):
        # Limiter overrides even the cyan flash phase.
        if d.limiter:
            return YELLOW
        if d.shift_flash:
            return "#00ffff"
        if d.limit>0 and d.rpm>=ShiftCue.SAFE*d.limit:
            return RED if d.rpm>=ShiftCue.REDLINE*d.limit else YELLOW
        return None

    def rpm_bar(self,d,x,y,width,height):
        accent=self.rpm_accent(d)
        if d.limiter or d.shift_flash:
            self.rect(x,y,width,height,accent)
            return
        ratio=unit(d.rpm/d.limit) if d.limit>0 else 0
        self.rect(x,y,width,height,"#49ffffff" if not self.corner else "#46ffffff")
        self.rect(x,y,width*ratio,height,accent or WHITE)

    def drive(self,d):
        if self.combined:
            self.pedals(d)
        accent=YELLOW if d.limiter else None
        self.text(66,52,{-1:"R",0:"N"}.get(d.gear,d.gear),78,accent or WHITE,"center",74)
        self.text(146,36,f"{d.speed:.0f}",44,accent or WHITE,"center",94)
        self.text(146,73,"km/h",23,accent or DIM,"center",94)
        # Keep the entire lower-left corner inside the same inset as the wheel.
        radius=self.h/2-INSET
        bottom=self.h-INSET-2
        start=round(self.h/2-(radius**2-(bottom-self.h/2)**2)**.5)+1
        span=186-start
        self.rpm_bar(d,start,bottom-8,span,8)
        # Highlight the entire track without losing the actual pedal position.
        rim_x = self.w-self.h/2
        self.gauge(rim_x-124,24,d.brake,ABS_DOT if d.abs else RED,INSET,self.h-INSET,ticks=0,active=d.abs)
        self.gauge(rim_x-88,24,d.gas,TC_DOT if d.tc else GREEN,INSET,self.h-INSET,ticks=0,active=d.tc)
        self.wheel(rim_x,self.h/2,d.steering_angle)

    def wheel(self,x,y,angle):
        p=self.p
        p.save()
        p.translate(x,y)
        p.rotate(angle)
        p.scale((self.h/2-INSET)/46.5,(self.h/2-INSET)/46.5)
        p.setBrush(mfd_tint(70,-3))
        p.setPen(QPen(QColor(WHITE),9))
        p.drawEllipse(QPointF(0,0),42,42)
        for side in (-1,1):
            self.poly([(side*41,-8),(side*9,-11),(side*5,9),(side*26,1),(side*40,0)],WHITE)
        self.poly([(-10,7),(10,7),(5,40),(-5,40)],WHITE)
        self.pill(-15,-15,30,30,15,WHITE)
        self.pill(-6,-6,12,12,6,mfd_tint(255))
        # The index stripe follows the rim. Nothing protrudes into the constant gap.
        p.setPen(QPen(QColor(YELLOW),9,Qt.SolidLine,Qt.FlatCap))
        p.drawArc(QRectF(-42,-42,84,84),84*16,12*16)
        p.restore()

    def icon(self, name, x, y, scale=1, c=WHITE):
        p = self.p
        p.save()
        p.translate(x,y)
        p.scale(scale,scale)
        p.setPen(QPen(QColor(c),2.5,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        def stroke(*pts):
            self.line(pts,c,2.5)
        if name == "pump":
            p.drawRoundedRect(QRectF(-12,-13,17,26),2,2)
            self.pill(-9,-10,11,8,1,c)
            stroke((-15,13),(8,13))
            q=QPainterPath(QPointF(5,0))
            q.cubicTo(14,-1,5,11,12,11)
            q.cubicTo(15,11,15,8,15,6)
            q.lineTo(15,-6)
            q.lineTo(9,-12)
            p.strokePath(q,QPen(QColor(c),2.5))
            self.poly([(10,-9),(10,-4),(15,-2),(15,-6)],c)
        elif name == "bolt":
            self.poly([(2,-15),(12,-15),(3,-3),(12,-3),(-7,16),(-3,3),(-12,3)],c)
        elif name == "lap":
            stroke((-12,-12),(-12,14))
            for row in range(3):
                for col in range(4):
                    if (row+col)%2==0:
                        self.rect(-11+col*6,-12+6*row,6,6,c)
            stroke((-11,-12),(13,-12),(13,6),(-11,6))
        elif name == "timer":
            p.drawEllipse(QPointF(0,2),11,11)
            stroke((-3,-13),(3,-13))
            stroke((0,-13),(0,-10))
            stroke((9,-6),(11,-8))
            stroke((0,2),(4,-4))
        elif name == "last":
            p.drawArc(QRectF(-12,-12,24,24),204*16,304*16)
            stroke((-12,-12),(-11,-4),(-4,-5))
            stroke((0,-6),(0,0),(5,3))
        elif name == "best":
            stroke((-8,-11),(8,-11),(7,0),(4,4),(0,6),(-4,4),(-7,0),(-8,-11))
            for s in (-1,1):
                stroke((s*9,-8),(s*14,-8),(s*13,-2),(s*8,1))
            stroke((0,6),(0,12))
            stroke((-6,12),(6,12))
        p.restore()

    def clockline(self,d,narrow=False):
        timed=0<d.total<3600000
        count=lap_count(d)
        width=face(36,False)[1].horizontalAdvance(count)
        offset=(self.w-(min(width,235)+100))/2 if narrow else 26
        self.icon("lap",offset+15,35,1.04)
        self.text(offset+45,35,count,36,WHITE,"left",235)
        self.text(offset+55+min(width,235),34,"LAPS",28,WHITE)
        if timed:
            clock=chrono(d.remain)
            cw=face(36,False)[1].horizontalAdvance(clock)
            x,y=((self.w+cw+46)/2,452) if narrow else (772,35)
            self.icon("timer",x-cw-29,y-1,1.12)
            self.text(x,y,clock,36,WHITE,"right")
        if narrow:
            self.rect(24,69,344,1,"#30ffffff")
            if timed:
                self.rect(24,412,344,1,"#30ffffff")

    def gap(self,d,x,y,w,h):
        value=delta_value(d.delta)
        if value is None:
            return "", WHITE
        cc=WHITE if not value else GREEN if value<0 else RED
        center=x+w/2
        self.rect(x,y-h/2,w,h,"#55ffffff")
        for side in (-1,1):
            for sec in (.5,1,2):
                tick=center+side*delta_extent(sec)*w/2
                self.rect(tick-1,y-h/2,2,h,"#80ffffff")
        if value:
            dx=delta_extent(value)*w/2
            end=center+(-dx if value<0 else dx)
            self.rect(min(center,end),y-h/2,dx,h,cc)
            self.rect(end-2,y-h/2-3,4,h+6,cc)
        self.rect(center-1.5,y-h/2-5,3,h+10,WHITE)
        return f"{value:+.2f}",cc

    def sectors(self,d,x,y,w,height):
        size=(w-24)/3
        for i,val in enumerate(d.splits):
            self.rect(x+i*(size+12),y,size,height,
                      GRADE[d.split_mark[i]] if val>0 else "#38ffffff")

    def record(self,d,i,x,y,w,size):
        ico,time,mark=[("last",d.last,d.last_mark),("best",d.best,d.best_mark)][i]
        if self.variant=="B":
            self.text(x,y+1,ico.upper(),22,"#dbffffff")
        else:
            self.icon(ico,x+15,y,size/40,DIM)
        self.text(x+w,y,lap_time(time),size,WHITE if self.variant=="B" or time<=0 else GRADE[mark],"right",w-(62 if self.variant=="B" else 44))

    def sector_lines(self,d,left):
        # Fixed lengths identify sectors, independent of time and digit width.
        # A thin dark keyline keeps white splits visible over bright reflections.
        for i,(value,mark) in enumerate(zip(d.splits,d.split_mark)):
            x=left+i*74
            self.rect(x-1,84,66,8,"#aa000000")
            self.rect(x,85,64,6,GRADE[mark] if value>0 else "#80889991")

    def dash(self,d):
        # One translucent surface, one drag target, no gaps between child windows.
        if self.wide:
            self.graphite(d)
            return
        original=self.h
        for y,h,draw in ((0,180,self.timing),(180,204,self.state),(384,112,self.range)):
            self.p.save()
            self.p.translate(0,y)
            self.h=h
            draw(d)
            self.p.restore()
        self.h=original
        for y in (48,180,384):
            self.rect(INSET,y,self.w-2*INSET,1,"#45ffffff")

    def corner_panel(self,d,opacity):
        # Driving and vehicle data share the same left and right columns.
        p=self.p
        p.save()
        shape=QPainterPath()
        shape.addRoundedRect(QRectF(0,0,800,496),7,7)
        p.setClipPath(shape,Qt.IntersectClip)
        shade=QLinearGradient(0,0,0,496)
        shade.setColorAt(0,QColor(0,0,0,min(255,opacity+63)))
        shade.setColorAt(1,QColor(0,0,0,min(255,opacity+36)))
        p.fillPath(shape,shade)
        accent=YELLOW if d.limiter else None
        self.text(72,67,{-1:"R",0:"N"}.get(d.gear,d.gear),84,accent or WHITE,"center",90)
        self.text(183,50,f"{d.speed:.0f}",48,accent or WHITE,"center",107)
        self.text(183,94,"km/h",22,accent or DIM,"center",107)
        self.rpm_bar(d,30,127,206,7)
        p.save()
        p.translate(280,5)
        self.w,self.h=392,146
        self.pedals(d,inset=0)
        self.gauge(416,30,d.brake,ABS_DOT if d.abs else RED,18,128,ticks=0,active=d.abs)
        self.gauge(460,30,d.gas,TC_DOT if d.tc else GREEN,18,128,ticks=0,active=d.tc)
        p.restore()
        self.rect(24,155,752,1,"#38ffffff")
        p.save()
        p.translate(28,157)
        self.w,self.h=210,146
        self.state(d)
        p.restore()
        self.range_rows(d,280,770,197,65)
        p.save()
        p.translate(24,304)
        self.w,self.h=752,192
        self.standings(d)
        p.restore()
        self.w,self.h=800,496
        self.rect(0,304,800,1,"#60ffffff")
        p.restore()

    def inset_contents(self, x, y):
        """Scale around a local anchor without resizing the physical mirror masks."""
        if self.mirror:
            factor = MIRROR_CONTENT_SCALE
            self.p.translate(x*(1-factor), y*(1-factor))
            self.p.scale(factor, factor)

    def mirror_frame(self,left,opacity):
        """Draw one end of the housing, reflected about the mirror centre."""
        p,w,h=self.p,self.w,self.h
        p.save()
        if not left:
            p.translate(w,0)
            p.scale(-1,1)
        # A shared rim covers LMU's vertical black lines and the occasional
        # 1px gap at 225% desktop scale. Keep the middle of the glass clear.
        x=w+GLASS_LEFT
        r=GLASS_RADIUS
        outer=WING_RADIUS
        c=.55228475
        outline=QPainterPath(QPointF(x+r,1))
        outline.lineTo(1+outer,1)
        outline.cubicTo(1+outer*(1-c),1,1,1+outer*(1-c),1,1+outer)
        outline.lineTo(1,h-1-outer)
        outline.cubicTo(1,h-1-outer*(1-c),1+outer*(1-c),h-1,1+outer,h-1)
        outline.lineTo(x+r,h-1)
        # Only the outer casing catches light. A separate cutout avoids
        # doubling the silver stroke where the return meets the top rail.
        outer_rim=QPainterPath(outline)
        outline.cubicTo(x+r*(1-c),h-1,x,h-1-r*(1-c),x,h-1-r)
        outline.lineTo(x,1+r)
        outline.cubicTo(x,1+r*(1-c),x+r*(1-c),1,x+r,1)
        outline.closeSubpath()
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.fillPath(outline,QBrush(wing_finish(w,h,opacity)))
        # The dark keyline masks the game's edge. A finer silver reflection
        # follows the same path, including the return over the glass.
        seam=QLinearGradient(0,0,w,0)
        seam.setColorAt(0,QColor(0,0,0,0))
        seam.setColorAt(.72,QColor(0,0,0,0))
        # The first and last scanlines fall outside the wing fill. Make
        # the rim opaque before it crosses either stock mirror corner.
        seam.setColorAt((w-COVER/.8-6)/w,QColor(0,0,0,255))
        # Avoid the cusp at the join projecting a dark pixel onto the
        # straight silver rail drawn by the adjacent mirror window.
        p.setClipRect(QRectF(0,0,x+r,h),Qt.IntersectClip)
        p.strokePath(outline,QPen(seam,2,Qt.SolidLine,Qt.FlatCap,Qt.RoundJoin))
        p.strokePath(outer_rim,QPen(edge_light(0,h),RIM_WIDTH,Qt.SolidLine,Qt.FlatCap,Qt.RoundJoin))
        p.restore()

    @staticmethod
    def energy_ink(percent):
        return RED if percent <= 10 else WHITE

    def standings(self,d,poses=None):
        poses=static_rows(d.board) if poses is None else poses
        center=self.h/2
        row_height=64 if self.corner else 52
        if not poses:
            self.inset_contents(self.w/2,center)
            self.text(self.w/2,center,"Waiting for class timing",24,DIM,"center")
            return
        # Keep fixed columns when a pit label appears or an interval becomes a lap.
        if self.corner:
            rank,name_x,name_w,end,tyre,energy,status=39,81,222,446,508,598,695
        else:
            rank,name_x,name_w,end,tyre,energy,status=52,91,204,438,480,540,610
        if self.mirror:
            # Keep the rim clear even as names and penalty flags pass the edges.
            mask=QPainterPath()
            mask.addRoundedRect(QRectF(2,4,self.w-4,self.h-8),44,44)
            self.p.setClipPath(mask,Qt.IntersectClip)
        marks=logos() if self.mirror and any(item.row.brand for item in poses) else {}
        with_marks=any(item.row.brand in marks for item in poses)
        if with_marks:
            name_x=136
        # Keep the player readable throughout a swap; the rising car wins
        # a crossing between two opponents. Fade only the obscured row.
        # P1/P2 share a viewport with no upper peek. Give P4 enough
        # room to read the name without disturbing the three main rows.
        top_pair=any(r.player and r.rank<=2 for r in d.board.rows)
        occupied=[]
        for item in sorted(poses,key=lambda i:(not i.row.player,i.row.rank)):
            row=item.row
            distance=abs(item.offset)
            if self.corner and distance>1:
                continue
            y=center+row_height*item.offset
            if self.mirror and top_pair:
                y-=8*min(1.,max(0.,item.offset-1))
            if y < -18 or y > self.h+18:
                continue
            alpha=item.alpha*max(0.,1-.46*max(0.,distance-1))
            separation=min((abs(y-v) for v in occupied),default=row_height)
            alpha*=max(0.,min(1.,(separation-32)/14))
            if alpha<=.01:
                continue
            if alpha>.3:
                occupied.append(y)
            # Fade only rows near the housing edges. Keep the three main
            # rows rendered directly at the actual display resolution.
            edge = self.mirror and min(y,self.h-y)<46
            if edge:
                dest=self.p
                top = 0 if y<center else self.h-72
                strip=QImage(self.w,72,QImage.Format_ARGB32_Premultiplied)
                strip.fill(0)
                self.p=QPainter(strip)
                self.p.setRenderHints(dest.renderHints())
                self.p.translate(0,-top)
            self.p.save()
            self.p.setOpacity(alpha)
            if row.player and self.corner:
                self.rect(-24,y-32,800,64,"#31ffffff")
                self.rect(-24,y-32,5,64,WHITE)
            elif row.player:
                emphasis=QLinearGradient(2,0,self.w,0)
                emphasis.setColorAt(0,QColor("#29ffffff"))
                emphasis.setColorAt(.84,QColor("#28ffffff"))
                emphasis.setColorAt(1,QColor("#00ffffff"))
                self.p.fillRect(QRectF(2,y-row_height/2,self.w-2,row_height),emphasis)
                self.rect(2,y-row_height/2,4,row_height,WHITE)
            # Leave the selection band full width and the row centers aligned.
            self.p.save()
            self.inset_contents(self.w/2,y)
            ink=DIM if self.corner and not row.player else WHITE
            self.text(rank,y,row.rank,29 if self.corner else 32,ink,"center",59 if self.corner else 50)
            if with_marks:
                logo=marks.get(row.brand)
                if logo is not None:
                    height=36*logo.height()/logo.width()
                    self.p.setRenderHint(QPainter.SmoothPixmapTransform)
                    self.p.drawImage(QRectF(86,y-height/2,36,height),logo)
                # Leave space for a full crossing time. Avoid shifting the name
                # when the interval switches to a lap and back.
                name_w=162
            name_size=30 if self.corner else 32
            name=driver_label(row.name,name_w,name_size)
            self.p.save()
            self.p.setClipRect(QRectF(name_x-2,y-row_height/2,name_w+2,row_height),Qt.IntersectClip)
            self.text(name_x,y,name,name_size,ink,"left")
            self.p.restore()
            if row.last_lap is not None:
                self.text(end,y,lap_time(row.last_lap),29 if self.corner else 31,
                          GRADE[row.lap_mark],"right",126 if self.corner else 124)
            else:
                self.text(end,y,row.timing,29 if self.corner else 31,ink,"right",140 if self.corner else 124)
            if len(row.tyre)==1:
                c={"M":YELLOW,"S":RED,"H":WHITE,"W":BLUE}.get(row.tyre,WHITE)
                self.p.setBrush(Qt.NoBrush)
                self.p.setPen(QPen(QColor(c),2.5))
                self.p.drawEllipse(QPointF(tyre,y),17,17)
                self.text(tyre,y,row.tyre,22,c,"center")
            elif row.tyre:
                self.text(tyre,y,row.tyre,22,WHITE,"center",66 if self.corner else 42)
            else:
                self.text(tyre,y,"—",24,DIM,"center")
            if row.energy is not None:
                color=self.energy_ink(row.energy)
                self.text(energy,y,f"{row.energy}%",28,color,"center",70)
            else:
                self.text(energy,y,"—",32,DIM,"center")
            if row.status in ("SG","DT","PEN","DQ"):
                badge=64 if self.corner else 58
                background,ink=(WHITE,BLACK) if row.status=="DQ" else (ALARM,WHITE)
                self.rect(status-badge/2,y-18,badge,36,background)
                self.text(status,y,row.status,27,ink,"center",badge-6)
            else:
                self.text(status,y,row.status,26,YELLOW if row.status=="DNF" else WHITE,"center",84 if self.corner else 48)
            self.p.restore()
            self.p.restore()
            if edge:
                fade=QLinearGradient(0,3,0,24) if y<center else QLinearGradient(0,self.h-3,0,self.h-24)
                fade.setColorAt(0, Qt.transparent)
                fade.setColorAt(1, Qt.white)
                self.p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
                self.p.fillRect(0,top,self.w,72,fade)
                self.p.end()
                self.p=dest
                dest.drawImage(0,top,strip)

    def mirror_status(self,d):
        # Same 220px height as the stock mirror. All session information
        # and illuminated indicators live on the glass in both layouts.
        outer=self.w
        self.w=300
        self.state(d)
        self.w=outer
        # The shell is unscaled while the readouts scale about its centre.
        # Use the same physical inset on all three exposed edges. Offsetting
        # the rim radius by that inset keeps both top-right arcs concentric.
        scale=MIRROR_CONTENT_SCALE
        top=27
        pad=self.h/2+(top-self.h/2)*scale
        right=self.w/2+(self.w/2-pad)/scale
        radius=(1+WING_RADIUS-pad)/scale
        left=326
        text_left,text_right=left+14,right-14
        bottom=self.h-top
        limits_y=bottom-12
        self.rect(300,top,1,bottom-top,"#28ffffff")
        fuel=d.fuel/d.tank if d.tank>0 and d.fuel>=0 else None
        energy=d.energy if d.energy>=0 else None
        for index,(icon,level,laps,color) in enumerate((
            ("pump",fuel,d.fuel_laps,FUEL),("bolt",energy,d.energy_laps,BLUE))):
            y=top+24+index*(limits_y-top-24)/2
            track=QPainterPath()
            track.addRoundedRect(QRectF(left,y-24,right-left,48),radius,radius)
            self.p.fillPath(track,QColor("#28ffffff"))
            if level is not None and level>0:
                span=(right-left)*unit(level)
                self.p.save()
                self.p.setClipPath(track,Qt.IntersectClip)
                self.pill(left,y-24,span,48,min(radius,span/2),color)
                self.p.restore()
            warn=d.range_light in (("fuel","energy")[index],"both")
            if warn:
                # The warning and the fill follow exactly the same contour.
                shade=QLinearGradient(left,0,left+58,0)
                shade.setColorAt(0,mfd_tint(232,-8))
                shade.setColorAt(.65,mfd_tint(222,-8))
                shade.setColorAt(1,mfd_tint(0))
                self.p.fillPath(track,shade)
                rim=QColor(RED)
                rim.setAlpha(145)
                self.p.strokePath(track,QPen(rim,1.7))
            # Put the range beside its resource. A chequered flag keeps
            # laps distinct from litres without pushing the percent column.
            remaining="—" if laps is None or level is None else f"{laps:.1f}"
            percent="—" if level is None else f"{unit(level):.0%}"
            span=min(104,face(35,False)[1].horizontalAdvance(remaining))
            for shift,ink in ((2,"#b0000000"),(0,WHITE)):
                self.icon(icon,left+25,y+shift,.86,RED if warn and not shift else ink)
                self.text(left+50,y+shift,remaining,35,ink,"left",104)
                self.icon("lap",left+50+span+21,y+shift,.72,ink if shift else DIM)
                self.text(text_right,y+shift,percent,26,ink,"right",77)
        ink=WHITE
        value="— / —"
        if d.track_limits is not None:
            points,limit=d.track_limits
            def fmt(n):
                return f"{n:.2f}".rstrip("0").rstrip(".")
            value=f"{fmt(points)} / {fmt(limit)}"
            ink=RED if points>=limit else YELLOW if points>=limit*.75 else WHITE
        self.text(text_left,limits_y,"TRACK LIMITS",23,DIM,"left",148)
        self.text(text_right,limits_y,value,31,ink,"right",text_right-text_left-154)

    def range_rows(self,d,x,end,top,pitch):
        fuel=d.fuel/d.tank if d.tank>0 and d.fuel>=0 else None
        energy=d.energy if d.energy>=0 else None
        for index,(icon,level,laps,color) in enumerate((
            ("pump",fuel,d.fuel_laps,FUEL),("bolt",energy,d.energy_laps,BLUE))):
            y=top+index*pitch
            self.icon(icon,x+14,y,.93)
            self.text(x+44,y,"—" if level is None else f"{unit(level):.0%}",28,WHITE,"left",79)
            self.text(end-30,y,"—" if laps is None or level is None else f"{laps:.1f}",29,WHITE,"right",82)
            self.text(end,y,"LAPS",21,DIM,"right")
            self.rect(x+142,y-5,225,10,"#40ffffff")
            if level is not None:
                self.rect(x+142,y-5,225*unit(level),10,color)

    @staticmethod
    def has_clock(d):
        return 0<d.total<3600000 and 0<=d.remain<3600000

    def led(self,value,x,y,height,align="left",amber=False,mark="white",max_width=None):
        digits=[glass_digit(ch,height,amber,self.glass_style,mark) for ch in value]
        width=sum(step for _,step in digits)
        limit=max_width or (146 if height==30 else 280 if height>=40 else 185)
        stretch=min(1.,limit/width)
        start={"left":x+2,"right":x-2-width*stretch,"center":x-width*stretch/2}[align]
        self.p.save()
        self.p.translate(start,y-height/2-10)
        self.p.scale(stretch,1)
        offset=0
        for im,step in digits:
            self.p.drawImage(QPointF(offset-10,0),im)
            offset+=step
        self.p.restore()
        return width*stretch

    def delta_reading(self,raw):
        progress,value,_=self.slide if self.slide else (1.,delta_value(raw),False)
        gain=-value if value else 0.
        tag="green" if gain>0 else "red" if gain<0 else "white"
        return (progress if value is not None else 0.),gain,tag

    def glass_delta(self,raw):
        # Telemetry is elapsed minus reference. Display time gained as positive.
        progress,gain,tag=self.delta_reading(raw)
        if progress<=0:
            return
        mid=self.w/2
        self.p.save()
        self.p.setOpacity(progress)
        y=GLASS[1]+28-4*(1-progress)
        self.led(f"{gain:+.2f}" if gain else "0.00",mid,y,32,"center",mark=tag,max_width=290)
        # Fit the bar entirely between the viewport top and mirror rim.
        self.p.setClipRect(QRectF(0,0,self.w,GLASS[1]),Qt.IntersectClip)
        self.p.translate(0,-GLASS[1]*(1-progress))
        w=DELTA_WIDTH
        x=mid-w/2
        top=round((GLASS[1]-DELTA_HEIGHT)/2)
        track=QPainterPath()
        track.addRoundedRect(QRectF(x,top,w,DELTA_HEIGHT),3,3)
        self.p.fillPath(track,mfd_tint(164))
        self.p.strokePath(track,QPen(QColor(4,6,14,158),2))
        self.p.strokePath(track,QPen(edge_light(top,DELTA_HEIGHT),RIM_WIDTH))
        self.p.setClipPath(track,Qt.IntersectClip)
        self.rect(x,top,w,DELTA_HEIGHT,"#776f7889")
        fill=delta_extent(gain)*w
        if fill:
            self.rect(x,top,fill,DELTA_HEIGHT,GRADE[tag])
        for sec in (.5,1,2):
            self.rect(x+w*delta_extent(sec)-1,top,2,DELTA_HEIGHT,"#990e1223")
        self.p.restore()

    def grid_warning(self,code):
        icons,zh,en=GRID_WARNINGS[code]
        chinese=self.language=="zh"
        label=zh if chinese else en
        size=32 if chinese else 34
        width=face(size,chinese)[1].horizontalAdvance(label)
        span=len(icons)*38+width+54
        x=(self.w-span)/2
        y=self.h-44
        self.surface(x,y-29,span,58,214,16)
        for j,icon in enumerate(icons):
            self.icon(icon,x+36+j*38,y,1,"#ff5960")
        self.text(x+30+len(icons)*38,y,label,size,WHITE)

    def clock(self,d):
        if self.mirror:
            self.h=GLASS[3]
            self.glass_delta(d.delta)
            self.p.translate(0,GLASS[1])
        # Only tint the two ends of the glass. The road behind stays unobscured.
        p=self.p
        p.save()
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        if self.mirror:
            left,right=GLASS_LEFT,self.w-GLASS_RIGHT
            # Reflect only on the existing two-pixel rim, never over the road.
            for y,a in ((1,RIM_LIGHT[0][1]),(self.h-1,RIM_LIGHT[-1][1])):
                begin=QPointF(left+GLASS_RADIUS,y)
                end=QPointF(right-GLASS_RADIUS,y)
                p.setPen(QPen(QColor(0,0,0),2,Qt.SolidLine,Qt.FlatCap))
                p.drawLine(begin,end)
                p.setPen(QPen(QColor(255,255,255,a),RIM_WIDTH,Qt.SolidLine,Qt.FlatCap))
                p.drawLine(begin,end)
            p.save()
            # Keep the shade entirely inside the curved rim. A rectangular
            # tint here leaves a dark vertical step on the two wing returns.
            p.setClipPath(mirror_opening(self.w,self.h),Qt.IntersectClip)
        else:
            p.setClipRect(QRectF(2,2,self.w-4,self.h-2),Qt.IntersectClip)
        # Anchor the shade to the two vertical edges, independent of the
        # glyph widths. Feather to clear just beyond the timing columns.
        depth=364
        for edge,direction in ((2,1),(self.w-2,-1)):
            inside=edge+direction*depth
            shade=QLinearGradient(edge,0,inside,0)
            for t,alpha in ((0,92),(.16,85),(.35,68),(.55,42),(.74,16),(.9,3),(1,0)):
                shade.setColorAt(t,mfd_tint(alpha))
            p.fillRect(QRectF(min(edge,inside),2,depth,self.h-4),shade)

        if self.mirror:
            p.restore()
            if d.range_message in GRID_WARNINGS:
                self.grid_warning(d.range_message)
        # The large readouts align at the top. Reference laps share a
        # decimal column even when one crosses ten minutes.
        top,middle,bottom=42,130,180
        inset=48
        # Separate pivots preserve the center opening and matching baselines.
        pivot=inset+123
        p.save()
        self.inset_contents(pivot,self.h/2)
        if self.has_clock(d):
            self.led(chrono(d.remain),inset-2,top,46,"left",d.remain<60)
        self.led("LAP",inset,middle,22)
        self.led(lap_count(d),inset+246,middle,30,"right",max_width=174)
        p.save()
        p.translate(inset+17,bottom)
        p.scale(.78,.78)
        self.glass_indicators(d,((0,0),(70,0),(140,0)))
        p.restore()
        p.restore()
        self.inset_contents(self.w-pivot,self.h/2)
        right=self.w-inset
        self.led(lap_time(d.current),right,top,46,"right")
        # Keep S1, S2, S3 in reading order on the right.
        self.sector_lines(d,right-212)
        for y,tag,value,ink in ((middle,"LAST",d.last,d.last_mark),(bottom,"BEST",d.best,d.best_mark)):
            self.led(tag,right-246,y,22)
            self.led(lap_time(value),right,y,30,"right",mark=ink if ink in ("green","purple") else "white")
        p.restore()

    def graphite(self,d):
        # Reflow the three columns instead of scaling down all the text.
        p=self.p
        self.icon("lap",24,19,.72,STEEL)
        self.text(44,19,lap_count(d),23,WHITE,"left",102)
        if 0<d.total<3600000:
            self.icon("timer",161,18,.74,STEEL)
            self.text(268,19,chrono(d.remain),23,WHITE,"right",90)
        if self.split or delta_value(d.delta) is None:
            self.text(12,58,lap_time(d.current),49,WHITE,"left",256)
            self.sectors(d,15,84,253,5)
        else:
            self.text(13,58,lap_time(d.current),37,WHITE,"left",147)
            self.sectors(d,15,84,142,5)
            val,col=self.gap(d,174,86.5,94,5)
            self.text(268,58,val,32,col,"right",94)
        for i,(label,value) in enumerate((("LAST",d.last),("BEST",d.best))):
            x=15+133*i
            self.text(x,108,label,16,STEEL)
            self.text(x+120,108,lap_time(value),21,WHITE,"right",78)
        for x in (283,535):
            self.rect(x,12,1,104,"#38ffffff")
        p.save()
        p.translate(283,0)
        width=self.w
        self.w=252
        self.state(d)
        self.w=width
        p.restore()
        p.save()
        p.translate(596,18)
        p.scale(.54,.54)
        self.indicators(d,((0,0),(133,0),(266,0)))
        p.restore()
        self.range(d)

    def timing(self,d):
        t=self.text
        if self.variant=="A":
            self.clockline(d)
            self.rect(27,66,746,1,"#38ffffff")
            t(24,120,lap_time(d.current),74,WHITE,"left",254)
            val,col=self.gap(d,29,181,455,14)
            t(484,118,val,56,col,"right",189)
            self.rect(512,86,1,100,"#40ffffff")
            for i in range(2):
                self.record(d,i,541,109+i*54,229,43)
            self.sectors(d,29,211,742,11)
        elif self.variant=="B":
            laps=lap_count(d)
            timed=0<d.total<3600000
            edge=self.w-INSET
            column=self.w/2-31
            second=self.w/2+13
            self.icon("lap",30,24,.84)
            span=min(137,face(27,False)[1].horizontalAdvance(laps))
            t(55,24,laps,27,WHITE,"left",137)
            t(62+span,24,"LAPS",22)
            if timed:
                clock=chrono(d.remain)
                cw=min(137,face(27,False)[1].horizontalAdvance(clock))
                self.icon("timer",edge-21-cw,23,.9)
                t(edge,24,clock,27,WHITE,"right",137)
            t(16,84,lap_time(d.current),47,WHITE,"left",column+2)
            self.sectors(d,INSET,117,column,7)
            val,col=self.gap(d,second,120,column,7)
            t(edge,84,val,41,col,"right",edge-second)
            self.record(d,0,INSET,151,column,28)
            self.record(d,1,second,151,column,28)
        else:
            self.clockline(d)
            self.sectors(d,26,66,748,10)
            t(25,142,lap_time(d.current),66,WHITE,"left",240)
            val,col=self.gap(d,28,208,744,17)
            self.pill(277,96,237,88,43,"#30000000")
            t(395,140,val,61,col,"center",216)
            for i in range(2):
                self.record(d,i,555,114+i*51,215,39)

    def range(self,d):
        fuel=d.fuel/d.tank if d.tank>0 and d.fuel>=0 else None
        energy=d.energy if d.energy>=0 else None
        for i,(icon,pct,laps,c) in enumerate([("pump",fuel,d.fuel_laps,FUEL),("bolt",energy,d.energy_laps,BLUE)]):
            num="—" if pct is None else f"{unit(pct):.0%}"
            remaining="—" if laps is None or pct is None else f"{laps:.1f}"
            if self.wide:
                self.resource_bar(558,49+46*i,222,icon,num,remaining,c,pct)
            elif self.variant=="B":
                self.resource_bar(INSET,22+i*51,self.w-2*INSET,icon,num,remaining,c,pct)
            else:
                x=i*(600 if self.variant=="C" else 198)
                mirror=self.variant=="C" and i
                self.gauge(x+(153 if mirror else 21),25,pct,c,27,self.h-27,ticks=5)
                center=x+(81 if mirror else 118)
                self.icon(icon,center-42,76,1.03,c)
                self.text(center+62,76,num,34,WHITE,"right",84)
                self.text(center+24,161,remaining,42,WHITE,"right",91)
                self.text(center+61,164,"LAPS",25,DIM,"right")
        if self.variant=="A":
            self.rect(198,29,1,184,"#3cffffff")

    def resource_bar(self,x,y,w,icon,num,laps,color,pct):
        self.icon(icon,x+13,y,.78,WHITE)
        self.text(x+37,y,num,23,WHITE,"left",67)
        self.text(x+w-28,y,laps,26,WHITE,"right",w-138)
        self.text(x+w-4,y,"LAPS",19,DIM,"right")
        self.rect(x,y+20,w,5,"#38ffffff")
        if pct is not None:
            self.rect(x,y+20,unit(pct)*w,5,color)

    def engine_icon(self,color):
        self.line([(-21,-9),(-15,-9),(-10,-14),(9,-14),(14,-8),
                   (18,-8),(18,-3),(24,-8),(26,-8),(26,10),(24,10),
                   (18,5),(18,12),(13,16),(-8,16),(-15,9),(-21,9),(-21,-9)],color,4)
        self.line([(-30,-7),(-30,7)],color,4)
        self.line([(-30,0),(-22,0)],color,4)
        self.line([(-9,-21),(8,-21)],color,4)
        self.line([(0,-21),(0,-14)],color,4)

    def lamps(self,d):
        if not self.wide:
            x=263 if self.variant=="B" else 178
            self.indicators(d,((-x,-72),(-x,61),(x,61)))
        self.engine_icon(RED if d.stalled else YELLOW if d.overheating else "#bdc6cfdd")

    def glass_indicators(self,d,positions):
        # Illuminate the actual icon strokes, leaving idle icons matte.
        p=self.p
        for i,(x,y) in enumerate(positions):
            p.save()
            p.translate(x,y)
            path=QPainterPath()
            if i==0:
                active=d.lights
                ink=WHITE
                path.moveTo(-2,-13)
                path.cubicTo(25,-14,25,14,-2,13)
                path.quadTo(-7,0,-2,-13)
                for pos in (-9,-3,3,9):
                    path.moveTo(-22,pos)
                    path.lineTo(-11,pos)
            elif i==1:
                active=d.limiter
                ink=YELLOW
                box=QRectF(-18,-16,36,36)
                path.arcMoveTo(box,-40)
                path.arcTo(box,-40,260)
                for a,b in ((-15,10),(-15,-7),(0,-16),(15,-7),(15,10)):
                    path.moveTo(a,b)
                    path.lineTo(a*.79,2+(b-2)*.79)
                path.moveTo(0,2)
                path.lineTo(-11,-9)
                path.addEllipse(QPointF(0,2),1.6,1.6)
            else:
                active=d.motor in (1,2,3)
                ink={1:WHITE,2:BLUE,3:GREEN}.get(d.motor,WHITE)
                path.addRect(QRectF(-10,-15,20,32))
                path.moveTo(-4,-19)
                path.lineTo(4,-19)
            def stroke(col,width):
                p.strokePath(path,QPen(QColor(col),width,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
            if active:
                glow=QColor("#ffffff" if ink==WHITE else ink)
                for width,opacity in ((19,18),(13,36),(8,90)):
                    glow.setAlpha(opacity)
                    stroke(glow,width)
                stroke("#ba000000",5.8)
                stroke(ink,3.8)
                stroke("#95ffffff",1.4)
                if i==2 and d.battery is not None:
                    h=unit(d.battery)*24
                    self.rect(-6,13-h,12,h,ink)
            else:
                stroke("#8b919d",3.1)
            p.restore()

    def indicators(self,d,positions):
        p=self.p
        inactive="#8b919d"
        if self.instruments or d.lights:
            p.save()
            p.translate(*positions[0])
            c=WHITE if d.lights else inactive
            q=QPainterPath(QPointF(-2,-13))
            q.cubicTo(25,-14,25,14,-2,13)
            q.quadTo(-7,0,-2,-13)
            p.strokePath(q,QPen(QColor(c),3.4))
            for y in (-9,-3,3,9):
                self.line([(-22,y),(-11,y)],c,3)
            p.restore()
        if self.instruments or d.limiter:
            p.save()
            p.translate(*positions[1])
            c=YELLOW if d.limiter else inactive
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(c),3.5,Qt.SolidLine,Qt.RoundCap))
            p.drawArc(QRectF(-18,-16,36,36),-40*16,260*16)
            for angle in range(-120,121,60):
                p.save()
                p.translate(0,2)
                p.rotate(angle)
                self.line([(0,-17),(0,-13)],c,3)
                p.restore()
            self.line([(0,2),(-11,-9)],c,3)
            self.pill(-3, -1,6,6,3,c)
            p.restore()
        active=d.motor in (1,2,3)
        if self.instruments or active:
            p.save()
            p.translate(*positions[2])
            c={1:WHITE,2:BLUE,3:GREEN}.get(d.motor,inactive)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(c),3))
            p.drawRect(QRectF(-10,-15,20,32))
            self.rect(-5,-20,10,4,c)
            if active and d.battery is not None:
                h=unit(d.battery)*24
                self.rect(-6,13-h,12,h,c)
            p.restore()

    def state(self,d):
        p=self.p
        p.save()
        p.translate(self.w/2,self.h/2)
        tall=self.variant=="B"
        if tall:
            car_scale=.73 if self.corner else .60 if self.mirror else COMPACT_SCALE if self.wide else CAR_SCALE
            if self.corner:
                p.rotate(90)
            p.scale(car_scale,car_scale)
        else:
            p.scale(1,.79)
        def edge(i,pts):
            level=min(3,max(0,int(d.body[i])))
            self.line(pts,("#a6aab4c4",YELLOW,ORANGE,RED)[level],6 if not level else 9)
        edge(1,[(-19,-126),(19,-126)])
        edge(6,[(-19,104),(19,104)])
        for side in (-1,1):
            edge(0 if side<0 else 2,[(side*28,-125),(side*38,-122),(side*45,-116),(side*49,-109)])
            edge(3 if side<0 else 4,[(side*49,-31),(side*49,31)])
            edge(5 if side<0 else 7,[(side*28,104),(side*39,103),(side*46,99),(side*49,92)])
        p.save()
        if self.corner:
            p.rotate(-90)
        elif self.wide:
            p.scale(CAR_SCALE/car_scale,CAR_SCALE/car_scale)
        self.lamps(d)
        p.restore()
        if d.wing_detached:
            self.rect(-65,118,51,14,RED)
            self.rect(14,118,51,14,RED)
            for s in (-1,1):
                self.line([(-7,125+s*7),(7,125-s*7)],RED,5)
        else:
            self.rect(-65,118,130,14,"#a6aab4c4")
        for i in range(4):
            side = -1 if i%2==0 else 1
            y = -72 if i<2 else 61
            arm = d.suspension[i]
            col = "#667085" if arm is None else "#b3bbc8" if arm<.02 else YELLOW if arm<.15 else ORANGE if arm<.4 else RED
            # A single inward-facing chevron per suspension corner.
            self.line([(side*24,y-14),(side*6,y),(side*24,y+14)],col,7)
            x=side*49
            cx=side*(139 if self.mirror else 178 if self.wide else round(92/car_scale) if tall else 114)
            defect=d.wheels[i]
            if defect and self.corner:
                p.save()
                p.translate(x,y)
                p.rotate(-90)
                self.rect(-31,-18,62,36,ALARM)
                self.text(0,0,"×" if defect==2 else "!",34,WHITE,"center")
                p.restore()
                continue
            if defect:
                # Replace the failed corner's temperature and wear together. A solid
                # flag is distinguishable from a hot tyre even without colour.
                width=126 if self.mirror else 160 if self.wide else 146 if tall else 90
                self.rect(cx-width/2,y-33,width,66,ALARM)
                self.text(cx,y,"OUT" if defect==2 else "FLAT",44 if self.mirror else 53 if self.wide else 43,WHITE,"center",width-12)
                if defect==2:
                    self.line([(x-11,y-17),(x+11,y+17)],RED,8)
                    self.line([(x+11,y-17),(x-11,y+17)],RED,8)
                else:
                    self.rect(x-15,y-30,30,60,RED)
                    self.poly([(x-6,y-21),(x+6,y-21),(x+4,y+5),(x-4,y+5)],WHITE)
                    self.rect(x-5,y+11,10,10,WHITE)
                continue
            self.rect(x-15,y-29,30,58,tyre_colour(d.temperature[i]))
            temp=d.temperature[i]
            if temp is not None and (temp<75 or temp>98):
                self.rect(x-15,y+(-20 if temp>98 else 14),30,6,"#a5000000")
            if self.corner:
                continue
            if not tall:
                p.save()
                p.translate(0,y)
                p.scale(1,1/.79)
                p.translate(0,-y)
            wear=d.wear[i]
            valid=0<=wear<=1
            col=WHITE if not valid or wear>.35 else YELLOW if wear>.15 else RED
            label=f"{wear:.0%}" if valid else "—"
            if self.mirror:
                self.text(cx,y,label.removesuffix("%"),54,col,"center",128)
            else:
                self.text(cx,y,label,56 if self.wide else 45 if tall else 36,col,"center",154 if tall else 90)
            if not tall:
                p.restore()
        p.restore()

