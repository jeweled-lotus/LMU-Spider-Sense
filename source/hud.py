# TinyPedal LMU Spider Sense | GPL-3.0-or-later | 2026-12-27
import sys, os, time, ctypes as C, logging
from ctypes import wintypes as W
from logging.handlers import RotatingFileHandler
from pathlib import Path
from PySide6.QtWidgets import QApplication, QWidget, QSystemTrayIcon, QMenu
from PySide6.QtCore import Qt, QTimer, QSettings, QPoint
from PySide6.QtGui import QPainter
from spider_icon import icon
import psutil
from shiboken6 import VoidPtr
from PySide6.QtCore import QWinEventNotifier
import login_start
from penalties import PenaltyCache
from placement import Positioning,physical_bounds
from panels import MIRROR_MODES, ACTIVE, boxes, Panel, delta_value, tyre_colour
from telemetry import Reader, example
from rank_motion import RankMotion,Reveal
from sidelight import Sides
from layers import Layers
from about import About
from setup_badge import SetupBadge
from pause_menu import PauseMenu

u = C.WinDLL("user32", use_last_error=True)
k = C.WinDLL("kernel32", use_last_error=True)
u.GetForegroundWindow.restype = W.HWND
u.GetWindowThreadProcessId.argtypes = [W.HWND, C.POINTER(W.DWORD)]
u.GetClientRect.argtypes = [W.HWND, C.POINTER(W.RECT)]
u.ClientToScreen.argtypes = [W.HWND, C.POINTER(W.POINT)]
k.OpenFileMappingW.argtypes = [W.DWORD, W.BOOL, W.LPCWSTR]
k.OpenFileMappingW.restype = W.HANDLE
k.CloseHandle.argtypes = [W.HANDLE]
k.CreateEventW.argtypes = [W.LPVOID, W.BOOL, W.BOOL, W.LPCWSTR]
k.CreateEventW.restype = W.HANDLE
k.SetEvent.argtypes = [W.HANDLE]
ROOT = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "LMU Spider Sense"
NAME = "Spider Sense"
EN = {
    "水平居中":"Center horizontally", "垂直居中":"Center vertically",
    "屏幕居中":"Center on screen", "重置位置":"Reset position",
    "总开关":"Enable overlays", "蜘蛛感应":"Spider Sense",
    "油刹曲线":"Input Trace", "后视镜 HUD":"Mirror HUD", "预计圈数":"Estimated Laps",
    "置于其他叠加层下方":"Keep below other overlays", "关于":"About", "锁定位置":"Lock positions",
    "退出":"Quit", "开机启动":"Start with Windows",
    "等待遥测更新":"Waiting for telemetry",
    "已隐藏":"Hidden", "调整位置":"Edit positions", "示例预览":"Preview",
    "等待 LMU":"Waiting for LMU", "切出待机":"Standby", "等待驾驶":"Waiting for track",
    "暂停菜单":"Pause menu", "赛道遥测":"On track", "开机启动设置失败":"Could not change startup settings",
}


def mapped():
    handle = k.OpenFileMappingW(4, False, "LMU_Data")
    if not handle:
        return False
    k.CloseHandle(handle)
    return True


def foreground():
    hwnd = u.GetForegroundWindow()
    pid = W.DWORD()
    if hwnd:
        u.GetWindowThreadProcessId(hwnd, C.byref(pid))
    return hwnd, pid.value


def viewport(hwnd):
    screen = QApplication.primaryScreen()
    if hwnd:
        rect = W.RECT()
        origin = W.POINT()
        if (
            u.GetClientRect(hwnd, C.byref(rect))
            and u.ClientToScreen(hwnd, C.byref(origin))
            and rect.right > 600
            and rect.bottom > 400
        ):
            for sc in QApplication.screens():
                g = sc.geometry()
                ratio = sc.devicePixelRatio()
                if (
                    g.x() <= origin.x + rect.right // 2 < g.x() + g.width() * ratio
                    and g.y() <= origin.y + rect.bottom // 2 < g.y() + g.height() * ratio
                ):
                    return (
                        g.x() + (origin.x - g.x()) / ratio,
                        g.y() + (origin.y - g.y()) / ratio,
                        rect.right / ratio,
                        rect.bottom / ratio,
                    )
    g = screen.geometry()
    return g.x(), g.y(), g.width(), g.height()


