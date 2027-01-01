# GPL-3.0-or-later
"""Short same-class race notices based on successive standings packets."""
from collections import deque
from notices import NOTICE_SECONDS


class Traffic:
    def __init__(self):
        self.last=None
        self.ahead=None
        self.behind=None
        self.history=deque()
        self.cooldown={}
        self.notice=None
        self.until=0.

    def update(self,board,now,racing):
        if not racing or (self.last is not None and not 0<=now-self.last<1.):
            self.__init__()
        me=next((r for r in board.rows if r.player),None)
        if not racing or not me or me.pitting or me.status in ("FIN","DQ","DNF"):
            self.__init__()
            return None
        self.last=now
        ranks={r.rank:r for r in board.rows}
        front,rear=ranks.get(me.rank-1),ranks.get(me.rank+1)
        if self.ahead is not None:
            # The former car ahead may already have dropped behind us.
            old=next((r for r in board.rows+board.edges if r.slot==self.ahead),None)
            if old and old.pitting and now>=self.cooldown.get(("pit",old.slot),0):
                self.notice=("pit",old.brand)
                self.until=now+NOTICE_SECONDS
                self.cooldown["pit",old.slot]=now+20
        self.ahead=front.slot if front and not front.pitting else None
        gap=None
        if rear and not rear.pitting and rear.timing.startswith("+") and not rear.timing.endswith("L"):
            try:
                gap=float(rear.timing)
            except ValueError:
                pass
        if not rear or rear.slot!=self.behind or not gap or not 0<gap<10:
            self.history.clear()
            self.behind=rear.slot if rear else None
            if self.notice and self.notice[0]=="closing":
                self.notice=None
        if gap and 0<gap<10:
            q=self.history
            q.append((now,gap))
            while q and now-q[0][0]>5:
                q.popleft()
            # Require a real trend, not just a single scoring correction.
            if (now>=self.until and now>=self.cooldown.get(("closing",rear.slot),0)
                    and now-q[0][0]>=3 and .1<gap<=1.5
                    and q[0][1]-gap>=.4-1e-6 and q[len(q)//2][1]>gap
                    and max(v for t,v in q if now-t<=.4)<=1.6):
                self.notice=("closing",rear.brand)
                self.until=now+NOTICE_SECONDS
                self.cooldown["closing",rear.slot]=now+35
        return self.notice if now<self.until else None
