"""Offline reference checks. No Qlib code, patch text or recorded tests are executed."""
import csv
import hashlib
import io
import itertools
import json
import math
import re
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIELDS = ("open", "high", "low", "close", "volume")
SOURCES = {
    "main": "4a8fa2b012f2b80ba47b766a9013bbdf82db37176dc837233d093dd734fed681",
    "candidate": "385c163fd2202b63c8f00a431d245bcc4b1f9109e346d41770c230b68e36429a",
    "pr2388": "a7d69f777995121fba98ad28fa20bd0ddb8c7762e634d70ddce26797366f7a84",
    "combined": "a319113ee1e48c762c5fc50ae96af7c0f51f339febe70e8922cadd2ddee3a342",
}
PINS = {
    "fix.patch": "86d6201f99fc9ac6330ab014801fe0bd87baef0c15b07116c6cd19eee74a38a4",
    "tests.patch": "902f97e7f7668c36253565e69e6a2366ae800ea03c0d8863a732cd22488ac10a",
    "merges.json": "5ee79ad398e5f0a9525394f171f29c12f9f86776dd03e0337eacb0edf531f477",
    "replay.py": "32e3746ade35ec6b9a09e550d67da21dcdce1ba89f292bca5edfc253dda6d06c",
    "requirements.txt": "1e34f0f26b555507b14421a3d4caf74c11c62deee95b371e0586c22b1cd7441c",
    "QLIB-LICENSE": "c2cfccb812fe482101a8f04597dfc5a9991a6b2748266c47ac91b6a5aae15383",
    "results.json": "406d742ebd7257073a5110e1f9d61cc55f6240424a8e467a2cba2317b61a957d",
}


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def apply_one(source, name):
    """Apply one pinned unified hunk in memory, checking all context bytes."""
    lines = (HERE / name).read_bytes().splitlines(keepends=True)
    header = next(i for i, line in enumerate(lines) if line.startswith(b"@@ "))
    match = re.fullmatch(rb"@@ -(\d+),(\d+) \+(\d+),(\d+) @@\n", lines[header])
    require(match, name + " header")
    start, count, target, size = map(int, match.groups())
    hunk = lines[header + 1:]
    require(all(line[:1] in (b" ", b"+", b"-") for line in hunk), name + " hunk")
    before = [line[1:] for line in hunk if line[:1] != b"+"]
    after = [line[1:] for line in hunk if line[:1] != b"-"]
    require((len(before), len(after)) == (count, size), name + " line counts")
    rows = source.splitlines(keepends=True)
    # The same block can occur at different line numbers on different branches.
    offsets = [i for i in range(len(rows) + 1) if rows[i:i + count] == before]
    require(len(offsets) == 1, name + " missing or ambiguous context")
    if not source or digest(source) == SOURCES["main"]:
        require(offsets[0] == max(0, start - 1) == target - 1, name + " offset")
    i = offsets[0]
    return b"".join(rows[:i] + after + rows[i + count:])


def verify_bytes():
    for base, patched in (("main", "candidate"), ("pr2388", "combined")):
        data = (HERE / (base + ".base")).read_bytes()
        require(digest(data) == SOURCES[base], base + " bytes")
        result = apply_one(data, "fix.patch")
        require(digest(result) == SOURCES[patched], patched + " bytes")
    test = apply_one(b"", "tests.patch")
    require(digest(test) == "c21bd53af451cdc1550e7416795fb87bdab8ee35938f2886590a8f1ee8aab3cc", "test bytes")


def evaluate(values, field):
    """Compare exact fractional changes to a separate binary64 positional model."""
    limit = 3 if field == "volume" else Fraction(1, 2)
    exact, native = {}, {}
    for i in range(1, len(values)):
        a, b = values[i - 1:i + 1]
        if a is None or b is None or a == b == 0:
            continue
        exact[i] = abs(Fraction(b - a, a)) if a else math.inf
        native[i] = abs(b / a - 1) if a else math.inf
    crossings = [i for i, x in native.items() if x > limit]
    peak = max(exact.values(), default=0)
    require(bool(crossings) == (peak > limit), "threshold decision")
    if not crossings:
        return None
    tied = [i for i in exact if exact[i] == peak]
    pos = max(native, key=native.get)
    require(pos == min(tied), "first exact peak")
    require(math.isclose(native[pos], float(peak)), "peak magnitude")
    return crossings[0], pos, peak, len(tied)


