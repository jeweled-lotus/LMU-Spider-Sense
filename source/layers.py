# GPL-3.0-or-later
"""Place only our own surfaces directly above the foreground game."""
import ctypes as c
from ctypes import wintypes as w
from PySide6.QtWidgets import QApplication

user=c.WinDLL("user32",use_last_error=True)
user.GetWindow.argtypes=[w.HWND,w.UINT]
user.GetWindow.restype=w.HWND
user.GetForegroundWindow.restype=w.HWND
user.SetWindowPos.argtypes=[w.HWND,w.HWND,c.c_int,c.c_int,c.c_int,c.c_int,w.UINT]
user.GetWindowLongW.argtypes=[w.HWND,c.c_int]
FLAGS=0x1|0x2|0x10|0x200  # no resize, move, activation or owner reordering
PREV=3
TOPMOST=-1


def seat(game, handles):
    # handles in back-to-front order. Skip the contiguous part if complete.
    above=user.GetWindow(game,PREV)
    count=0
    while above in handles and count<len(handles):
        if handles[count]!=above:
            break
        count+=1
        above=user.GetWindow(above,PREV)
    if count==len(handles):
        return
    # If our own layers are inverted, find a stable external anchor first.
    for _ in handles:
        if above not in handles:
            break
        above=user.GetWindow(above,PREV)
    if above in handles:
        return
    if not above:
        above=TOPMOST if user.GetWindowLongW(game,-20)&8 else 0
    for handle in handles:
        user.SetWindowPos(handle,above,0,0,0,0,FLAGS)


class Layers:
    def __init__(self):
        self.key=None
        self.due=0.

    def update(self,game,windows,lower,now):
        if QApplication.platformName()!="windows":
            return
        ids=tuple(int(win.winId()) for win in windows if win.isVisible())
        if not ids:
            self.key=None
            return
        key=(game,ids,lower)
        if self.key==key and (not lower or now<self.due):
            return
        if lower and game:
            if user.GetForegroundWindow()!=game:
                self.key=None
                return
            seat(game,ids)
        else:
            for handle in ids:
                user.SetWindowPos(handle,TOPMOST,0,0,0,0,FLAGS)
        self.key=key
        self.due=now+.25
