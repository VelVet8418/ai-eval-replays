"""Independent offline verification by closed-form counting and interval endpoints."""
from copy import deepcopy
from hashlib import sha256
import json
from math import comb
from pathlib import Path

DIGEST = "d194e96b5265d8440ffbcaaaf4f384c6dc9701e5e417b997ff2ac689476be23d"


def verify(doc):
    a, b = 4, 5
    n = a + b
    within = comb(a, 2) + comb(b, 2)
    pairs = comb(n, 2)
    expected_local = {
        "ids": {"A": list(range(101, 105)), "B": list(range(201, 206))},
        "start_ms": 100, "end_ms": 1100, "delivered": n, "clean_match": True,
        "controls": {
            "swap": dict(changed_histogram=0, cross_request=a*b, same_request=within,
                         touches_final=pairs-comb(n-2, 2), rejected=pairs, same_lengths=pairs),
            "replace": dict(changed_histogram=n*(n-1), cross_request=2*a*b, same_request=2*within,
                            touches_final=2*(n-1), rejected=2*pairs, same_lengths=2*pairs),
        },
    }
    expected = {}
    for name, lo, flushed in (("shared", 10, False), ("staggered", 11, False), ("flush", 10, True)):
        # A's sole candidate interval ends at 11. B's first ends at lo+1.
        shared = not flushed and lo + 1 <= 11
        expected[name] = {
            "retained_steps": [[10, 11], list(range(lo, 13))],
            "flushed_steps": [[11] if flushed else [], []],
            "window": dict(window_steps=1, window_seconds=max(125, 250)/1000, tokens=3+2) if shared else {},
        }
    if json.dumps(doc, sort_keys=True) != json.dumps(dict(local=expected_local, upstream=expected), sort_keys=True):
        raise ValueError("unexpected interval or caller counts")


if __name__ == "__main__":
    raw = Path(__file__).with_name("results.json").read_bytes().replace(b"\r\n", b"\n")
    data = json.loads(raw)
    verify(data)
    if sha256(raw).hexdigest() != DIGEST:
        raise ValueError("unexpected artifact digest")
    for path, value in [
        (("upstream", "shared", "window", "tokens"), 9),
        (("upstream", "staggered", "window"), {"tokens": 0}),
        (("local", "controls", "swap", "rejected"), 35),
        (("local", "ids", "A", 3), 205),
    ]:
        obj = bad = deepcopy(data)
        for field in path[:-1]:
            obj = obj[field]
        obj[path[-1]] = value
        try:
            verify(bad)
        except ValueError:
            continue
        raise RuntimeError("undetected mutation")
    print("3 upstream windows, 1 clean transcript, 108 local ID controls, 4 verifier mutations rejected")