def dash_signature(d):
    # Suppress subpixel changes to the level bars only. Warnings, damage,
    # displayed digits and tyre colours must still react on the first poll.
    def gauge(level,laps):
        if level<0:
            return None
        return round(level*640),f"{level:.0%}",None if laps is None else f"{laps:.1f}"
    return (d.body,d.wheels,d.suspension,d.wing_detached,d.stalled,d.overheating,
            d.track_limits,d.range_light,
            tuple((tyre_colour(t), t is not None and (t<75 or t>98)) for t in d.temperature),
            tuple((f"{x:.0%}",x>.35,x>.15) if 0<=x<=1 else None for x in d.wear),
            gauge(d.fuel/d.tank if d.tank>0 else -1,d.fuel_laps),gauge(d.energy,d.energy_laps))


class Overlay(QWidget):
    def __init__(self, key):
        super().__init__(
            None,
            Qt.Tool
            | Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.WindowTransparentForInput
            | Qt.WindowDoesNotAcceptFocus
            | Qt.NoDropShadowWindowHint,
        )
        for attr in (
            Qt.WA_TranslucentBackground,
            Qt.WA_TransparentForMouseEvents,
            Qt.WA_ShowWithoutActivating,
        ):
            self.setAttribute(attr)
        self.glass_style = "square"
        self.language = "en"
        self.key = key
        self.motion = RankMotion() if key=="standings" else None
        self.reveal = Reveal() if key=="clock" else None
        self.next_paint=0.
        self.last_board_paint=0.
        self.dash_key=None
        self.pulse=QTimer(self)
        self.pulse.setSingleShot(True)
        self.pulse.setTimerType(Qt.PreciseTimer)
        self.pulse.timeout.connect(self.update)
        self.frame = None
        self.single = self.joined = True
        self.variant = "A"
        self.opacity = 140
        self.setWindowTitle("Spider Sense · " + key)

    def paintEvent(self, event):
        if self.frame is None:
            return
        p = QPainter(self)
        try:
            w,h = boxes(self.variant,self.single,self.joined)[self.key][-2:]
            width=None
            if self.key=="drive":
                # One uniform scale keeps the wheel and both ends circular after DPI rounding.
                scale=self.height()/h
                width=self.width()/scale
                p.scale(scale,scale)
            elif hasattr(self,"target"):
                box=physical_bounds(self)
                p.translate(box.topLeft())
                p.scale(box.width()/w,box.height()/h)
            else:
                p.scale(self.width()/w,self.height()/h)
            now=time.monotonic()
            poses=self.motion.frame(self.frame.board,now) if self.motion else None
            slide=None
            if self.reveal:
                slide=(self.reveal.amount(now),self.reveal.value,False)
            Panel(p,self.key,self.frame,self.opacity,self.variant,self.single,self.joined,width,self.glass_style,poses,slide,self.language)
            # Only animated overlays need extra frames. Use elapsed time, not
            # frame counts, and skip missed deadlines rather than catch up.
            if (self.motion and self.motion.start) or (self.reveal and self.reveal.moving(now)):
                if self.next_paint<=0 or now-self.next_paint>.0167:
                    self.next_paint=now
                self.next_paint+=1/60
                self.pulse.start(max(1,round((self.next_paint-time.monotonic())*1000)))
            else:
                self.next_paint=0.
        finally:
            p.end()


