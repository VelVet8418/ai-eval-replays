"""Independent arithmetic check of the paired schedule CSV. No upstream imports."""
import csv
from fractions import Fraction
from pathlib import Path
import sys

# initial and current answer codes, cap, limited writes, remaining writes
CONTROLS = {
    "cancel": ("101010", "100101", 2, "23", "45"),
    "same_credit": ("111111", "111111", 1, "2", "345"),
    "new_errors": ("111111", "110FE1", 1, "2", "34"),
    "old_errors": ("11FE11", "110111", 1, "2", "3"),
    "retry": ("111JJ1", "111111", 1, "3", "4"),
    "fresh_judge_error": ("000000", "00J111", 1, "2", "2345"),
    "cold": ("......", "10FE01", 2, "01", "2345"),
    "cached": ("101010", "101010", 1, "", ""),
    "legacy": ("111111", "110000", 1, "", ""),
}


def mean(s):
    return Fraction(s.count("1"), len(s))


def check(r, version, symbols, visible_answers):
    scores = "".join("-" if s in ".-" else str(int(s == "1")) for s in symbols)
    values = scores.replace("-", "")
    expected = dict(scores=scores, n=len(values), mean=f"{float(mean(values)):.4f}",
                    fail=visible_answers.count("F"), empty=visible_answers.count("E"),
                    judge=symbols.count("J"), warning=int("F" in r["current"]))
    for i, group in enumerate(("even", "odd")):
        part = scores[i::2].replace("-", "")
        expected[group] = f"{float(mean(part)):.4f}/{len(part)}" if part else ""
    for key, value in expected.items():
        assert r[version + "_" + key] == str(value), (r["case"], version, key, value)
    return mean(values)


def verify(path):
    with path.open(encoding="utf8", newline="") as f:
        rows = list(csv.DictReader(f))
    controls = dict(CONTROLS)
    grid = {(direction, k, cap) for direction in ("fall", "rise")
            for k in (1, 2, 4, 6) for cap in range(1, k+1)}
    gaps = []
    for r in rows:
        name = r["case"]
        old, new, budget = r["initial"], r["current"], int(r["limit"])
        main = name in ("rise", "fall")
        if main:
            x, y = ("1", "0") if name == "fall" else ("0", "1")
            k = new.count(y)
            grid.remove((name, k, budget))
            assert old == x*6 and new == x*(6-k)+y*k
            pos = 6-k+budget
            writes, later = "012345"[6-k:pos], "012345"[pos:]
        else:
            a, b, c, writes, later = controls.pop(name)
            assert (a,b,c) == (old,new,budget)
        assert r["written"] == (writes or "-") and r["resumed"] == (later or "-")
        assert int(r["calls"]) == sum(new[int(i)] not in "FE" for i in writes)
        assert int(r["checkpoint_rows"]) == 6-old.count(".")+len(writes)+len(later)
        # Only an earlier, still unprocessed score can leak into the base.
        # A current judge failure is a scored zero until the retry pass.
        pending = set(later) - set(writes)
        selected = "".join("-" if str(i) in pending else s for i,s in enumerate(new))
        original = "".join(old[i] if s=="-" else s for i,s in enumerate(selected))
        complete = new.replace("J","1")
        if name == "legacy":
            # Separate negative control. This observed trust policy misses four changes.
            assert mean(complete) == Fraction(1,3) and mean(old) == 1
            original = selected = complete = old
        base = check(r, "base", original, new)
        candidate = check(r, "new", selected, selected)
        check(r, "final", complete, complete)
        if main:
            expected = Fraction((k-budget)*budget, 6*(6-k+budget))
            gap = base - candidate
            assert gap == (expected if name=="fall" else -expected)
            gaps.append(gap)
    assert not controls and not grid and len(rows)==35
    assert sum(g>0 for g in gaps)==sum(g<0 for g in gaps)==9
    assert max(gaps)==-min(gaps)==Fraction(5,6)
    print("26 paired replacement schedules, 9 diagnostics. Base minus current-only mean:")
    print("9 positive, 9 negative, 8 zero. Extremes -5/6 and +5/6.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    verify(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).with_name("runs.csv"))
