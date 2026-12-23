"""Offline acceptance tests for the placement explorer's single-layout checker."""

import csv
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "layouts.py"
TRIANGLE = '{"v":3,"k":2,"groups":[[0,1],[0,2],[1,2]]}'


class LayoutCLI(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.cwd = Path(directory.name)
        self.path = self.cwd / "layout export 盘.json"

    def invoke(self, code, *args):
        proc = subprocess.run(
            [sys.executable, "-I", "-B", "-S", "-X", "utf8", str(SCRIPT), *args],
            cwd=self.cwd, capture_output=True, encoding="utf-8", timeout=30,
        )
        self.assertEqual(proc.returncode, code, (args, proc.stdout, proc.stderr))
        if code:
            self.assertNotIn('"layouts": 374', proc.stdout)
            self.assertNotIn("Traceback", proc.stderr)
        else:
            return json.loads(proc.stdout)

    def test_archive_default(self):
        self.assertEqual(self.invoke(0), {
            "layouts": 374, "group_slots": 14637, "disk_degrees": 8168,
            "peer_pairs": 95490, "open_without_layout": 19,
        })

    def test_export_from_another_directory(self):
        self.path.write_text(TRIANGLE + "\n", encoding="utf-8")
        output = self.invoke(0, "--layout", self.path.name)
        expected = dict(scope="single", v=3, k=2, b=3, r=2, L=0, U=1, pairs=3)
        self.assertEqual({key: output[key] for key in expected}, expected)

    def test_utf8_bom(self):
        self.path.write_text(TRIANGLE, encoding="utf-8-sig")
        self.assertEqual(self.invoke(0, "--layout", str(self.path))["scope"], "single")

    def test_usage_errors(self):
        self.path.write_text(TRIANGLE.replace("[0,1]", "[0,0]"), encoding="utf-8")
        for args in [
            (self.path.name,), ("--lay", self.path.name), ("--unknown",), ("--layout",),
            ("--layout", self.path.name, "--layout", "another.json"),
        ]:
            with self.subTest(args=args):
                self.invoke(2, *args)

    def test_missing_file(self):
        self.invoke(1, "--layout", self.path.name)

    def test_invalid_exports(self):
        cases = {
            "malformed": "{",
            "multiple objects": TRIANGLE + "\n" + TRIANGLE,
            "duplicate key": TRIANGLE.replace('"v":3', '"v":7,"v":3'),
            "extra field": TRIANGLE.replace('{"v"', '{"r":2,"v"'),
            "missing field": TRIANGLE.replace('"groups":', '"other":'),
            "boolean disk": TRIANGLE.replace("[0,1]", "[0,true]"),
            "boolean width": TRIANGLE.replace('"k":2', '"k":true'),
            "float count": TRIANGLE.replace('"v":3', '"v":3.0'),
            "outside grid": TRIANGLE.replace('"v":3', '"v":33'),
            "one-based": '{"v":3,"k":2,"groups":[[1,2],[1,3],[2,3]]}',
            "duplicate disk": TRIANGLE.replace("[0,1]", "[0,0]"),
            "degree": TRIANGLE.replace("[0,1]", "[0,2]"),
            # Six groups, three slots per disk, but two pairs meet twice.
            "pair bound": '{"v":4,"k":2,"groups":[[0,1],[0,1],[0,2],[1,3],[2,3],[2,3]]}',
        }
        for name, raw in cases.items():
            with self.subTest(case=name):
                self.path.write_text(raw, encoding="utf-8")
                self.invoke(1, "--layout", self.path.name)

    def test_all_published_layouts(self):
        validate = runpy.run_path(str(SCRIPT))["validate_layout"]
        with (HERE / "initial.csv").open(encoding="utf-8-sig", newline="") as stream:
            windows = {(int(row["v"]), int(row["k"])): row for row in csv.DictReader(stream)}
        seen = set()
        for line in (HERE / "layouts.jsonl").read_bytes().splitlines():
            obj = json.loads(line)
            key = v, k = obj["v"], obj["k"]
            self.assertNotIn(key, seen)
            seen.add(key)
            with self.subTest(v=v, k=k):
                output = validate(obj)
                expected = {field: int(windows[key][field]) for field in ("b", "r", "L", "U")}
                expected.update(scope="single", v=v, k=k, pairs=v*(v-1)//2)
                self.assertEqual({field: output[field] for field in expected}, expected)
        self.assertEqual(len(seen), 374)


if __name__ == "__main__":
    unittest.main(verbosity=2)