class App(Positioning):
    def __init__(self, app, event):
        self.app = app
        self.event = event
        self.settings = QSettings(str(ROOT / "display.ini"), QSettings.IniFormat)
        self.widgets = {key: Overlay(key) for key in ACTIVE}
        self.sides = Sides()
        self.layers=Layers()
        self.game_window=None
        self.sides.restack=self.restack
        self.about=None
        self.setup = SetupBadge()
        self.pause_menu = PauseMenu()
        self.menu = QMenu()
        self.tray = QSystemTrayIcon(icon())
        app.setWindowIcon(self.tray.icon())
        self.tray.setContextMenu(self.menu)
        self.heading = self.menu.addAction(NAME)
        self.heading.setEnabled(False)
        self.menu.addSeparator()
        self.closing = False
        self.enabled = self.menu.addAction("总开关")
        self.enabled.setCheckable(True)
        self.enabled.setChecked(self.settings.value("display",True,type=bool))
        self.menu.addSeparator()
        self.features=[]
        for name,label,default in (("sense","蜘蛛感应",True),("trace","油刹曲线",True),
                                   ("mirror","后视镜 HUD",False),("badge","预计圈数",False),
                                   ("behind","置于其他叠加层下方",True)):
            if name=="behind":
                self.menu.addSeparator()
            item=self.menu.addAction(label)
            item.setCheckable(True)
            item.setChecked(self.settings.value(name,default,type=bool))
            item.toggled.connect(lambda on,n=name:self.change_feature(n,on))
            setattr(self,name,item)
            if name!="behind":
                self.features.append(item)
        self.locked = self.menu.addAction("锁定位置")
        self.locked.setCheckable(True)
        self.locked.setChecked(True)
        self.widgets["clock"].glass_style = "led"
        self.menu.addSeparator()
        self.autostart = self.menu.addAction("开机启动")
        self.autostart.setCheckable(True)
        self.autostart.setChecked(login_start.enabled())
        self.autostart.triggered.connect(self.set_startup)
        self.startup_error = self.menu.addAction("开机启动设置失败")
        self.startup_error.setEnabled(False)
        self.startup_error.setVisible(False)
        self.menu.aboutToShow.connect(lambda:self.autostart.setChecked(login_start.enabled()))
        self.lang = "zh" if self.settings.value("trayLanguage","en")=="zh" else "en"
        self.language = self.menu.addAction("English/中文",self.switch_language)
        self.menu.addSeparator()
        self.menu.addAction("关于", self.show_about)
        self.menu.addAction("退出", app.quit)
        self.local_items = []
        def register(menu):
            for item in menu.actions():
                if item.text() in EN:
                    self.local_items.append((item,item.text()))
                if item.menu():
                    register(item.menu())
        register(self.menu)
        self.status = ""
        self.translate_menu()
        self.tray.activated.connect(self.activate)
        if "--self-check" not in sys.argv:
            self.tray.show()
        self.reader = None
        self.pid = 0
        self.poll = 0
        self.hide_at = 0
        self.status = ""
        self.layout = None
        self.init_positions()
        self.demo = example()
        self.errors = 0
        self.timer = QTimer()
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        # A second launch opens the tray menu even with ALL polling stopped.
        self.wake = None
        if event:
            self.wake = QWinEventNotifier()
            self.wake.setHandle(VoidPtr(event))
            self.wake.activated.connect(self.open_menu)
            self.wake.setEnabled(True)
        if self.running():
            self.timer.start(100)
        else:
            self.suspend()
        app.aboutToQuit.connect(self.shutdown)

    def running(self):
        return self.enabled.isChecked() and any(a.isChecked() for a in self.features)

    def show_about(self):
        if self.about:
            self.about.close()
        self.about=About(self.lang=="zh",self.tray.icon())
        self.about.show()
        self.about.raise_()
        self.about.activateWindow()

    def change_feature(self,name,on):
        self.settings.setValue(name,on)
        self.settings.sync()
        self.locked.setEnabled(self.enabled.isChecked() and self.trace.isChecked())
        if name=="trace" and not on:
            self.locked.setChecked(True)
            if self.reader:
                self.reader.history.clear()
                self.reader.shift.gear=0
        if name=="sense" and not on:
            self.sides.reset()
            if self.reader:
                self.reader.clearance.cars.clear()
        if self.reader and (name=="mirror" or (name=="badge" and not self.mirror.isChecked())):
            self.disconnect_game()
            self.poll=0
        self.tick()

    def restack(self,now):
        windows=(*self.sides.lights,*self.widgets.values(),self.setup)
        self.layers.update(self.game_window,windows,self.behind.isChecked(),now)

    def local(self, text):
        return EN.get(text,text) if self.lang=="en" else text

    def switch_language(self):
        self.lang="zh" if self.lang=="en" else "en"
        self.settings.setValue("trayLanguage",self.lang)
        self.settings.sync()
        self.translate_menu()
        self.confirm.update()
        if self.about and self.about.isVisible():
            self.about.set_language(self.lang=="zh")

    def translate_menu(self):
        for item,source in self.local_items:
            item.setText(self.local(source))
        self.translate_status()

    def translate_status(self):
        heading = ("蜘蛛感应" if self.lang=="zh" else NAME) + ("  ·  " + self.local(self.status) if self.status else "")
        self.heading.setText(self.local("蜘蛛感应"))
        self.tray.setToolTip(heading)

    def disconnect_game(self):
        if self.reader:
            self.reader.close()
            self.reader = None

    def suspend(self):
        self.timer.stop()
        self.poll = self.pid = 0
        self.disconnect_game()
        if self.pause_menu:
            self.pause_menu.close()
            self.pause_menu = None
        self.refresh(None, "已隐藏", None, 300)
        for win in self.widgets.values():
            win.frame = None

    def set_startup(self, enabled):
        try:
            login_start.set_enabled(enabled)
        except OSError:
            self.autostart.setChecked(login_start.enabled())
            logging.exception("Could not change startup settings")
            self.startup_error.setVisible(True)
        else:
            self.startup_error.setVisible(False)

    def activate(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            self.open_menu()

    def open_menu(self):
        if not self.closing:
            self.menu.popup(self.tray.geometry().center())

    def preview(self):
        self.locked.setChecked(True)
        self.hide_at = 0 if self.hide_at > time.monotonic() else time.monotonic() + 12
        self.tick()

    def shutdown(self):
        if self.closing:
            return
        self.closing=True
        if self.wake:
            self.wake.setEnabled(False)
        self.tray.hide()
        self.suspend()
        self.settings.sync()

    def refresh(self, frame, status, hwnd, ms):
        self.game_window=hwnd if self.locked.isChecked() else None
        setup = (self.badge.isChecked() and hwnd and status in ("等待驾驶","等待 LMU")
                 and not getattr(self.reader,"on_track",False))
        self.setup.sync(viewport(hwnd) if setup else None, getattr(self.reader,"setup_laps",None),
                        self.lang,time.monotonic())
        if self.status != status:
            self.status = status
            self.translate_status()
        if self.timer.interval() != ms:
            self.timer.setInterval(ms)
        if frame:
            area = self.edit_area if not self.locked.isChecked() and self.edit_area else viewport(hwnd)
            if hwnd and self.locked.isChecked():
                self.last_view=area
            layout = (area,1.0,"short",True,
                      tuple((key,True) for key in self.widgets))
            if layout != self.layout:
                self.layout = layout
                self.reflow()
        if self.sense.isChecked() and frame and hwnd and frame.sides is not None and self.locked.isChecked() and status=="赛道遥测":
            self.sides.update(area,frame.sides,time.monotonic())
        else:
            self.sides.reset()
        now=time.monotonic()
        for key, win in self.widgets.items():
            visible=self.trace.isChecked() if key in ("drive","pedals") else self.mirror.isChecked()
            if win.reveal and (visible or win.isVisible()):
                if frame is None or not visible:
                    win.reveal=Reveal()
                else:
                    value=delta_value(frame.delta)
                    win.reveal.update(value,now)
            show = (
                visible and frame is not None
                and not (key=="pedals" and win.single and win.joined)
                and (key != "standings" or win.variant in MIRROR_MODES)
                and (key != "clock" or win.variant in MIRROR_MODES)
            )
            if show:
                # Avoid queuing the same large side panels at every 25 ms
                # poll. RankMotion's own timer continues animating swaps.
                if key=="standings":
                    if (win.isVisible() and win.frame and win.frame.board is frame.board
                            and now-win.last_board_paint<.4):
                        continue
                    win.last_board_paint=now
                if key=="dash":
                    signature=dash_signature(frame)
                    if win.isVisible() and win.dash_key==signature:
                        continue
                    win.dash_key=signature
                win.frame = frame
                win.language = self.lang
                win.opacity = 140
                if not win.isVisible():
                    win.show()
                if not win.pulse.isActive():
                    win.update()
            elif win.isVisible() or win.pulse.isActive():
                win.frame=None
                win.pulse.stop()
                win.next_paint=0.
                if win.motion:
                    win.motion=RankMotion()
                win.hide()

        self.restack(now)
        if not self.locked.isChecked() and frame:
            self.show_controls()
        else:
            self.confirm.hide()
            for grip in self.grips.values():
                if grip.isVisible():
                    grip.hide()

    def tick(self):
        if self.closing:
            return
        try:
            self.step()
        except Exception:
            if self.errors < 4:
                logging.exception("更新 HUD 失败")
            self.errors += 1
            self.refresh(None, "等待遥测更新", None, 500)

    def step(self):
        now = time.monotonic()
        if not self.running():
            if self.pause_menu is not None:
                self.suspend()
            return
        if self.pause_menu is None:
            self.pause_menu = PauseMenu()
            self.timer.start(100)
        hwnd, pid = foreground()
        if now >= self.poll:
            self.poll = now + 1.2
            game = next(
                (
                    p.pid
                    for p in psutil.process_iter(["name"])
                    if (p.info["name"] or "").lower() == "le mans ultimate.exe"
                ),
                0,
            )
            if game != self.pid and self.reader:
                self.disconnect_game()
            self.pid = game
            if game and self.reader is None and mapped():
                self.reader = Reader(PenaltyCache(ROOT / "penalties.json", game) if self.mirror.isChecked() else None)
        active = self.pid and pid == self.pid
        if self.reader:
            self.reader.show_board=self.reader.mirror=self.mirror.isChecked()
            self.reader.trace=self.trace.isChecked()
            self.reader.sense=self.sense.isChecked() and bool(active) and self.locked.isChecked()
            self.reader.badge=self.badge.isChecked()
            self.reader.allow_notice=bool(active) and self.status!="暂停菜单"
        if not self.locked.isChecked():
            if self.edit_area is None:
                self.edit_area=viewport(hwnd if active else None)
            live=self.reader.sample(now) if self.reader else None
            return self.refresh(live or self.demo, "调整位置", None, 40 if live else 100)
        if now < self.hide_at:
            if not active:
                return self.refresh(self.demo, "示例预览", None, 100)
            self.hide_at = 0
        if self.reader is None:
            return self.refresh(None, "等待 LMU", hwnd if active else None, 500)
        frame = self.reader.sample(now)
        if not active:
            return self.refresh(None, "切出待机", None, 180)
        if frame is None:
            return self.refresh(None, "等待驾驶", hwnd, 90)
        # The online car and session keep advancing behind the local menu.
        # Keep sampling, but hide every overlay including proximity lights.
        if self.pause_menu.update(now,self.pid):
            return self.refresh(None, "暂停菜单", hwnd, 50)
        self.refresh(frame, "赛道遥测", hwnd, 25)


def check_build():
    import tempfile
    global ROOT
    with tempfile.TemporaryDirectory() as folder:
        ROOT=Path(folder)
        app=QApplication(sys.argv)
        app.setQuitOnLastWindowClosed(False)
        client=App(app,None)
        client.timer.stop()
        try:
            client.poll=time.monotonic()+60
            if not (client.sense.isChecked() and client.trace.isChecked() and client.behind.isChecked()
                    and not client.mirror.isChecked() and not client.badge.isChecked()):
                return 5
            client.mirror.setChecked(True)
            client.refresh(client.demo,"示例预览",None,1000)
            for key in ("standings","dash","clock","drive"):
                if client.widgets[key].variant!="short" or client.widgets[key].grab().isNull():
                    return 4
            return int(client.errors!=0 or set(client.grips)!={"row"})
        finally:
            client.shutdown()


def main():
    if sys.argv[1:] == ["--export-source"]:
        bundled = Path(__file__).with_name("source.zip")
        if not bundled.is_file():
            return 2
        try:
            with Path("LMU-Spider-Sense-source.zip").open("xb") as out:
                out.write(bundled.read_bytes())
        except OSError:
            return 1
        return 0
    if "--self-check" in sys.argv:
        return check_build()
    ROOT.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        handlers=[RotatingFileHandler(ROOT / "hud.log", maxBytes=120000, backupCount=1, encoding="utf8")],
        level=logging.WARNING,
    )
    sys.excepthook = lambda *exc: logging.error("GUI", exc_info=exc)
    C.set_last_error(0)
    handle = k.CreateEventW(None, False, False, "Local\\LMU_SpiderSense_2")
    if not handle:
        raise C.WinError(C.get_last_error())
    if C.get_last_error() == 183:
        if "--startup" not in sys.argv:
            k.SetEvent(handle)
        k.CloseHandle(handle)
        return
    C.set_last_error(0)
    try:
        app = QApplication(sys.argv)
        app.setQuitOnLastWindowClosed(False)
        client = App(app, handle)
        if "--preview" in sys.argv and "--startup" not in sys.argv:
            client.preview()
        return app.exec()
    finally:
        k.CloseHandle(handle)


if __name__ == "__main__":
    sys.exit(main())
