"""Replay the same CLI at the edge of a 400-character tail."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from rerun import BENCH, check, materialize, read_inputs, run_cli

SCENARIOS = ("visible", "cut-sign", "cut-digit", "positive", "boxed", "think", "later", "outside")
VERSIONS = ("base", "proposal", "boundary")
PROSE = (
    " I checked the sum again against the next line. The terms cancel in pairs."
    " Direct substitution leads to the same conclusion."
) * 4


def design():
    for key in SCENARIOS:
        for n in range(1, 1000):
            digits = str(n)
            end = 400 - len(digits)
            value = "My final answer is -" + digits
            negative = value + PROSE[:end]
            reply = {
                "visible": value + PROSE[: end - 1],
                "cut-sign": negative,
                "cut-digit": value + PROSE[: end + 1],
                "positive": "My final answer is " + digits + PROSE[:end],
                "boxed": "I chose " + "\\boxed{" + digits + "} over -" + digits + PROSE[:end],
                "think": "<think>scratch</think>" + negative,
                "later": negative + " I correct my answer to " + digits,
                "outside": value + PROSE[:401],
            }[key]
            yield key + "-" + digits, digits, reply


def fingerprint(items):
    return sha256(
        json.dumps(items, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    ).hexdigest()


def reduce_results(rows, grades):
    """Store counts and an ordered digest of every predicted value, source and grade."""
    out = {}
    check(len(rows) == len(grades) == 999 * len(SCENARIOS), "coverage")
    for i, name in enumerate(SCENARIOS):
        section = slice(i * 999, (i + 1) * 999)
        values = grades[section]
        check(all(r[0].startswith(name + "-") for r in rows[section]), "group order")
        out[name] = {
            "correct": sum(v[2] for v in values),
            "sources": dict(Counter(v[1] for v in values)),
            "ordered_grades": fingerprint(values),
            "answer_42": values[41],
        }
    return out


def experiment(tree):
    rows = list(design())
    check(len({s for _, _, s in rows}) == len(rows), "distinct text")
    info = {"inputs": fingerprint(rows), "versions": {}}
    for arm in VERSIONS:
        with TemporaryDirectory(prefix="boundary-") as tmp:
            wd = Path(tmp).resolve()
            materialize(tree, wd, "proposal" if arm == "boundary" else arm)
            if arm == "boundary":
                source = wd / BENCH
                text = source.read_bytes()
                marker = b"    nums = _NUMBER_RE.findall(answer_text, start)"
                check(text.count(marker) == 1, "pinned fallback")
                # A local policy comparison only. Include an adjacent sign in the token.
                extra = b'    if start and answer_text[start - 1] == "-":\n        start -= 1\n'
                source.write_bytes(text.replace(marker, extra + marker))
            observed = run_cli(wd, "integers", rows)
            info["versions"][arm] = reduce_results(rows, observed["grades"])
            print(arm, [info["versions"][arm][k]["correct"] for k in SCENARIOS], flush=True)
    return info


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    how = parser.add_mutually_exclusive_group(required=True)
    how.add_argument("--sources", type=Path)
    how.add_argument("--fetch", action="store_true")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    result = experiment(read_inputs(args.sources))
    if args.out:
        with args.out.open("x", encoding="utf8", newline="\n") as f:
            f.write(json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n")
    else:
        check(result == json.loads((HERE / "window.json").read_bytes()), "window observations")
