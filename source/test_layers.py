"""Deterministic stack checks and an optional real desktop test with our own windows."""
from unittest.mock import patch
import layers
from layers import seat,user,PREV
import sys

def simulate(order):
    def previous(hwnd,cmd):
        at=order.index(hwnd)
        return order[at-1] if at else None
    def position(hwnd,anchor,*rest):
        assert hwnd in (6,7,8)
        order.remove(hwnd)
        order.insert(order.index(anchor)+1 if anchor else 0,hwnd)
    with patch.object(user,"GetWindow",side_effect=previous), patch.object(user,"SetWindowPos",side_effect=position) as setpos:
        seat(5,(6,7,8))
        assert order==[1,2,8,7,6,5,4],order
        setpos.reset_mock()
        seat(5,(6,7,8))
        setpos.assert_not_called()

simulate([8,7,6,1,2,5,4])
simulate([1,2,7,8,6,5,4])
simulate([1,6,2,5,8,7,4])
print("PASS unnamed third-party windows stay ordered above all LMU Spider Sense surfaces")

if "--desktop" in sys.argv:
    from PySide6.QtWidgets import QApplication,QWidget
    from PySide6.QtCore import Qt
    app=QApplication([])
    assert app.platformName()=="windows"
    def surface(top):
        flags=Qt.Tool|Qt.FramelessWindowHint|Qt.WindowDoesNotAcceptFocus|Qt.WindowTransparentForInput
        item=QWidget(None,flags|Qt.WindowStaysOnTopHint if top else flags)
        item.setAttribute(Qt.WA_ShowWithoutActivating)
        item.setGeometry(-8000,-8000,8,8)
        item.show()
        app.processEvents()
        return item
    def verify(game,external,own):
        base=int(game.winId())
        ids=tuple(int(x.winId()) for x in own)
        seat(base,ids)
        app.processEvents()
        here=base
        for expected in ids:
            here=user.GetWindow(here,PREV)
            assert here==expected,(here,expected)
        seen=set()
        while here and here not in seen:
            seen.add(here)
            here=user.GetWindow(here,PREV)
        assert all(int(x.winId()) in seen for x in external)
    for top in (False,True):
        for first in (True,False):
            game=surface(top)
            a,b=[surface(True) for _ in range(2)]
            own,other=([a],[b]) if first else ([b],[a])
            own.append(surface(True))
            verify(game,other,own)
            own[0].hide()
            verify(game,other,own[1:])
            own[0].show()
            verify(game,other,own)
            other.append(surface(True))
            verify(game,other,own)
            for w in [game,*own,*other]:
                w.close()
            app.processEvents()
    print("PASS Win32 order, game topmost or normal, both launch orders, hide/show and late overlays")
