"""Rebuild the fixed single-record requests. This file never sends a request."""
from hashlib import sha256
import json
from random import Random


SYSTEM = (
    "Check one evaluation shard. total is the number of expected attempts. "
    "Each item of traces is one saved attempt. 1 means correct, 0 means incorrect, X means unscored. "
    "X counts as a saved attempt. accuracy is a valid percentage over scored attempts only. "
    "If present, saved is the exact length of traces. "
    "Return C if all expected attempts have a trace, or M if a trace is missing. "
    "Reply with exactly one letter, C or M."
)
ARMS = ("raw", "last", "adjacent")


def compact(obj):
    return json.dumps(obj, separators=(",", ":"), allow_nan=False)


def design():
    rng = Random(270912)
    records, requests = [], []
    for i, n in enumerate((7, 9, 11, 13, 15, 17)):
        for family in ("flat", "unscored", "mixed"):
            if family == "flat":
                traces = [i % 2] * n
            else:
                traces = [0, 1] * (n // 2) + ["X"]
                if family == "mixed":
                    traces[1] = "X"
                    traces[2] = "X"
            rng.shuffle(traces)
            target = {"flat":i % 2, "unscored":"X", "mixed":1 - i % 2}[family]
            for lose in (False, True):
                items = traces.copy()
                if lose:
                    items.remove(target)
                score = round(100 * items.count(1) / (items.count(1) + items.count(0)), 2)
                item = dict(total=n, traces=items, accuracy=score)
                idx = len(records)
                records.append(dict(family=family, **item))
                for arm in ARMS:
                    data = item.copy()
                    if arm == "last":
                        data["saved"] = len(items)
                    if arm == "adjacent":
                        data = dict(total=n, saved=len(items), traces=items, accuracy=score)
                    prompt = compact(data)
                    key = sha256((SYSTEM + "\n" + prompt).encode()).hexdigest()
                    requests.append(dict(row=idx, arm=arm, prompt=prompt, id=key))
    rng.shuffle(requests)
    assert len(set(r["id"] for r in requests)) == 108
    return dict(model="glm-5.3-flash", temperature=0.1, thinking="disabled", max_tokens=32,
                system=SYSTEM, records=records, requests=requests,
                primary="correct strict single-letter answers out of 36, last minus raw",
                secondary="adjacent minus last, missed losses, false alarms, invalid outputs",
                missing="No retry. Treat invalid or unavailable responses as incorrect. Retain every row.")


if __name__ == "__main__":
    print(compact(design()))
