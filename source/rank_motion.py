# GPL-3.0-or-later
"""Interpolate class order in units of one row, independently of scoring ticks."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Pose:
    row: object
    offset: float
    alpha: float = 1.0


def ease(t):
    t = min(1., max(0., t))
    return t*t*(3-2*t)


def static_rows(board):
    me = next((r for r in board.rows if r.player), None)
    if me is None:
        return ()
    # Keep P2 in the middle when taking the lead, so P3 stays in view.
    center_rank = max(2, me.rank)
    return tuple(Pose(r, r.rank-center_rank) for r in board.rows + board.edges)


class RankMotion:
    SWAP = .32
    FOLLOW = .26

    def __init__(self):
        self.identity = None
        self.start = {}
        self.last_time = None
        self.target = {}
        self.order = None
        self.started = 0.
        self.follow = 0

    def sample(self, now):
        elapsed = now-self.started
        if not self.start or elapsed >= self.SWAP + (self.FOLLOW if self.follow else 0):
            self.start.clear()
            return tuple(self.target.values())
        move = ease(elapsed/self.SWAP)
        camera = self.follow*(move-ease((elapsed-self.SWAP)/self.FOLLOW))
        poses = []
        for slot, end in self.target.items():
            begin = self.start.get(slot)
            if begin is None:
                begin = Pose(end.row, -3 if end.offset < 0 else 3, 0.)
            offset = begin.offset + (end.offset-begin.offset)*move + camera
            poses.append(Pose(end.row, offset, begin.alpha+(1-begin.alpha)*move))
        for slot, begin in self.start.items():
            if slot not in self.target and move < 1:
                exit_at = -3 if begin.offset < 0 else 3
                poses.append(Pose(begin.row, begin.offset+(exit_at-begin.offset)*move,
                                  begin.alpha*(1-move)))
        return poses

    def frame(self, board, now):
        me = next((r for r in board.rows if r.player), None)
        if me is None:
            # One incomplete scoring packet shouldn't clear all five cars.
            if self.last_time is not None and 0 <= now-self.last_time < .35:
                return self.sample(now)
            self.identity = None
            self.start.clear()
            return ()
        target = {pose.row.slot:pose for pose in static_rows(board)}
        if None in target or len(target) != len(board.rows)+len(board.edges):
            self.identity = None
            self.start.clear()
            return static_rows(board)
        identity = board.group, me.slot
        order = tuple((key, pose.row.rank) for key,pose in target.items())
        if identity != self.identity or not 0 <= now-self.last_time < .75:
            self.start.clear()
        elif order != self.order:
            # Retarget from the actual in-flight positions, including quick repasses.
            self.start = {item.row.slot:item for item in self.sample(now) if item.alpha > .01}
            # Only follow changes of the *viewport*. P1 and P2 swap
            # in place, without first sliding the leader past the top edge.
            old_rank = self.target[me.slot].row.rank
            self.follow = max(-1, min(1, max(2,me.rank)-max(2,old_rank)))
            self.started = now
        self.identity, self.order, self.target, self.last_time = identity, order, target, now
        return self.sample(now)


class Reveal:
    """The drive strip and mirror use the same travel time and easing."""
    def __init__(self):
        self.value=None
        self.goal=self.origin=0.
        self.started=0.

    def amount(self,now):
        duration=.225 if self.goal else .155
        t=ease((now-self.started)/duration)
        return self.origin+(self.goal-self.origin)*t

    def update(self,value,now):
        target=float(value is not None)
        if target!=self.goal:
            self.origin=self.amount(now)
            self.started=now
            self.goal=target
        if value is not None:
            self.value=value
        if not target and self.amount(now)<=0:
            self.value=None

    def moving(self,now):
        return abs(self.amount(now)-self.goal)>.00001
