"""Exercise record validation without a native model or a network."""
import copy
import json
from pathlib import Path
import runpy
import unittest

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
TOOL = runpy.run_path(str(HERE / "verify.py"))


class Records(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.saved = json.loads((HERE / "results.json").read_bytes())

    def setUp(self):
        self.data = copy.deepcopy(self.saved)

    def test_count(self):
        summary = TOOL["audit"](LAB, self.data)
        self.assertEqual((summary["distinct"], summary["layouts"]), (1800, 1860))
        self.assertEqual(summary["changed"], [0, 9685, 9847, 6323])
        self.assertEqual(summary["affected"], [0, 465, 465, 435])

    def test_missing_or_reordered(self):
        rows = self.data["runs"]
        for bad in (rows[:-1], [rows[1], rows[0], *rows[2:]], rows + rows[-1:]):
            with self.assertRaises(ValueError):
                TOOL["ratios"](bad)

    def test_bad_time(self):
        for v in (0, -1, False, 0.5):
            self.data["runs"][1]["elapsed_ns"] = v
            with self.assertRaises(ValueError):
                TOOL["ratios"](self.data["runs"])

    def test_wrong_pin(self):
        self.data["outcomes"]["3"][0][-1] += 1
        with self.assertRaises(ValueError):
            TOOL["audit"](LAB, self.data)

    def test_projection(self):
        raw = copy.deepcopy(self.saved)
        raw.update(pilot=False, cpus=64)
        raw["runs"][0]["start"] = "ignored"
        self.assertEqual(TOOL["redact"](raw), self.saved)
        raw["pilot"] = True
        with self.assertRaises(ValueError):
            TOOL["redact"](raw)

    def test_median_of_ratios(self):
        times = {(0, 1): 2, (1, 1): 40, (2, 1): 90, (3, 1): 500,
                 (0, 2): 1, (1, 2): 20, (2, 2): 10, (3, 2): 50}
        for r in self.data["runs"]:
            r["elapsed_ns"] = times.get((r["variant"], r["workers"]), 80)
        two = TOOL["ratios"](self.data["runs"])[1]
        self.assertEqual(two["paired"], 5.5)


if __name__ == "__main__":
    unittest.main()
