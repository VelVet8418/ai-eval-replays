"""Replay the two reviewed ChartVerifier.judge definitions on synthetic inputs."""

import argparse
import ast
import hashlib
import json
import logging
from decimal import Decimal, DecimalException
from pathlib import Path
from typing import Any, Optional, cast

import sympy

HASHES = {
    "base": "b4ab22ed7a197460a27e72bbf875503f8c1957c6e70decf9bb8e7ed52deabf2b",
    "pr": "aecadd0dfe60cc99816cc3616e875986e5b3f00807f20b48d08722326c21f325",
}


class Probe:
    min_reward = 0.0
    sympy_tolerance = 0.025
    enable_llm_judge_fallback = True

    def _llm_judge_fallback(self, *args):
        return "fallback"


def reviewed(path, revision):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != HASHES[revision]:
        raise ValueError(f"Unexpected source for {revision}")
    cls, = [n for n in ast.parse(data).body
            if isinstance(n, ast.ClassDef) and n.name == "ChartVerifier"]
    method, = [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "judge"]
    scope = dict(Any=Any, Optional=Optional, cast=cast, Decimal=Decimal,
                 DecimalException=DecimalException, _logger=logging.getLogger("probe"))
    exec(compile(ast.Module([method], []), revision, "exec"), scope)
    return scope["judge"]


def cases():
    yield from [
        ("exact", "10", "10", None),
        ("decimal", "10.0", "10", None),
        ("tolerance", "98", "100", None),
        ("outside", "97", "100", None),
        ("year", "2023", "2024", "Year?"),
        ("no_year_question", "2023", "2024", None),
        ("grouped", "1_000", "1000", None),
        ("expression", "2+8", "10", None),
        ("label", "group_10", "10", None),
        ("nonfinite", "NaN", "10", None),
    ]
    # Three distinct malformed positions for each magnitude on each input side.
    for number in range(10, 100):
        x = str(number)
        for name, variant in (("leading", "_" + x), ("trailing", x + "_"),
                              ("doubled", x[0] + "__" + x[1])):
            yield name + "_prediction", variant, x, None
            yield name + "_reference", x, variant, None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("base", type=Path)
    parser.add_argument("pr", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if sympy.__version__ != "1.13.1":
        raise RuntimeError("Use sympy==1.13.1 for the recorded baseline")
    results = {}
    for revision in HASHES:
        judge = reviewed(getattr(args, revision), revision)
        counts = {}
        probe = Probe()
        for group, prediction, reference, question in cases():
            result = judge(probe, prediction, reference, question)
            bucket = counts.setdefault(group, {})
            key = str(result)
            bucket[key] = bucket.get(key, 0) + 1
        results[revision] = counts
    if args.check:
        if json.loads(Path(__file__).with_name("result.json").read_text()) != results:
            raise SystemExit("Replay differs from result.json")
        print("Both revisions matched result.json")
    else:
        print(json.dumps(results, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
