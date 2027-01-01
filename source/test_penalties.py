from tempfile import TemporaryDirectory
from pathlib import Path
from types import SimpleNamespace as NS
from penalties import PenaltyCache
from tinypedal.process.session import LMUResults
from classboard import race_status
import json

def verify(lines, driver):
    i=NS(mTrackName=b"Monza",mSession=10,mStartET=45000.,mEndET=1800.,mCurrentET=1505.,mNumVehicles=1)
    v=NS(mID=4,mTotalLaps=11,mFinishStatus=0,mNumPenalties=2,mDriverName=driver,mInPits=False,mInGarageStall=False,mPitState=0)
    scoring=NS(scoringInfo=i,vehScoringInfo=[v])
    def status(r):
        return race_status(NS(lmuResults=lambda index:r.data.get(driver,{})),0,v)
    r=LMUResults()
    assert status(r)=="PEN"
    for line in lines: r.update(line)
    assert r.data[driver]["penalty"]=="DD" and status(r)=="DT"
    with TemporaryDirectory() as d:
        path=Path(d)/"penalties.json"
        PenaltyCache(path,3012)._update(scoring,r,500)
        original=path.read_bytes()
        assert driver not in original
        def reopen(pid=3012,now=506):
            path.write_bytes(original)
            fresh=LMUResults()
            PenaltyCache(path,pid)._update(scoring,fresh,now)
            return status(fresh)
        assert reopen()=="DT"
        assert reopen(2)=="PEN" and reopen(now=720)=="PEN"
        for obj,attr,value in [(i,"mStartET",80),(i,"mCurrentET",12),(i,"mTrackName",b"Spa"),(i,"mSession",5),(v,"mID",32),(v,"mTotalLaps",1),(v,"mNumPenalties",1)]:
            prev=getattr(obj,attr)
            setattr(obj,attr,value)
            assert reopen()=="PEN"
            setattr(obj,attr,prev)
        v.mNumPenalties=0
        assert reopen()=="" and not path.exists()
        v.mNumPenalties=2
        r=LMUResults()
        r.update(b'<Penalty Driver="'+driver+b'" Penalty="Stop/Go">1st=Drive Thru</Penalty>')
        assert status(r)=="SG"
    print("PASS both DT events, SG priority, count-only PEN, same race recovery, mismatches, expiry and clearing")

if __name__=="__main__":
    verify([b'  <Penalty Driver="Test" ID="%d" Penalty="Drive Thru"/> ' % n for n in range(2)],b"Test")
