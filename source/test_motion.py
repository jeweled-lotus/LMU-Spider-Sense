"""Offline timing, identity and painting checks for the two mirror wings."""
from dataclasses import replace
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage, QPainter, QColor
from classboard import Board, Entry
from rank_motion import RankMotion
from telemetry import example
from panels import Panel, delta_value, lap_time, FUEL, BLUE

app=QApplication([])
data=example()

def board(order):
    me=order.index(4)+1
    rows,edges=[],[]
    for rank,slot in enumerate(order,1):
        if abs(rank-max(2,me))>2:
            continue
        r=Entry(rank,"K Lee" if slot!=4 else "S Moss","+1.2","M",66,"",slot==4,slot=slot)
        (rows if abs(rank-max(2,me))<2 else edges).append(r)
    return Board("GT3",len(order),tuple(rows),tuple(edges))

base=board([1,2,3,4,5,6,7])
def step(new,sign):
    m=RankMotion()
    def pos(t):
        return {s.row.slot:s.offset for s in m.frame(new,t)}
    m.frame(base,0)
    assert pos(.2)[4]==0
    assert abs(pos(.36)[4]-sign*.5)<.001
    assert pos(.53)[4]*sign>.97
    assert 0<pos(.65)[4]*sign<1
    assert pos(.8)[4]==0
    assert all(s.offset==s.row.rank-next(r.rank for r in new.rows if r.player)
               for s in m.frame(new,.81))
    assert len(m.frame(Board(),.95))==len(new.rows)+len(new.edges)
    assert not m.frame(Board(),1.3)

up=board([1,2,4,3,5,6,7])
step(up,-1)
step(board([1,2,3,5,4,6,7]),1)
m=RankMotion()
m.frame(base,0)
rear=board([1,2,3,4,6,5,7])
m.frame(rear,.2)
pos={s.row.slot:s.offset for s in m.frame(rear,.3)}
assert pos[4]==0 and 1<pos[5]<pos[6]<2
assert m.frame(rear,.52)[1].offset==0
m.frame(base,.6)
m.frame(up,.8)
old=m.frame(up,1.)
new=m.frame(base,1.)
assert {s.row.slot:s.offset for s in old if s.alpha>.01} == {s.row.slot:s.offset for s in new if s.alpha>.01}
assert all(s.offset==s.row.rank-4 for s in m.frame(base,1.6))
assert all(s.offset==s.row.rank-3 for s in m.frame(up,3.0))
print("PASS player passes, loss of position, rear swap, mid-animation reversal, dropped frames and re-entry")

# P1 and P2 share a viewport. Swapping them leaves P3 in place.
leader=board([4,1,2,3,5])
second=board([1,4,2,3,5])
for before,after,sign in ((second,leader,-1),(leader,second,1)):
    m=RankMotion()
    m.frame(before,0.)
    for n in range(28):
        poses={p.row.slot:p.offset for p in m.frame(after,.1+n/60)}
        assert -1<=poses[4]<=0 and -1<=poses[1]<=0 and poses[2]==1 and poses[3]==2
        if n:
            assert sign*(poses[4]-prev)>=0
        prev=poses[4]
    assert poses[4]==(-1 if sign==-1 else 0)
last=board([1,2,3,4])
assert next(p.offset for p in RankMotion().frame(last,0.) if p.row.player)==0
print("PASS leader in top row, smooth P1/P2 exchange with stationary third and unchanged last place")

def render(key, mode, frame, poses=None):
    im=QImage(696,220,QImage.Format_ARGB32_Premultiplied)
    im.fill(0)
    p=QPainter(im)
    Panel(p,key,frame,140,mode,True,True,None,"led",poses)
    p.end()
    return im

leader_frame=replace(data,board=leader)
with_fourth=render("standings","short",leader_frame)
without=render("standings","short",replace(leader_frame,board=replace(leader,edges=())))
assert with_fourth.copy(0,0,660,184)==without.copy(0,0,660,184)
assert with_fourth.copy(0,184,660,36)!=without.copy(0,184,660,36)
print("PASS leading driver keeps fourth place at lower edge during P1/P2 swaps")

for mode in ("short",):
    m=RankMotion()
    m.frame(base,0)
    frames=[]
    for t in (.2,.3,.36,.52,.64,.8):
        frame=replace(data,board=up)
        frames.append(render("standings",mode,frame,m.frame(up,t)))
    assert all(a!=b for a,b in zip(frames,frames[1:]))
    assert frames[-1]==render("standings",mode,frame)
    main=render("standings",mode,replace(data,board=replace(up,edges=())))
    assert frames[-1].copy(0,32,696,156)==main.copy(0,32,696,156)
    for y in [0,196]:
        assert frames[-1].copy(0,y,696,24)!=main.copy(0,y,696,24)
    empty=render("dash",mode,replace(data,fuel=0,energy=0))
    for level in (-1,0,.01,.5,1):
        im=render("dash",mode,replace(data,fuel=data.tank*level,energy=level))
        for y,color in ((31,FUEL),(93,BLUE)):
            assert im.pixelColor(375,y)==empty.pixelColor(375,y)
            if level>=.5:
                assert im.pixelColor(397,y+4)==QColor(color)
            if level==.5:
                assert im.pixelColor(510,y+9)==QColor(color)
                assert im.pixelColor(521,y+9)!=QColor(color)
            if level==1:
                # The 31px outer inset places both arcs around (645, 51).
                assert im.pixelColor(663,y+22)==QColor(color)
                assert im.pixelColor(663,y+5)!=QColor(color)
                assert im.pixelColor(655,y+5)==QColor(color)
                assert im.pixelColor(666,y+22)!=QColor(color)
assert delta_value(-.238)==-.24 and lap_time(109.726)=="1:49.73"
print("PASS edge visibility, no duplicate rows, rounded fuel/energy levels and separate delta/lap precision")
