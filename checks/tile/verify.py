"""Check saved outcomes on a clean machine without pytest or the upstream sources."""
from hashlib import sha256
import itertools
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def checked(path, digest):
    data = json.loads((ROOT / path).read_bytes())
    require(sha256(json.dumps(data, sort_keys=True).encode()).hexdigest() == digest, path)
    return data


def main():
    data = checked("windows.json", "1873968dfd123174cda8abe067a444bc99033be05616e09e9a43a32d1f378904")
    results = checked("sessions.json", "9f92b3d9b3416520645b4e67913e4dd37e116c12a9bf28002996ad5585a43e4e")
    total = mismatches = 0
    for group, rate, delta in (("default", 5, 800), ("custom", 10, 500)):
        a = b = n = 0
        for base, shift in itertools.product(range(1, 65), range(-10, 11)):
            raw = (1000 * base + max(base * 10 * rate, delta) + shift) / 1000
            def flagged(t):
                return t / base > 1 + rate / 100 and t - base >= delta / 1000
            a += int(flagged(raw) and not flagged(round(raw, 2)))
            b += int(not flagged(raw) and flagged(round(raw, 2)))
            n += 1
        require(data[group] == dict(n=n, unchanged_exit_codes=n, warning_without_failure=a,
                                    failure_without_warning=b, mismatches_after=0), group)
        total += n
        mismatches += a + b
    require(len(results) == 66 and results[-2:] == [
        dict(fixed=False, failed=2, passed=2), dict(fixed=True, failed=0, passed=4)], "pytest cases")
    cases = [(20, 21.004), (15, 15.799), (20, 21.), (20, 21.01),
             (20, 15.), (None, 21.), (15, 15.8), (20, 20.99)]
    modes = ("regression", "none", "missing", "missing-regression")
    before = after = 0
    for i, (case, mode, fixed) in enumerate(itertools.product(range(8), modes, (False, True))):
        row = results[i]
        require((row["case"], row["mode"], row["fixed"]) == (case, mode, fixed), "case order")
        base, raw = cases[case]
        saved = round(raw, 2)
        def regression(v):
            return base is not None and v / base > 1.05 and v - base >= 0.8
        summary = regression(saved)
        require(row["record"] == dict(time_us=saved, kernel="demo", operation="step", params={},
                                      source_file="test_case.py", param_id=None), "JSONL")
        require(row["classified"] == summary and row["warned"] == regression(saved if fixed else raw),
                "flags")
        require(row["exit"] == int(("missing" in mode and base is None) or
                                    ("regression" in mode and summary)), "mode")
        if fixed:
            after += int(row["warned"] != summary)
        else:
            before += int(row["warned"] != summary)
    require((total, mismatches, before, after) == (2688, 582, 8, 0), "summary")
    print(json.dumps(dict(grid=total, disagreements=mismatches, sessions=66,
                          warning_vs_summary=[before, after])))


if __name__ == "__main__":
    main()
