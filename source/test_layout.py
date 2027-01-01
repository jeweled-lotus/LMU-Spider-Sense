"""Integration smoke test for the fixed short mirror and no controller or game access."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt,QTimer,QSettings,QPoint
from PySide6.QtTest import QTest
import time
import hud
from placement import rectangles,snapped
app=QApplication([])
app.setQuitOnLastWindowClosed(False)
with TemporaryDirectory() as temp, patch.object(hud.psutil,"process_iter",return_value=[]):
    hud.ROOT=Path(temp)
    previous=QSettings(str(hud.ROOT/'display.ini'),QSettings.IniFormat)
    previous.setValue("mfdLayout","mirror")
    previous.setValue("deltaStyle","inline")
    previous.setValue("mirror",True)
    previous.setValue("trayLanguage","zh")
    previous.sync()
    a=hud.App(app,None)
    a.last_view=(0,0,1920,1080)
    a.locked.setChecked(False)
    a.timer.stop()
    assert a.grips["row"].isVisible()
    assert {k for k,g in a.grips.items() if g.isVisible()}=={"row"}
    assert [i.text() for i in a.menu.actions() if i.isEnabled() and not i.isSeparator()]==[
        "总开关","蜘蛛感应","油刹曲线","后视镜 HUD","预计圈数",
        "置于其他叠加层下方","锁定位置","开机启动","English/中文","关于","退出"]
    assert not a.startup_error.isVisible()
    with patch.object(hud.login_start,"set_enabled",side_effect=OSError), patch.object(hud.logging,"exception"):
        a.autostart.trigger()
        assert a.startup_error.isVisible() and not a.startup_error.isEnabled()
    assert a.language.menu() is None
    assert a.autostart.text()=="开机启动"
    assert a.settings.value("trayLanguage")=="zh"
    a.language.trigger()
    assert a.language.text()=="English/中文" and a.sense.text()=="Spider Sense"
    assert a.autostart.text()=="Start with Windows" and a.settings.value("trayLanguage")=="en"
    assert not hasattr(a,"dock") and not hasattr(a,"delta_style")
    assert a.widgets["clock"].variant=="short" and a.widgets["clock"].snap_edges
    with patch.object(hud.login_start,"set_enabled") as switch:
        initial=a.autostart.isChecked()
        a.autostart.trigger()
        switch.assert_called_once_with(not initial)
        assert not a.startup_error.isVisible()
        a.autostart.trigger()
        switch.assert_called_with(initial)
    for size in [(1920,1080),(3840,2160),(2560,1440),(1536,864)]:
        for z in [.8,.9,1,1.1,1.2]:
            geo,areas=rectangles((0,0,*size),z,"B",True,{n:True for n in a.widgets},None)
            t=areas["mfd"]
            assert set(a.grips)=={"row"}
            assert geo["dash"]==t and t.left()==round(844*size[0]/3840)
            assert a.widgets["dash"].geometry().contains(a.areas["mfd"])
            if z==1:
                assert t.top()==round(1624*size[1]/2160) and t.bottom()+1==round(2120*size[1]/2160)
            geo,areas=rectangles((0,0,*size),z,"above",True,{n:True for n in a.widgets},None)
            t=areas["mfd"]
            assert t.left()==round(40*size[0]/3840)
            assert t.bottom()+1==round(1620*size[1]/2160)
            assert t.top()>round(1128*size[1]/2160)
            if z==1:
                assert t.right()+1==round(840*size[0]/3840)
            geo,areas=rectangles((0,0,*size),z,"split",True,{n:True for n in a.widgets},None)
            assert areas["mfd"]==t
            if z==1:
                assert t.top()==round(1492*size[1]/2160)
            panels,short=rectangles((0,0,*size),z,"short",True,{n:True for n in a.widgets},None)
            assert panels["drive"]==geo["drive"]
            assert abs(short["clock"].width()-1400*size[0]/3840)<=1
            assert short["standings"].right()+1==round((1220+48*z)*size[0]/3840)
            assert short["mfd"].left()==round((2621-48*z)*size[0]/3840)
            assert short["mfd"].height()==short["standings"].height()
            assert short["clock"].top()==0 and short["clock"].bottom()+1==round(240*size[1]/2160)
            assert short["clock"].bottom()<round(257*size[1]/2160)
    assert a.widgets["clock"].glass_style=="led"
    assert not hasattr(a,"numerals") and not hasattr(a,"zoom")
    a.place_group("delta",QPoint(455,289),False)
    from placement import storage_group
    for variant in ("short",):
        for fixed in ("standings","mfd","clock"):
            a.settings.setValue("placement/"+storage_group(fixed,variant)+"/x",.2)
            a.settings.setValue("placement/"+storage_group(fixed,variant)+"/y",.8)
    original=dict(a.areas)
    for fixed in ("standings","mfd","clock"):
        a.place_group(fixed,QPoint(50,305),False)
        a.center_group(fixed,"xy")
    a.reflow()
    assert original==a.areas
    assert set(a.grips)=={"row"}
    a.place_group("standings",QPoint(105,281),False)
    assert a.widgets["clock"].isVisible() and a.widgets["standings"].isVisible()
    assert "delta" not in a.areas
    assert a.areas["mfd"]==rectangles((0,0,1920,1080),1,"short",True,{n:True for n in a.widgets},None)[1]["mfd"]
    assert a.grips["row"].isVisible() and a.widgets["drive"].isVisible()
    a.place_group("mfd",QPoint(127,352),False)
    a.restore_positions("mfd")
    assert a.areas["mfd"]==rectangles((0,0,1920,1080),1,"short",True,{n:True for n in a.widgets},None)[1]["mfd"]
    a.restore_positions()
    assert a.areas["standings"].topLeft()==QPoint(286,10)
    assert a.widgets["drive"].geometry()==a.areas["row"] and not a.widgets["pedals"].isVisible()
    for group in ("row",):
        for x in (0,1900):
            for y in (0,1080):
                a.place_group(group,QPoint(x,y),True)
                r=a.areas[group]
                assert (r.x() if not x else 1920-r.x()-r.width())==20
                assert (r.y() if not y else 1080-r.y()-r.height())==(10 if group=="mfd" and not y else 20)
        a.place_group(group,QPoint(2,4),False)
        assert a.areas[group].topLeft()==QPoint(2,4)
        a.center_group(group,'x')
        assert abs(a.areas[group].center().x()-959)<=1 and a.areas[group].y()==4
        a.center_group(group,'y')
        assert abs(a.areas[group].center().y()-539)<=1
        a.restore_positions(group)
        initial=dict(a.areas)
        if group!="row":
            a.place_group(group,QPoint(270,150),True)
            assert all(a.areas[n]==initial[n] for n in initial if n!=group)
            a.place_group(group,initial[group].topLeft()+QPoint(3,3),True)
            assert a.areas==initial
            assert not a.settings.contains("placement/"+group+"/x")
        grip = a.grips[group]
        QTest.mousePress(grip,Qt.LeftButton,Qt.NoModifier,QPoint(10,10))
        QTest.mouseMove(grip,QPoint(11,11)-grip.pos())
        QTest.mouseRelease(grip,Qt.LeftButton,Qt.NoModifier,QPoint(10,10))
        assert a.areas[group].topLeft()==QPoint(20,10 if group=="mfd" else 20),a.areas[group]
        a.center_group(group,'xy')
        settings=QSettings(str(hud.ROOT/'display.ini'),QSettings.IniFormat)
        for size in [(1920,1080),(3840,2160),(2560,1440)]:
            for z in [.8,1,1.2]:
                for v in ("short",):
                    for single in [True]:
                        geo,areas=rectangles((0,0,*size),z,v,single,{n:True for n in a.widgets},settings)
                        r=areas[group]
                        if single:
                            assert geo["drive"]==areas["row"]
                            assert abs(geo["drive"].center().x()-geo["pedals"].center().x())<=1
                        assert abs(r.x()*2+r.width()-size[0])<=1
                        assert abs(r.y()*2+r.height()-size[1])<=1
        a.restore_positions(group)
    assert a.confirm.isVisible() and not a.confirm.grab().isNull()
    for x,y,w,h in [(0,0,1920,1080),(-2560,120,2560,1440),(0,0,3840,2160)]:
        a.confirm.dock_top((x,y,w,h))
        assert abs(a.confirm.geometry().center().x()-(x+w//2))<=1
        assert 0<=a.confirm.y()-y<=16
    a.confirm.dock_top(a.edit_area)
    a.center_group("delta","x")
    QTest.mouseClick(a.confirm,Qt.LeftButton)
    assert a.locked.isChecked() and not a.confirm.isVisible()
    saved=QSettings(str(hud.ROOT/'display.ini'),QSettings.IniFormat)
    assert not saved.contains("placement/delta/x")
    a.locked.setChecked(False)
    assert a.confirm.isVisible()
    a.enabled.setChecked(False)
    assert a.locked.isChecked() and not a.confirm.isVisible()
    a.enabled.setChecked(True)
    print("PASS top-center confirm, persisted positions, auto-hide and relock")
    assert a.errors==0 and not any(g.isVisible() for g in a.grips.values())
    assert all(w.windowFlags()&Qt.WindowTransparentForInput for w in a.widgets.values())
    a.timer.stop()
    print('PASS grip drag, all four corners, both axes, bypass, persistence, resets, zoom and fixed short mirror')
    QTimer.singleShot(950,app.quit)
    app.exec()
    assert a.closing
    print("PASS tray menu, bilingual options and shutdown")
