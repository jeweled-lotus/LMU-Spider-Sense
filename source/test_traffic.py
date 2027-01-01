from types import SimpleNamespace as NS
from dataclasses import replace
from telemetry import example
from traffic import Traffic
from classboard import pending_penalties

player=NS(mNumPenalties=1,mFinishStatus=0,mInPits=True)
for codes,expected in (("D","DT"),("S","SG"),("","PEN")):
    result=NS(lmuResults=lambda idx:{"penalty":codes})
    pending=pending_penalties(result,None,player)
    assert pending==(expected,)
player.mNumPenalties=2
assert pending_penalties(NS(lmuResults=lambda idx:{"penalty":"DS"}),None,player)==("DT","SG")
player.mNumPenalties=0
assert not pending_penalties(result,None,player)
print("PASS live player DT, SG, multiple, generic and cleared penalties")

board=example().board
a,me,b=board.rows
def rows(pit=False,gap=2.2,slot=9):
    return replace(board,rows=(replace(a,pitting=pit),me,replace(b,timing=f"+{gap:.1f}",slot=slot)))
t=Traffic()
assert t.update(rows(True),0,True) is None
assert t.update(rows(),.2,True) is None
assert t.update(rows(True),.4,True)==("pit","BMW")
for n in range(3,20):t.update(rows(True),n*.2,True)
assert t.update(rows(True),4.,True)==("pit","BMW")
for n in range(21,33):t.update(rows(True),n*.2,True)
for n in range(33,42):
    assert t.update(rows(True),n*.2,True)==("pit","BMW")
assert t.update(rows(True),8.5,True) is None
assert not t.update(rows(),8.7,False)
for n in range(30):
    assert t.update(rows(gap=.6),n*.2,True) is None
t=Traffic()
for n in range(20):
    hint=t.update(rows(gap=2.1-.05*n),n*.2,True)
assert hint==("closing","Ferrari")
assert not t.update(rows(gap=.7,slot=27),4,True)
print("PASS pit entry only, sustained closing, steady gap ignored, quiet on change of opponent")

