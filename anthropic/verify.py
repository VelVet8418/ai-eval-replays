"""Independent arithmetic check of the published tables. Python standard library only."""
from collections import Counter
from csv import DictReader
from itertools import product
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def rows(name):
    with (ROOT / name).open(encoding="utf8", newline="") as stream:
        return list(DictReader(stream))


def metrics(row):
    n = int(row["attempts_each"])
    vec = tuple(int(row[k]) for k in ("positive_1","positive_2","negative_1","negative_2"))
    pos = sum(c >= (n+1)//2 for c in vec[:2])
    neg = sum(c >= n//2+1 for c in vec[2:])
    hits, trials = pos + neg, sum(vec)
    assert int(row["passed"]) == hits and int(row["correct"]) == trials
    assert row["original_test"] == row["candidate_attempts"] == f"{trials}/{4*n}"
    assert row["candidate_queries"] == f"{hits}/4"
    return vec, (hits, trials)


def main():
    grid = rows("grid.csv")
    summary = rows("summary.csv")
    assert [int(r["attempts_each"]) for r in summary] == [1,2,3,5]
    assert len(grid) == 1649
    for report in summary:
        n = int(report["attempts_each"])
        subset = [metrics(r) for r in grid if int(r["attempts_each"]) == n]
        assert sorted(v for v, _ in subset) == list(product(range(n+1), repeat=4))
        assert len(subset) == int(report["vectors"])
        weights = Counter(score for _,score in subset)
        # Each ordered comparison below fixes the smaller of the two query counts.
        opposite = sum(x*y for (a,b),x in weights.items() for (c,d),y in weights.items() if a<c and b>d)
        both = sum(comb(w,2) for w in weights.values())
        ties = [sum(comb(w,2) for w in Counter(s[i] for _,s in subset).values())-both for i in (0,1)]
        pairs = comb(len(subset),2)
        same = pairs-opposite-both-sum(ties)
        assert [pairs,same,opposite,*ties,both] == [
            int(report[k]) for k in ("pairs","same","opposite","queries_tie","attempts_tie","both_tie")]
    demos = rows("examples.csv")
    assert len(demos) == 8
    for i, (a,b) in enumerate(zip(demos[::2],demos[1::2]),1):
        assert int(a["pair"]) == int(b["pair"]) == i
        assert a["iteration"] == "A" and b["iteration"] == "B"
        assert a["best"] == b["best"] == ("A" if metrics(a)[1][0] >= metrics(b)[1][0] else "B")
    print("Verified 1,649 count vectors, four comparison tables and four two-round examples.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions must be enabled")
    main()
