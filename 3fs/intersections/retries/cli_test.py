"""Fast offline tests of verify.py --layout. Run with Python 3.10+."""
from collections import Counter
import csv
from itertools import combinations
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "verify.py"
validate = runpy.run_path(str(SCRIPT))["validate"]
TRIANGLE = dict(v=3, k=2, attempt=0, groups=[[0, 1], [0, 2], [1, 2]])


def layouts():
    for source in (HERE.parent / "layouts.jsonl", HERE / "later.jsonl"):
        for line in source.read_bytes().splitlines():
            row = json.loads(line)
            if source.name == "layouts.jsonl":
                row["attempt"] = 0
            yield row


class SingleLayout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.folder = Path(directory.name)
        cls.path = cls.folder / "布局 1.json"
        shutil.copyfile(SCRIPT, cls.folder / SCRIPT.name)

    def invoke(self, status, *args):
        p = subprocess.run([sys.executable, "-I", "-B", "-S", "-X", "utf8",
                            SCRIPT.name, *args], cwd=self.folder, capture_output=True,
                           encoding="utf8", timeout=15)
        self.assertEqual(p.returncode, status, (args, p.stdout, p.stderr))
        if status:
            self.assertEqual(p.stdout, "")
            self.assertNotIn("Traceback", p.stderr)
            self.assertIn("verify.py" if status == 2 else "Layout check failed:", p.stderr)
            return p.stderr
        self.assertEqual(p.stderr, "")
        return json.loads(p.stdout)

    def check(self, record, status=0):
        self.path.write_text(json.dumps(record), encoding="utf-8-sig")
        return self.invoke(status, "--layout", self.path.name)

    def test_arguments(self):
        self.check(TRIANGLE)
        name = self.path.name
        for args in [(name,), ("--layout",), ("--lay", name), ("--unknown",),
                     ("--layout", name, "--layout", name)]:
            with self.subTest(args=args):
                self.invoke(2, *args)
        for bad in ("missing.json", "."):
            self.invoke(1, "--layout", bad)

    def test_json(self):
        valid = json.dumps(TRIANGLE).encode()
        for bad in (b"", b"\xff", valid[:-1], valid + valid, b"[]", b"null"):
            with self.subTest(bad=bad):
                self.path.write_bytes(bad)
                self.invoke(1, "--layout", self.path.name)
        for duplicate in (b'{"v":3,', b'{"attempt":0,'):
            with self.subTest(duplicate=duplicate):
                self.path.write_bytes(duplicate + valid[1:])
                err = self.invoke(1, "--layout", self.path.name)
                self.assertIn("Duplicate JSON field", err)

    def test_schema_and_incidence(self):
        self.check(dict(TRIANGLE, attempt=False), 1)
        self.check(dict(TRIANGLE, attempt=2), 1)
        self.check(dict(TRIANGLE, groups=[[0, 0], [0, 2], [1, 2]]), 1)
        with self.assertRaises(ValueError):
            validate({"groups": []})
        for change in [dict(extra=0), dict(v=True), dict(k=False), dict(attempt=False),
                       dict(v=3.0), dict(k=2.0), dict(attempt=0.0), dict(v=2), dict(v=33),
                       dict(k=1), dict(k=3), dict(attempt=-1), dict(attempt=2),
                       dict(attempt=3), dict(groups=None), dict(groups=[[0, 1]])]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate(dict(TRIANGLE, **change))
        for first in (None, "01", [1], [0, 1, 2], [0, 0], [False, 1], [0, True],
                      [0.0, 1], ["0", 1], [-1, 1], [3, 1], [0, 2]):
            with self.subTest(first=first), self.assertRaises(ValueError):
                validate(dict(TRIANGLE, groups=[first, [0, 2], [1, 2]]))

    def test_earlier_is_assignment_specific(self):
        self.assertEqual(self.check(dict(TRIANGLE, attempt=1))["also_fits"], [0])
        repeated = dict(v=4, k=2, attempt=1,
                        groups=[[0, 1], [0, 1], [0, 2], [1, 3], [2, 3], [2, 3]])
        result = self.check(repeated)
        self.assertEqual(result["histogram"], {"0": 2, "1": 2, "2": 2})
        self.assertEqual(result["also_fits"], [])
        self.assertIn("Pair count outside", self.check(dict(repeated, attempt=0), 1))
        self.check(dict(repeated, attempt=0, groups=list(combinations(range(4), 2))))

    def test_all_windows_via_cli(self):
        examples = {(3, 2): 0, (8, 4): 1, (15, 5): 2}
        for record in layouts():
            key = record["v"], record["k"]
            if key in examples:
                result = self.check(record)
                self.assertEqual(result["attempt"], examples.pop(key))
                self.assertEqual(result["scope"], "single")
                if key == (15, 5):
                    self.assertEqual(result["histogram"], {"0": 20, "1": 55, "2": 25, "3": 5})
        self.assertFalse(examples)

    def test_same_layout_does_not_prove_earliest(self):
        record = dict(v=4, k=2, attempt=1, groups=[[0, 1], [0, 1], [2, 3], [2, 3], [1, 2], [0, 3]])
        result = self.check(record)
        self.assertEqual(result["histogram"], {"0": 2, "1": 2, "2": 2})
        self.assertEqual(result["also_fits"], [])
        groups = [list(g) for g in combinations(range(4), 2)]
        self.assertEqual(self.check(dict(record, groups=groups, attempt=0))["histogram"], {"1": 6})

    def test_all_layouts_in_process(self):
        with (HERE / "earliest.csv").open(encoding="utf8", newline="") as stream:
            rows = {(int(x["v"]), int(x["k"])): x for x in csv.DictReader(stream)}
        self.assertEqual(set(rows), {(v, k) for v in range(3, 33) for k in range(2, v)})
        attempts = Counter()
        for record in layouts():
            v, k, a = record["v"], record["k"], record["attempt"]
            with self.subTest(v=v, k=k):
                row = rows.pop((v, k))
                expected = {name: int(row[name]) for name in ("v", "k", "attempt", "r", "b", "q", "L", "U")}
                labels = [{i for i, group in enumerate(record["groups"]) if d in group}
                          for d in range(v)]
                hist = Counter(len(x & y) for x, y in combinations(labels, 2))
                self.assertEqual(validate(record), dict(expected, scope="single", pairs=v*(v-1)//2,
                                                        histogram=dict(hist), also_fits=[]))
                for prev in range(a):
                    with self.assertRaisesRegex(ValueError, "Pair count outside"):
                        validate(dict(record, attempt=prev))
                attempts[a] += 1
        self.assertFalse(rows)
        self.assertEqual(attempts, {0: 374, 1: 61, 2: 30})


if __name__ == "__main__":
    unittest.main()
