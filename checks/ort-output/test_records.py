"""Verify that altered observations, counts, references and graph digests are rejected."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify import check_all, keys, validate


def main():
    fixture, win, linux = check_all()
    count = 0
    for key, model, a, b in zip(
        keys(), fixture["rows"], win["rows"], linux["rows"], strict=True
    ):
        for bad, run in [
            ({**model, "expect": [*model["expect"], 0]}, a),
            ({**model, "sha256": "0" * 64}, a),
            (model, {**a, "key": [3, 4, 2, "unlisted", 0]}),
            (model, {**b, "observed": None if b["observed"] else model["expect"]}),
            (model, {**b, "verdict": "unclassified"}),
        ]:
            try:
                validate(key, bad, run)
            except ValueError:
                count += 1
            else:
                raise RuntimeError(key)
    if count != 1020:
        raise RuntimeError(count)
    print(count, "altered convolution records rejected.")


if __name__ == "__main__":
    main()