def grid():
    require(evaluate((10, 16, 2), "close") == (1, 2, Fraction(7, 8), 1), "decline")
    require(evaluate((1, 2, 4), "close") == (1, 1, 1, 2), "first tied price")
    require(evaluate((1, 5, 25), "volume") == (1, 1, 4, 2), "first tied volume")
    domain = (None, -2, 0, 1, 2, 3, 4, 10)
    extra = [(), (1,), (1, 5, 50), (1, 5, 25), (1, 3, None, 1, 10), (1, 5, None, 1, 10, 100)]
    rows = itertools.chain(extra, *(itertools.product(domain, repeat=n) for n in range(2, 5)))
    errors = dict.fromkeys(FIELDS, 0)
    sequences = checks = flags = ties = 0
    for values in rows:
        sequences += 1
        for field in FIELDS:
            checks += 1
            outcome = evaluate(values, field)
            if outcome:
                first, best, _, count = outcome
                flags += 1
                errors[field] += first != best
                ties += count > 1
    require((sequences, checks, flags, ties, sum(errors.values())) == (4678, 23390, 17737, 661, 5647), "grid")
    return dict(sequences=sequences, checks=checks, flags=flags), errors


def csv_counts():
    samples = [
        ("close", [1, 2, 8]), ("volume", [1, 5, 50]), ("close", [10, 16, 2]),
        ("close", [1, 2, 4]), ("volume", [1, 5, 25]), ("volume", [1, 4]),
        ("close", [2, 3]), ("close", [1, 3, None, 1, 10]), ("close", [1, 0, 2]),
    ]
    groups = {}
    for mode in ("date_column", "row_index"):
        dated = mode == "date_column"
        flags = errors = 0
        for field, values in samples:
            stream = io.StringIO()
            writer = csv.writer(stream)
            writer.writerow([field, "date"] if dated else [field])
            for day, val in enumerate(values, 1):
                writer.writerow([val, f"2024-01-{day:02d}"] if dated else [val])
            stream.seek(0)
            rows = list(csv.DictReader(stream))
            labels = [row.get("date", str(i)) for i, row in enumerate(rows)]
            outcome = evaluate([int(r[field]) if r[field] else None for r in rows], field)
            if outcome:
                flags += 1
                errors += labels[outcome[0]] != labels[outcome[1]]
        require((len(samples), flags, errors) == (9, 7, 5), mode)
        groups[mode] = dict(files=len(samples), flags=flags, wrong_labels=errors,
                            mismatched_flags=0, mismatched_magnitudes=0)
    return groups


def main():
    verify_bytes()
    counts, errors = grid()
    groups = csv_counts()
    data = json.loads((HERE / "results.json").read_bytes())
    failures = ["tests/test_check_data_health.py::test_large_step_reports_first_peak[" + case + "]"
                for case in ("close-values0-2024-01-03-3.0", "volume-values1-2024-01-03-9.0",
                             "close-values2-2024-01-03-0.875")]
    expected = {}
    for version, sha in SOURCES.items():
        fixed = version in ("candidate", "combined")
        pr = version in ("pr2388", "combined")
        csv_result = {key: dict(row, wrong_labels=0 if fixed else row["wrong_labels"])
                      for key, row in groups.items()} if pr else None
        for system in ("Linux", "Windows"):
            expected[version, system] = dict(
                counts, version=version, sha256=sha, system=system, pandas="2.3.3", python="3.12.4",
                failed=[] if fixed else failures, passed=(10 if pr else 0) + (4 if fixed else 1),
                csv=csv_result, wrong_dates=dict.fromkeys(FIELDS, 0) if fixed else errors,
                mismatched_flags=0, mismatched_magnitudes=0,
            )
    for run in data["runs"]:
        key = run["version"], run["system"]
        require(run == expected.pop(key, None), f"unexpected run {key}")
    require(not expected, f"missing runs {list(expected)}")
    merges = json.loads((HERE / "merges.json").read_bytes())
    changed = {key for key, value in merges.items() if value["changed_script"]}
    require(changed == {"p2024", "p2346", "p2388"}, "changed scripts")
    require(len(merges) == 8 and all(row["new"] == [0, 0] for row in merges.values()), "merge records")
    for name, sha in PINS.items():
        require(digest((HERE / name).read_bytes()) == sha, name + " digest")
    print("OK: 4678 sequences, 23390 checks, 17737 flags, 661 tied peaks, 5647 -> 0 wrong dates")
    print("OK: 18 CSV cases, 10 -> 0 wrong labels, 8 platform/version records, 3 patch outputs")


if __name__ == "__main__":
    main()
