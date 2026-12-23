"""Check recorded counts by arithmetic, without executing scorer or generator."""
import csv
import itertools
import json
from pathlib import Path
import sys


def read(folder, name):
    with (folder / name).open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def verify(folder):
    rows = read(folder, "grid.csv")
    summary = json.loads((folder / "summary.json").read_bytes())
    labels = ("format", "digits", "sign", "reference")
    keys = set(itertools.product(("tail_number", "boxed"), ("plain", "padded"),
                                 ("plus", "unsigned", "ascii", "unicode"), ("neighbor", "magnitude")))
    assert len(rows) == len(keys)
    sums = {}
    for row in rows:
        source, style, sign, ref = key = tuple(row[k] for k in labels)
        keys.remove(key)
        n = 1000 if style == "plain" else 100
        # Each digit stratum has exactly one zero. Only nonnegative values
        # match the magnitude, and no rendered answer matches the neighbor.
        positives = 0 if ref == "neighbor" else (n if sign in {"unsigned", "plus"} else 1)
        negatives = n - positives
        unicode_minus = sign == "unicode"
        fp = n - 1 if unicode_minus and source == "tail_number" and ref == "magnitude" else 0
        fn = int(unicode_minus and source == "boxed" and ref == "magnitude")
        changed_text = (n if source == "boxed" else n - 1) if unicode_minus else 0
        expected = dict(pairs=n, base_tp=positives-fn, base_tn=negatives-fp, base_fp=fp, base_fn=fn,
                        new_tp=positives, new_tn=negatives, new_fp=0, new_fn=0, fixed=fp+fn,
                        regressed=0, unchanged=n-fp-fn, prediction_only=changed_text-fp-fn)
        assert set(row) == set(labels) | set(expected)
        for k, v in expected.items():
            assert int(row[k]) == v, (key, k)
            sums[k] = sums.get(k, 0) + v
    assert not keys
    assert sums == {k: v for k, v in summary.items() if k != "rows_sha256"}
    probes = read(folder, "boundaries.csv")
    rated = [r for r in probes if r["oracle"] == "reject"]
    assert len(probes) == 18 and len(rated) == 8 and sum(r["oracle"] == "unrated" for r in probes) == 10
    expected = set(itertools.product(("Answer: ", "<think>7</think>"), ("-42", "−42"), (397, 398)))
    for row in rated:
        text = row["body"]
        spaces = int(row["trailing_spaces"])
        expected.remove((text[:-3], text[-3:], spaces))
        assert row["gold"] == "42"
        cropped = text.startswith("Answer: ") and spaces == 398
        for variant, lost in [("base", cropped or "−" in text), ("new", cropped)]:
            assert row[variant + "_path"] == "tail_number"
            assert row[variant + "_pred"] == ("42" if lost else "-42")
            assert int(row[variant + "_accept"]) == int(lost)
    assert not expected
    print("Verified 32 strata, totals and 8 signed tail probes. 10 observations left unrated.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    verify(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent)
