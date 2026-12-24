"""Validate the saved synthetic Qlib reports offline without pandas."""
from pathlib import Path
from datetime import date, timedelta
import hashlib
import itertools
import json

data=Path(__file__).with_name("expected.json").read_bytes()
if not __debug__:
    raise RuntimeError("Require assertions")
assert hashlib.sha256(data).hexdigest()=="be4b7d8943d46f29572778092f45e12b8cbfabd35e5dc34a35717ed1018e3601"
rows=json.loads(data)
columns=["open","high","low","close","volume"]
remaining=set(itertools.product((f"sample{i:03d}" for i in range(220)),columns))
flagged=corrected=0
for row in rows:
    remaining.remove((row["sample"],row["column"]))
    threshold=3.0 if row["column"]=="volume" else 0.5
    values=row["values"]
    changes=[(i,abs(b-a)/a) for i,(a,b) in enumerate(zip(values,values[1:]),1)
             if a is not None and b is not None and abs(b-a)>threshold*a]
    if not changes:
        assert all(row[k] is None for k in ["expected","main","2388","main-fixed","2388-fixed"])
        continue
    flagged+=1
    idx,peak=max(changes,key=lambda item:item[1])
    expected=[str(date(2026,1,1)+timedelta(days=idx)),peak]
    first=[str(date(2026,1,1)+timedelta(days=changes[0][0])),peak]
    assert row["expected"]==row["main-fixed"]==row["2388-fixed"]==expected
    assert row["main"]==row["2388"]==first
    corrected+=first!=expected
assert not remaining and (len(rows),flagged,corrected)==(1100,936,284)
print("1,100 outcomes checked. All 936 flags and peak magnitudes retained. 284 dates corrected.")
