"""Independent standard-library verifier for the CPU state traces."""
import hashlib
import itertools
import json
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
VARIANTS = ["base", "head", "control", "promoted"]
CAST_03 = {"bfloat16":0.30078125, "float16":0.300048828125, "float32":0.30000001192092896, "float64":0.3}
TOLS = ["0.1", "0.5", "0.9", "0.999", "0.9999", "0.99999999", "1.0"]
STREAMS = [(1,0), (1,1), (1,-1), (-1,-1), (-1,-0.5), (-1,-3), (3,0.3), (1,0.5)]


def check(path):
    data = json.loads(path.read_bytes())
    rows = data["rows"]
    assert data["env"]["backend"] == "cpu" and data["env"]["x64"] is True
    cases = set(itertools.product(CAST_03, TOLS, ("direct","jit"), STREAMS))
    assert len(rows) == len(cases) == 448
    for row in rows:
        m = tuple(row["metrics"])
        dt, tol = row["dtype"], row["rtol"]
        cases.remove((dt,tol,row["mode"],m))
        a,b = m
        observed = CAST_03[dt] if b == 0.3 else float(b)
        assert observed == row["actual_second"]
        ratio = Fraction.from_float(float(tol))
        improvement = (a - Fraction.from_float(observed)) > abs(a)*ratio
        assert row["expected"] == ([observed,1.,1.] if improvement else [a,.5,.5])
        for method in VARIANTS:
            best, scale, update = row[method]
            assert scale in (1.,.5,.25) and scale == update
            assert best in (a,observed,"inf")
    assert not cases
    def count(group):
        return dict(n=len(group),**{name:sum(r[name] == r["expected"] for r in group) for name in VARIANTS})
    assert data["summary"]["all"] == count(rows)
    for tol in TOLS:
        assert data["summary"]["by_tol"][tol] == count([r for r in rows if r["rtol"] == tol])
    for stream in STREAMS:
        assert data["summary"]["by_stream"][str(stream)] == count([r for r in rows if tuple(r["metrics"]) == stream])
    print(path.name, count(rows))
    print("Base correct to head incorrect:", sum(r["base"]==r["expected"]!=r["head"] for r in rows))
    print("Base incorrect to head correct:", sum(r["base"]!=r["expected"]==r["head"] for r in rows))
    return rows


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    win = HERE/"windows.json"
    assert hashlib.sha256(win.read_bytes()).hexdigest() == "bfd63a2cefa403c2a767b2e58be56c9d0e2cb590f45604a3418208b6f4708347"
    saved = check(win)
    local = HERE/"results.json"
    if local.exists():
        replay = check(local)
        different = sum(a!=b for a,b in zip(saved,replay,strict=True))
        if different:
            raise SystemExit(f"{different} local rows differ from the saved run. Inspect both results.")
        print("Local CPU replay matches all 448 saved records.")
    else:
        print("Saved run only. Execute run.py for a live comparison.")
