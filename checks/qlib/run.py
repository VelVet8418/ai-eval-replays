"""Check peak/date alignment in Qlib's isolated data checker with synthetic data."""
import hashlib
import itertools
import json
import math
from pathlib import Path
from types import SimpleNamespace
from typing import Optional

import pandas as pd


ROOT=Path(__file__).resolve().parent
PINS={
    "main":"51dd6cdeded3fb2a869f837c2694d4dd8d5f970511901fef09259731a030fecf",
    "main-fixed":"23d43585b8568ac75b73334c4fa8a3b624da06503927c11dd5e4e166bca5c9ee",
    "2388":"155d0c1f26c79a1ba8e00db68377e25700f93d4f16f6c3c78bb6b57fa2c79d47",
    "2388-fixed":"c39ea3d70fb0368b8c9fd924b80d35a91b267048aac4e39e36fe3d4c7a6bbd10",
}


def load(key):
    raw=(ROOT/(key+".txt")).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=PINS[key]:
        raise ValueError("Reviewed source has changed")
    context={"pd":pd,"Optional":Optional,"logger":SimpleNamespace(info=lambda *_:None)}
    exec(compile(raw,"<reviewed check_large_step_changes>","exec"),context)
    return context["check_large_step_changes"]


def reference(series, dates, threshold):
    peak=threshold
    date=None
    for i,(previous,current) in enumerate(zip(series,series[1:]),1):
        if previous is None or current is None:
            continue
        change=abs(current/previous-1)
        if change>peak:
            date=dates[i]
            peak=change
    return [date,peak] if date else None


def run():
    columns=["open","high","low","close","volume"]
    # Every factor is an exactly representable binary fraction.
    sequences=[]
    for factors in itertools.product((0.25,1.,1.5,2.,4.,8.),repeat=3):
        values=[1.]
        for f in factors:
            values.append(values[-1]*f)
        sequences.append(values)
    sequences.extend([[1.,None,1.,8.],[1.,2.,None,16.],[None,None,None,None],[8.,3.,0.75,0.]])
    dates=pd.date_range("2026-01-01",periods=4)
    labels=dates.strftime("%Y-%m-%d").tolist()
    expected={}
    data={}
    for i,seq in enumerate(sequences):
        name=f"sample{i:03d}"
        idx=pd.MultiIndex.from_product([[name],dates],names=["instrument","datetime"])
        data[name]=pd.DataFrame({k:seq for k in columns},index=idx,dtype=float)
        for k in columns:
            expected[name,k]=reference(seq,labels,3. if k=="volume" else .5)
    rows=[dict(sample=name,column=k,values=sequences[int(name[6:])],expected=out) for (name,k),out in expected.items()]
    for source in PINS:
        checker=SimpleNamespace(data=data,large_step_threshold_price=.5,large_step_threshold_volume=3.)
        frame=load(source)(checker)
        actual={(name,k):[date,float(change)] for name,k,date,change in frame.itertuples(name=None)}
        assert len(actual)==len(frame)
        assert set(actual)=={key for key,out in expected.items() if out is not None}
        for row in rows:
            key=row["sample"],row["column"]
            value=actual.get(key)
            if value is not None:
                assert value[1]==row["expected"][1] and math.isfinite(value[1])
            row[source]=value
        print(source, sum(r[source]==r["expected"] for r in rows),"/",len(rows),"flagged",len(frame))
    assert len(rows)==1100
    assert all(r["main"]==r["2388"] and r["main-fixed"]==r["2388-fixed"]==r["expected"] for r in rows)
    assert any(r["main"]!=r["expected"] for r in rows)
    return rows


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    values=run()
    raw=json.dumps(values,separators=(",",":"),allow_nan=False).encode()
    saved=ROOT/"expected.json"
    if saved.exists():
        assert saved.read_bytes()==raw
        print("All saved rows reproduced")
    else:
        (ROOT/"results.json").write_bytes(raw)
