# GPL-3.0-or-later
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
import hud
from sidelight import Sides,projection
from proximity import Signal
from about import About,LINKS
from PySide6.QtWidgets import QPushButton
from setup_badge import badge_text

app=QApplication([])
app.setQuitOnLastWindowClosed(False)
sys.argv.append("--self-check")
with TemporaryDirectory() as tmp, patch.object(hud.psutil,"process_iter",return_value=[]):
    hud.ROOT=Path(tmp)
    a=hud.App(app,None)
    assert [item.isChecked() for item in a.features]==[True,True,False,False]
    assert a.behind.isChecked()
    a.refresh(a.demo,"示例预览",None,100)
    assert [k for k,w in a.widgets.items() if w.isVisible()]==["drive"]
    a.trace.trigger()
    assert not a.locked.isEnabled() and not a.widgets["drive"].isVisible()
    a.sense.trigger()
    assert not a.timer.isActive() and not a.sides.timer.isActive()
    a.badge.trigger()
    assert a.timer.isActive()
    assert a.language in a.menu.actions() and a.language.menu() is None
    assert a.lang=="en" and a.language.text()=="English/中文"
    a.show_about()
    for lang in ("en","zh"):
        if lang=="zh":
            a.language.trigger()
            assert a.language.text()=="English/中文" and a.sense.text()=="蜘蛛感应"
        assert a.lang==lang
        assert a.heading.text()==a.about.title.text()==("蜘蛛感应" if lang=="zh" else "Spider Sense")
        assert "2.0.1" in a.about.subtitle.text() and "2.0" not in a.tray.toolTip()
        assert not any("2.0" in action.text() for action in a.menu.actions())
        assert a.about.windowTitle().startswith("关于" if lang=="zh" else "About")
        assert badge_text(5.4,lang)=="5.4 LAPS" and badge_text(1,lang)=="1 LAP"
        dlg=About(lang=="zh",a.tray.icon())
        assert not dlg.grab().isNull()
        assert len(dlg.buttons)==4 and all(btn.isVisibleTo(dlg) for btn in dlg.buttons)
        assert dlg.buttons[2].toolTip()=="https://www.youtube.com/@jeweled-lotus"
        assert dlg.buttons[0].toolTip()=="https://github.com/jeweled-lotus"
        assert "GPT6.3Astra" in dlg.thanks.text()
        assert ("让这个想法成为可能" if lang=="zh" else "making this idea possible") in dlg.thanks.text()
        with patch("about.QDesktopServices.openUrl") as opened:
            for btn,(_,url) in zip(dlg.findChildren(QPushButton),LINKS,strict=True):
                btn.click()
                assert opened.call_args[0][0].toString()==url
        dlg.close()
    a.about.close()
    a.shutdown()
    b=hud.App(app,None)
    assert [item.isChecked() for item in b.features]==[False,False,False,True]
    assert b.lang=="zh"
    b.language.trigger()
    assert b.settings.value("trayLanguage")=="en"
    b.shutdown()
print("PASS product defaults, independent toggles, persistence, sleep and bilingual profile buttons")

lights=Sides()
for w,h in [(1920,1080),(2560,1440),(3840,2160),(2560,1080),(3440,1440),(5120,1440)]:
    for direction in (-1,1):
        def offset(p):
            return projection(p*direction,w,h)[0]+w/2
        assert abs(offset(0))<.001 and abs(offset(1)-w/2)<.001
        assert abs(offset(.001)/h/.001-8/9)<.004
        assert abs((w/2-offset(.999))/h/.001-8/9)<.004
        assert all(offset(p/100)<offset((p+1)/100) for p in range(162))
        for p in (0,.05,.42,.86,.99,1.,1.05,1.2,1.62):
            lights.reset()
            sig=Signal(1,p*direction,.2,.96)
            for n in range(20):
                lights.update((-w,100,w,h),(sig,),n/60)
                lights.advance(n/60)
            bottom=lights.lights[-1]
            side=lights.lights[int(direction>0)]
            if p<=1:
                assert bottom.isVisible()
                centre=bottom.blooms[0][0]
                assert abs(centre-w/2-offset(p)*direction)<.001
                if p in (.42,1.):
                    im=bottom.grab().toImage()
                    assert im.pixelColor(min(w-1,round(centre)),im.height()-1).alpha()>180
            if p>=1:
                assert side.isVisible() and abs(side.blooms[0][0]-(2-p)*h)<.001
                assert side.x()==(-w if direction<0 else -side.width())
            if .99<=p<=1.05:
                assert side.isVisible() and bottom.isVisible()
            assert not lights.lights[int(direction<0)].isVisible()
    lights.reset()
    print("PASS light sweep",w,h)
