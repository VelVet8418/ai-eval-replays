"""Run in a disposable checkout after applying the tests patch."""
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import platform
import sys
import tempfile
from unittest.mock import patch

os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"


def offline(event, args):
    if event in {"socket.connect", "socket.bind", "socket.getaddrinfo"}:
        raise RuntimeError(event)


sys.addaudithook(offline)
import pandas as pd
import pytest
import qlib.data

sys.path.insert(0, str(Path.cwd()))
from scripts import check_data_health as health

digest = hashlib.sha256(Path(health.__file__).read_text(encoding="utf8").encode()).hexdigest()
version = {
    "4a8fa2b012f2b80ba47b766a9013bbdf82db37176dc837233d093dd734fed681": "main",
    "385c163fd2202b63c8f00a431d245bcc4b1f9109e346d41770c230b68e36429a": "candidate",
    "a7d69f777995121fba98ad28fa20bd0ddb8c7762e634d70ddce26797366f7a84": "pr2388",
    "a319113ee1e48c762c5fc50ae96af7c0f51f339febe70e8922cadd2ddee3a342": "combined",
}[digest]
baseline = version in {"main", "pr2388"}
with_csv = version in {"pr2388", "combined"}
paths = ["tests/test_check_data_health.py"]
if with_csv:
    paths.append("tests/test_data_health_checker.py")


class Cases:
    def __init__(self):
        self.failed = []
        self.passed = 0

    def pytest_runtest_logreport(self, report):
        if report.when == "call":
            if report.failed:
                self.failed.append(report.nodeid)
            elif report.passed:
                self.passed += 1


cases_run = Cases()
status = pytest.main(["-q", "-p", "no:cacheprovider", *paths], plugins=[cases_run])
assert status == (1 if baseline else 0)
assert len(cases_run.failed) == (3 if baseline else 0)
assert all(case.startswith(paths[0] + "::") for case in cases_run.failed)
assert cases_run.passed + len(cases_run.failed) == (14 if with_csv else 4)
fields = ("open", "high", "low", "close", "volume")
dates = pd.date_range("2024-01-01", periods=6)
with patch.object(health.qlib, "init"), patch.object(health.DataHealthChecker, "load_qlib_data"):
    checker = health.DataHealthChecker(qlib_dir=".")


def peak(values):
    best = (-1, None)
    for i, (a, b) in enumerate(itertools.pairwise(values), start=1):
        if a is None or b is None or a == b == 0:
            continue
        change = abs(b / a - 1) if a else math.inf
        if change > best[0]:
            best = change, str(dates[i].date())
    return best


domain = (None, -2, 0, 1, 2, 3, 4, 10)
cases = itertools.chain(
    [(), (1,), (1, 5, 50), (1, 5, 25), (1, 3, None, 1, 10), (1, 5, None, 1, 10, 100)],
    *(itertools.product(domain, repeat=n) for n in (2, 3, 4)),
)
expected = {}
for i, values in enumerate(cases):
    key = str(i)
    index = pd.MultiIndex.from_product([[key], dates[:len(values)]])
    checker.data[key] = pd.DataFrame({f: values for f in fields}, index=index, dtype=float)
    magnitude, date = peak(values)
    for field in fields:
        if magnitude > (3 if field == "volume" else 0.5):
            expected[key, field] = date, magnitude

result = checker.check_large_step_changes()
actual = {(k, f): (d, m) for k, f, d, m in result.itertuples(name=None)}
assert len(actual) == len(result) and actual.keys() == expected.keys()
assert all(actual[k][1] == v[1] for k, v in expected.items())
wrong = {f: sum(k[1] == f and actual[k][0] != v[0] for k, v in expected.items()) for f in fields}
assert sum(wrong.values()) == (5647 if baseline else 0)


def check_csv():
    samples = (
        ("close", [1, 2, 8]), ("volume", [1, 5, 50]), ("close", [10, 16, 2]),
        ("close", [1, 2, 4]), ("volume", [1, 5, 25]), ("volume", [1, 4]),
        ("close", [2, 3]), ("close", [1, 3, None, 1, 10]), ("close", [1, 0, 2]),
    )
    outcomes = {}
    for dated in (True, False):
        wanted = {}
        with tempfile.TemporaryDirectory() as directory:
            for i, (field, values) in enumerate(samples):
                name = f"sample{i}.csv"
                frame = pd.DataFrame({field: values})
                if dated:
                    frame["date"] = dates[:len(values)].strftime("%Y-%m-%d")
                frame.to_csv(Path(directory, name), index=False)
                change, day = peak(values)
                if change > (3 if field == "volume" else 0.5):
                    stamp = day if dated else str(dates.get_loc(day))
                    wanted[name, field] = stamp, change
            loaded = health.DataHealthChecker(csv_path=directory)
            assert len(loaded.data) == len(samples)
            reports = loaded.check_large_step_changes()
            observed = {(k, f): (d, m) for k, f, d, m in reports.itertuples(name=None)}
            assert len(reports) == len(observed) and observed.keys() == wanted.keys()
            assert all(observed[k][1] == v[1] for k, v in wanted.items())
            errors = sum(observed[k][0] != v[0] for k, v in wanted.items())
            assert errors == (5 if baseline else 0)
            outcomes["date_column" if dated else "row_index"] = dict(
                files=len(samples), flags=len(reports), wrong_labels=errors,
                mismatched_flags=0, mismatched_magnitudes=0,
            )
    return outcomes


print(json.dumps(dict(
    system=platform.system(), python=platform.python_version(), pandas=pd.__version__, version=version,
    sequences=len(checker.data), checks=len(checker.data) * len(fields), flags=len(result),
    wrong_dates=wrong, mismatched_flags=0, mismatched_magnitudes=0, sha256=digest,
    csv=check_csv() if with_csv else None, passed=cases_run.passed, failed=cases_run.failed,
), sort_keys=True))
