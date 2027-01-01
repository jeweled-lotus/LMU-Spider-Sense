"""Check work actually stops, including the tray wake-up."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest.mock import Mock,patch
import sys
from PySide6.QtCore import QSettings
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
import hud

app=QApplication([])
app.setQuitOnLastWindowClosed(False)
sys.argv.append("--self-check")
event=hud.k.CreateEventW(None,False,False,None)
assert event
with TemporaryDirectory() as tmp, patch.object(hud.psutil,"process_iter",return_value=[]) as processes:
    hud.ROOT=Path(tmp)
    prefs=QSettings(str(hud.ROOT/"display.ini"),QSettings.IniFormat)
    prefs.setValue("display",False)
    prefs.sync()
    client=hud.App(app,event)
    try:
        assert not client.timer.isActive() and client.reader is None
        with patch.object(client.menu,"popup") as popup:
            hud.k.SetEvent(event)
            QTest.qWait(100)
            popup.assert_called_once()
        processes.assert_not_called()
        client.enabled.trigger()
        assert client.timer.isActive() and processes.called
        reader=NS(close=Mock())
        client.reader=reader
        with patch.object(hud,"viewport",return_value=(0,0,1920,1080)):
            for _ in range(20):
                client.refresh(client.demo,"赛道遥测",1,25)
            assert client.widgets["drive"].isVisible()
            client.sides.timer.start(16)
            client.widgets["clock"].pulse.start(100)
            client.enabled.trigger()
            assert not any(w.pulse.isActive() or w.isVisible() for w in client.widgets.values())
            assert not client.sides.timer.isActive() and not client.timer.isActive()
            assert client.pause_menu is client.reader is None
            reader.close.assert_called_once()
            processes.reset_mock()
            client.tick()
            QTest.qWait(400)
            processes.assert_not_called()
            client.enabled.trigger()
            assert client.timer.isActive() and processes.called
    finally:
        client.shutdown()
        hud.k.CloseHandle(event)
print("PASS disabled launch, tray wake, direct redraws, full sleep and reconnect")
