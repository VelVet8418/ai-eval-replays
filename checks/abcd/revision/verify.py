"""Independently check every published aggregate. No parser, model or network required."""
from pathlib import Path
import json


def unique(items):
    out = dict(items)
    if len(out) != len(items):
        raise ValueError("duplicate key")
    return out


def expected_parser(fixed):
    matrix = {}
    for reason in ("wrapped", "parentheses"):
        for order in ("reason_first", "answer_first"):
            yes = fixed or (reason == "wrapped" and order == "answer_first")
            matrix[reason + "_" + order] = dict(pairs=144, plain=144, no_mark=144,
                                                alone=144, terminal=144 if yes else 0)
    terminal = sum(row["terminal"] for row in matrix.values())
    inside = 576 if fixed else 0
    return dict(matrix=matrix, example="D" if fixed else "A", old_assertions=26,
                old_cases=25, added_assertions=[fixed, True] + [fixed] * 5,
                formats=dict(inside=inside, inside_explanation=inside, outside=terminal,
                             outside_explanation=terminal, comma_explanation=terminal // 3,
                             space_explanation=terminal // 3),
                prose=dict(ordinary_abstentions=16, inside_negated_abstentions=0 if fixed else 48))


def expected_priority():
    out = {}
    for answer in ("explicit", "colon", "bold", "bold_period"):
        rows = {}
        for reason in ("option", "ruled_out", "bold_ruled_out", "incorrect", "bold_incorrect", "verb"):
            label = reason not in ("option", "verb")
            old_first = answer != "bold_period"
            old_last = old_first or reason in ("verb", "bold_incorrect", "bold_ruled_out")
            new_last = answer != "explicit" or not label
            rows[reason] = [12 * yes for yes in (old_first, not label, old_last, new_last)]
        out[answer] = rows
    return out


def verify(root):
    formats = {kind: [48, 48, 48, 48] for kind in ("bare", "plain", "ascii")}
    formats.update(bold=[47] * 4, bold_period=[48, 48, 0, 48], fullwidth=[48, 47, 48, 48])
    reference = dict(parsers={"21b8bef": expected_parser(False), "07647b6": expected_parser(True)},
                     existing_replies=dict(formats=formats, unique_bold_period=12),
                     priority=expected_priority())
    data = json.loads((root / "results.json").read_bytes(), object_pairs_hook=unique)
    if json.dumps(reference, sort_keys=True) != json.dumps(data, sort_keys=True):
        raise ValueError("unexpected replay results")
    native = json.loads((root / "pytest.json").read_bytes(), object_pairs_hook=unique)
    expected = {}
    for host, version in (("windows", "8.4.2"), ("linux", "8.2.1")):
        rows = []
        for parser in ("21b8bef", "07647b6"):
            for tests in ("21b8bef", "07647b6"):
                failures = 6 if parser == "21b8bef" and tests == "07647b6" else 0
                total = 25 if tests == "21b8bef" else 32
                rows.append(dict(parser=parser, tests=tests, pytest=version,
                                 passed=total - failures, failed=failures))
        expected[host] = rows
    if json.dumps(native, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValueError("unexpected pytest results")


if __name__ == "__main__":
    verify(Path(__file__).resolve().parent)
    print("GPT-OSS #319 revision verified: 576 pairs, 287 matched replies and 8 pytest runs.")
