"""Small offline seed-placement regression cases for a supplied MLE-Bench script."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest


def row(name, medal):
    return {"competition_id": name, "submission_exists": True, "valid_submission": True,
            "gold_medal": bool(medal), "silver_medal": False, "bronze_medal": False,
            "above_median": bool(medal)}


def load_script(path):
    spec = importlib.util.spec_from_file_location("aggregate_grading_reports", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


class Placement(unittest.TestCase):
    def assemble(self, files, count=-1, pad=False, backwards=False):
        with TemporaryDirectory() as temp:
            paths = []
            for i, entries in enumerate(files):
                file = Path(temp) / f"{i}.json"
                payload = {"competition_reports": [row(c, y) for c, y in entries]}
                file.write_text(json.dumps(payload), encoding="utf8")
                paths.append(str(file))
            reports = agg.get_competition_reports(paths[::-1] if backwards else paths)
            seeds = agg.build_complete_seeds(reports, ["A", "B"], count, pad_missing=pad)
            return agg.select_seeds(seeds, count)

    def labels(self, seeds):
        for seed in seeds:
            self.assertEqual([x.competition_id for x in seed], ["A", "B"])
        return ["".join(("1" if r.gold_medal else "0") if r.submission_exists else "-" for r in seed)
                for seed in seeds]

    def test_two_groups_can_supply_three_complete_positions(self):
        files = [[("A", 0), ("A", 1), ("A", 0)], [("B", 1), ("B", 0), ("B", 0)]]
        self.assertEqual(self.labels(self.assemble(files)), ["01", "10", "00"])

    def test_a_hole_and_an_observed_loss_have_different_effects(self):
        files = [[("A", 1)], [("A", 0), ("B", 1)]]
        self.assertEqual(self.labels(self.assemble(files)), ["11"])
        self.assertEqual(self.labels(self.assemble(files, pad=True)), ["11", "0-"])
        files[0].append(("B", 0))
        self.assertEqual(self.labels(self.assemble(files, pad=True)), ["10", "01"])

    def test_a_path_sort_is_different_from_an_argument_reversal(self):
        files = [[("A", 1), ("B", 0)], [("B", 1), ("A", 0)]]
        self.assertEqual(self.labels(self.assemble(files, count=1, backwards=True)), ["10"])
        self.assertEqual(self.labels(self.assemble(files[::-1], count=1)), ["01"])

    def test_trailing_padding_has_a_limit(self):
        files = [[("A", 1), ("B", 0)], [("B", 1), ("B", 0)]]
        self.assertEqual(self.labels(self.assemble(files, pad=True)), ["10", "-1", "-0"])
        with self.assertRaises(ValueError):
            self.assemble(files, count=2)
        with self.assertRaises(ValueError):
            self.assemble(files, count=4, pad=True)

    def test_absent_competition_is_never_a_complete_position(self):
        files = [[("A", 0), ("A", 1)]]
        with self.assertRaises(ValueError):
            self.assemble(files)
        self.assertEqual(self.labels(self.assemble(files, pad=True)), ["0-", "1-"])

    def test_one_flat_stream_can_describe_different_histories(self):
        # Both pairs of source files emit exactly [A1, A0, B1] after the path sort.
        # Under a separate one-file-per-run contract B was missing in the first run.
        one_per_file = [[("A", 1)], [("A", 0), ("B", 1)]]
        cross_file = [[("A", 1), ("A", 0)], [("B", 1)]]
        a = self.labels(self.assemble(one_per_file, pad=True))
        b = self.labels(self.assemble(cross_file, pad=True))
        self.assertEqual(a, b)
        self.assertEqual(a, ["11", "0-"])
        # Inserting an explicit observed failure changes which position receives B1.
        one_per_file[0].append(("B", 0))
        self.assertEqual(self.labels(self.assemble(one_per_file, pad=True)), ["10", "01"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("script", type=Path, help="path to a trusted experiments/aggregate_grading_reports.py")
    args = cli.parse_args()
    agg = load_script(args.script)
    unittest.main(argv=[sys.argv[0]], verbosity=2)
