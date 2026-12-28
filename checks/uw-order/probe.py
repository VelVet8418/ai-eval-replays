"""Score a synthetic four-key submission through MLE-Bench's public Grader."""

from contextlib import redirect_stdout, redirect_stderr
import io
import itertools
import json
import logging
import os
from pathlib import Path
import sys

sys.path[:0] = [str(Path.cwd()), str(Path(sys.argv[2]).resolve())]
os.environ.update(TQDM_DISABLE="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
logging.disable(logging.CRITICAL)


def offline(event, args):
    if event in {"socket.connect", "socket.bind", "socket.getaddrinfo"}:
        raise RuntimeError("Network request in an offline test")


sys.addaudithook(offline)
import numpy
import pandas as pd
import pytest
import scipy
from mlebench.grade_helpers import Grader, InvalidSubmissionError


class Results:
    def __init__(self):
        self.items = {}

    def pytest_runtest_logreport(self, report):
        if report.when == "call" or report.skipped or report.failed:
            self.items[report.nodeid] = report.outcome


def upstream_tests():
    recorder = Results()
    output = io.StringIO()
    with redirect_stdout(output), redirect_stderr(output):
        status = pytest.main(
            [
                "-q",
                "-p",
                "no:cacheprovider",
                "--disable-warnings",
                "--tb=short",
                "tests/unit/test_uw_madison_grading_alignment.py",
            ],
            plugins=[recorder],
        )
    if status not in (0, 1) or len(recorder.items) != 11:
        raise RuntimeError(output.getvalue()[-1250:])
    return {"code": int(status), "outcomes": recorder.items}


def main():
    tests = upstream_tests()
    grader = Grader(
        "dice-hausdorff-combo",
        "mlebench.competitions.uw-madison-gi-tract-image-segmentation.grade:grade",
    )
    orders = list(itertools.permutations(range(4)))
    # One marker per key, one case-day, two slices. Distinct predictions share the same union.
    positions = ["2 1", "4 1", "10 1", "13 1"]
    ids = ["case8_day3_slice_0001"] * 2 + ["case8_day3_slice_0002"] * 2
    answer = pd.DataFrame(
        {
            "id": ids,
            "class": ["large_bowel", "stomach"] * 2,
            "predicted": positions,
            "image_height": [4] * 4,
            "image_width": [4] * 4,
        }
    )
    base = answer[["id", "class", "predicted"]].copy()
    all_scores = {}
    for key, choice in [("exact", [0, 1, 2, 3]), ("one", [1, 0, 2, 3]), ("both", [1, 0, 3, 2])]:
        scores = []
        pred = base.copy()
        pred["predicted"] = [positions[i] for i in choice]
        for a, b in itertools.product(orders, repeat=2):
            labels = answer.iloc[list(a)].reset_index(drop=True)
            reply = pred.iloc[list(b)].reset_index(drop=True)
            score = grader(reply, labels)
            if score is None or not numpy.isfinite(score):
                raise RuntimeError(f"missing score {key}: {a} {b}")
            scores.append(float(score))
        all_scores[key] = scores
        print(key, len(scores), min(scores), max(scores), flush=True)
    malformed = {}
    for change in ("missing-class", "wrong-class", "duplicate-key", "extra-copy"):
        observations = []
        for order in orders:
            for row in range(4):
                labels = answer.iloc[list(order)].reset_index(drop=True)
                reply = base.iloc[list(order)].reset_index(drop=True)
                if change == "extra-copy":
                    reply = pd.concat([reply, reply.iloc[[row]]], ignore_index=True)
                else:
                    value = {
                        "missing-class": None,
                        "wrong-class": "other",
                        "duplicate-key": base.at[order[row] ^ 1, "class"],
                    }[change]
                    reply.at[row, "class"] = value
                result = grader(reply.copy(), labels.copy())
                try:
                    direct = grader.grade_fn(reply, labels)
                except InvalidSubmissionError:
                    if result is not None:
                        raise RuntimeError("Grader returned a score for a rejected submission")
                    observations.append(None)
                else:
                    if result is None or float(result) != round(float(direct), 5):
                        raise RuntimeError("Public grade differs from direct calculation")
                    observations.append(float(result))
        malformed[change] = observations
    versions = dict(
        python=sys.version.split()[0],
        numpy=numpy.__version__,
        scipy=scipy.__version__,
        pandas=pd.__version__,
        pytest=pytest.__version__,
    )
    data = dict(tests=tests, scores=all_scores, invalid=malformed, versions=versions)
    Path(sys.argv[1]).write_text(
        json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf8", newline="\n"
    )
    print(
        "tests",
        list(tests["outcomes"].values()).count("passed"),
        "rejected",
        sum(x.count(None) for x in malformed.values()),
        flush=True,
    )


if __name__ == "__main__":
    main()
