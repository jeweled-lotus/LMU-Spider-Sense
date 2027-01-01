import sys, time
from types import SimpleNamespace as NS
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
import telemetry as t, hud
from panels import BOXES


def run():
    i = NS(mInRealtime=True, mGamePhase=5)
    s = NS(mIsPlayer=True, mControl=0, mInGarageStall=False, mCurSector1=32, mCurSector2=70)
    assert t.driving(i, s, True, False, True)
    assert not t.driving(i, s, True, True, True)
    assert not t.driving(i, s, True, False, False)
    assert not t.driving(i, s, False, False, True)
    for obj, key, bad in [
        (s, "mInGarageStall", True),
        (s, "mControl", 3),
        (s, "mIsPlayer", False),
        (i, "mInRealtime", False),
        (i, "mGamePhase", 9),
    ]:
        original = getattr(obj, key)
        setattr(obj, key, bad)
        assert not t.driving(i, s, True, False, True)
        setattr(obj, key, original)
    assert t.sector_times(s, 2, 78) == (32, 38, 8)
    assert t.sector_times(s, 1, 52) == (32, 20, 0)
    c = t.Consumption()
    assert c.update(0, (40, 1), False) == (None, None)
    assert c.update(1, (39, 0.98), False) == (None, None)
    assert round(c.update(2, (36, 0.94), False)[0]) == 12
    assert abs(c.update(2, (35, 0.90), False)[1] - 22.5) < 0.0001
    assert abs(c.capacity(120)[0] - 40) < 1e-5 and abs(c.capacity(120)[1] - 25) < 1e-5
    c.update(2, (55, 1), True)
    assert c.update(3, (54, 0.99), False)[0] == 18
    ref = t.LapDelta()
    for n in range(1000):
        ref.compare(10 + n / 10, n / 10, 10, n * 5, 5000, 50, 0, 0, False, 0)
    # With a confirmed reference, zero on the timing line keeps the strip open.
    assert ref.compare(110, 0, 110, 0, 5000, 50, 100, 100, False, 0) == 0
    assert abs(ref.compare(111.1, 1.1, 110, 50, 5000, 50, 100, 100, False, 0) - 0.1) < 0.001
    # Lap clock starts 30 ms after crossing, scoring still shows 4990/5000 m.
    line=t.LapDelta()
    for j in range(1000):
        elapsed=.03+.1*j
        line.compare(10+elapsed,elapsed,10,4990 if j==0 else elapsed*50,5000,50,0,0,False,0)
    assert line.compare(110.03,.03,110,4999,5000,50,100,100,False,0) is None
    for j in range(1,1000):
        clock=.1*j
        diff=line.compare(110+clock,clock,110,clock*50,5000,50,100,100,False,0)
        assert abs(diff)<.001,(clock,diff)
    for dt in (-.34,.37):
        assert abs(line.compare(210+9.4+dt,9.4+dt,210,470,5000,50,100,100,False,0)-dt)<.001
    assert t.LapDelta().compare(19.4,9.4,10,470,5000,50,100,100,False,9.37) is None
    for elapsed,best,raw in [(37.491,185.464,-69.54138),(18,230,-184.06),(234,120,184.06)]:
        assert t.LapDelta().compare(10+elapsed,elapsed,10,1854,5781,54,0,best,False,raw)==raw
    print("PASS late scoring across start, matched pace all lap, faster and slower at same location")
    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    with TemporaryDirectory() as tmp:
        hud.ROOT = Path(tmp)
        a = hud.App(app, None)
        a.timer.stop()
        a.pid = 52
        a.poll = time.monotonic() + 100
        a.mirror.setChecked(True)
        f = t.example()
        a.reader = NS(sample=lambda now: f, close=lambda: None)
        with patch.object(hud, "foreground", return_value=(None, 52)), patch.object(
                a.pause_menu,"update",return_value=False) as paused:
            a.step()
            assert all(w.isVisible() == (k!="pedals") for k, w in a.widgets.items())
            app.processEvents()
            for key, w in a.widgets.items():
                if not w.isVisible():
                    continue
                assert w.windowFlags() & Qt.WindowTransparentForInput
                assert w.windowFlags() & Qt.WindowDoesNotAcceptFocus
                geom = w.geometry()
                print(key, geom, w.devicePixelRatioF())
                assert app.primaryScreen().geometry().contains(geom)
                if "--screen" in sys.argv:
                    w.grab().save("../" + key + ".png")
            assert a.layout[1]==1.0
            assert all(w.variant=="short" for w in a.widgets.values())
            f.delta=None
            a.step()
            assert "delta" not in a.widgets and a.widgets["dash"].isVisible()
            for value in (-184.06,-69.54,-3,3,184.06):
                f.delta=value
                a.step()
                assert a.widgets["clock"].isVisible() and a.widgets["dash"].isVisible()
            f.delta=0
            a.step()
            assert a.widgets["clock"].isVisible()
            assert a.widgets["standings"].isVisible() and a.widgets["drive"].isVisible()
            assert a.reader.show_board
            f.warnings = ("左后爆胎", "车身受损")
            a.step()
            assert "alerts" not in a.widgets
            # Even a lit side must clear immediately on entering qualifying.
            a.sides.timer.start(16)
            f.sides=None
            a.refresh(f,"赛道遥测",1,25)
            assert not a.sides.timer.isActive()
            f.sides=(None,None,None)
            # Local menu opens while fresh race packets continue to arrive.
            paused.return_value=True
            with patch.object(a.sides,"reset") as reset:
                a.step()
                assert not any(w.isVisible() for w in a.widgets.values())
                assert a.status=="暂停菜单" and not a.setup.isVisible()
                reset.assert_called_once()
            paused.return_value=False
            a.step()
            assert a.widgets["drive"].isVisible() and a.widgets["clock"].isVisible()
            assert "alerts" not in a.widgets
            print("PASS multiplayer pause hides overlays with live telemetry; resume restores HUD")
            a.reader.sample = lambda now: None
            a.step()
            assert not any(w.isVisible() for w in a.widgets.values())
            a.reader.sample = lambda now: f
            a.step()
            a.enabled.setChecked(False)
            assert not any(w.isVisible() for w in a.widgets.values())
            assert not a.settings.value("display",type=bool)
            assert a.reader is None and not a.timer.isActive()
            game=NS(pid=52,info={"name":"Le Mans Ultimate.exe"})
            with patch.object(hud.psutil,"process_iter",return_value=[game]), \
                    patch.object(hud,"mapped",return_value=True), \
                    patch.object(hud,"Reader",return_value=NS(sample=lambda now:f,close=lambda:None)), \
                    patch.object(hud.PauseMenu,"update",return_value=False):
                a.enabled.setChecked(True)
            assert a.timer.isActive()
            assert a.widgets["drive"].isVisible() and a.widgets["dash"].isVisible()
        with patch.object(hud, "foreground", return_value=(None, 53)):
            a.step()
            assert not any(w.isVisible() for w in a.widgets.values())
            a.preview()
            assert a.widgets["dash"].isVisible()
            a.preview()
            assert not a.widgets["dash"].isVisible()
        a.shutdown()
    print(
        "PASS driving, paused, garage, menu, foreground, display settings, mouse pass-through, sectors, consumption"
    )


if __name__ == "__main__":
    run()
