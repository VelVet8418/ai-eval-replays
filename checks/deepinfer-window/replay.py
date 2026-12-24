"""Offline companion to DeepInfer #361. Provide a local, pinned _decode_metrics.py."""
import ast
from hashlib import sha256
from itertools import combinations, pairwise, permutations
import json
from pathlib import Path
import sys
from typing import NamedTuple

DIGEST = "794f3258dd628b9938a87e1a9bf26f25b2be193bd9ee2b2421fa1115cf781ec6"


def extract(path):
    raw = Path(path).read_bytes()
    if sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Expected the unmodified PR source at 030e462")
    parts = [x for x in ast.parse(raw).body if isinstance(x, (ast.ClassDef, ast.FunctionDef))
             and x.name in ("DecodeStep", "measured_decode_metrics")]
    scope = dict(pairwise=pairwise, NamedTuple=NamedTuple)
    exec(compile(ast.Module(body=parts, type_ignores=[]), "pinned-excerpts", "exec"), scope)
    return scope["DecodeStep"], scope["measured_decode_metrics"]


# Synthetic example. The two driver clocks have different origins, in seconds.
# Entries describe one request per driver. Step 10 is a zero-output time anchor.
EVENTS = {
    "A": [(10, 1, []), (11, 1.125, [101, 102, 103]), (12, 1.25, [104])],
    "B": [(10, 70, []), (11, 70.25, [201, 202]), (12, 70.5, [203, 204]), (13, 70.75, [205])],
}
# Independent caller transcript, milliseconds on a single clock.
CALLER = {
    "A": (100, 450, [101, 102, 103, 104]),
    "B": (120, 1100, [201, 202, 203, 204, 205]),
}


def count_windows(path):
    step, measure = extract(path)
    result = {}
    for case in ("shared", "staggered", "flush"):
        # Model only the rows kept by the benchmark. Both completion rows
        # are excluded. In staggered mode B starts recording one step later.
        windows = []
        for driver, events in EVENTS.items():
            start = int(case == "staggered" and driver == "B")
            windows.append([step(n, t, len(ids), case == "flush" and driver == "A" and n == 11)
                            for n, t, ids in events[start:-1]])
        metrics = measure(windows, cp_size=1)
        result[case] = {
            "retained_steps": [[x.step for x in window] for window in windows],
            "flushed_steps": [[x.step for x in window if x.flushed] for window in windows],
            "window": {k.removeprefix("decode_committed_"): v for k, v in metrics.items()
                       if k in ("decode_committed_window_steps", "decode_committed_window_seconds",
                                "decode_committed_tokens")},
        }
    return result


def reconcile():
    emitted = {k: [x for _, _, ids in ev for x in ids] for k, ev in EVENTS.items()}
    actual = {k: ids for k, (_, _, ids) in CALLER.items()}
    if actual != emitted:
        raise ValueError("clean transcript differs")
    slots = [(k, i) for k, ids in actual.items() for i in range(len(ids))]
    controls = {}
    for kind, pairs in [("swap", combinations(slots, 2)), ("replace", permutations(slots, 2))]:
        stats = dict(same_request=0, cross_request=0, rejected=0, changed_histogram=0,
                     touches_final=0, same_lengths=0)
        for (a, i), (b, j) in pairs:
            mutated = {k: ids.copy() for k, ids in actual.items()}
            mutated[a][i] = actual[b][j]
            if kind == "swap":
                mutated[b][j] = actual[a][i]
            stats["same_request" if a == b else "cross_request"] += 1
            stats["rejected"] += mutated != emitted
            stats["touches_final"] += i == len(actual[a])-1 or (kind == "swap" and j == len(actual[b])-1)
            stats["changed_histogram"] += sorted(sum(mutated.values(), [])) != sorted(sum(emitted.values(), []))
            stats["same_lengths"] += all(len(mutated[k]) == len(emitted[k]) for k in actual)
        controls[kind] = stats
    return dict(ids=emitted, clean_match=True, controls=controls,
                start_ms=min(t for t, _, _ in CALLER.values()),
                end_ms=max(t for _, t, _ in CALLER.values()),
                delivered=sum(map(len, actual.values())))


if __name__ == "__main__":
    print(json.dumps(dict(upstream=count_windows(sys.argv[1]), local=reconcile()), indent=2, sort_keys=True))
