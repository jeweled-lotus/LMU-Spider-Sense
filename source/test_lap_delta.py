# GPL-3.0-or-later
"""A multi-lap replay with distinct sector pacing and asynchronous scoring."""
from lap_delta import LapDelta

ref=LapDelta()
def drive(start, times, last=-1, best=-1, out=False, cut=False):
    samples={}
    for sec,duration in enumerate(times):
        for n in range(200):
            t=sum(times[:sec])+n*duration/200
            samples[sec,n]=ref.compare(start+t,0 if out else t,0 if out else start,
                 sec*1000+n*5,3000,1000/duration,last,best,out and t<4,0,
                 invalid=out or (cut and t>24))
    return samples

assert all(v is None for v in drive(50,(20,20,20),out=True).values())
assert all(v is None for v in drive(110,(20,20,20)).values())
assert ref.compare(170,0,170,2998,3000,50,60,60,False,0) is None
second=drive(170,(22,19,20.5),60,60)
assert second[0,0]==0 and second[1,0]==2 and second[2,0]==1
assert second[1,100]==1.5 and second[2,100]==1.25
third=drive(231.5,(21,17,20),61.5,60,cut=True)
assert third[1,0]==1 and third[2,0]==-2
fourth=drive(289.5,(21,19,19),-1,60)
assert fourth[1,0]==1 and fourth[2,0]==0 and fourth[2,100]==-.5
assert ref.saved[-1]==(3000,60)
print("PASS cumulative lap through both splits, slower lap and invalid lap cannot replace best")

assert ref.compare(348.5,0,348.5,0,3000,50,61.5,60,False,0)==0
assert ref.compare(348.6,.1,348.5,5,3000,50,59,59,False,0)<0
assert ref.saved[-1]==(3000,59)
assert ref.compare(349,.5,348.5,25,3000,50,59,59,True,0) is None
print("PASS delayed PB, crossed-line clock and pit entry")

def native(raw):
    return LapDelta().compare(63,53,10,2500,3000,50,64,60,False,raw)
assert native(3.5)==3.5 and native(-2.75)==-2.75
assert native(52.98) is None and native(float("nan")) is None
print("PASS raw cumulative difference with no splits or local history")

ref=LapDelta()
for n in range(600):
    ref.compare(10+n*.1,n*.1,10,n*5+(400 if n>=100 else 0),3000,50,-1,-1,False,0)
ref.compare(70,0,70,0,3000,50,60,60,False,0)
assert ref.saved is None
print("PASS distance discontinuity rejected")
