"""Validate the archived CLI comparison from logical aliases and write order alone."""
from collections import Counter
from itertools import product
import json
from pathlib import Path
import runpy


HERE = Path(__file__).resolve().parent


def expect(variant, models, efforts, evals, ids):
    # Each numeric marker is unique. An exact pair survives only when the
    # returned logical name is unchanged and the last writer is that pair.
    inputs = [(name, model + "-" + effort)
              for model, effort, name in product(models, efforts, evals)]
    physical = {}
    summaries = {}
    original_names = []
    distinct = variant in ("reference", "353")
    for i, (name, alias) in enumerate(inputs):
        wire = alias.replace("/", "__")
        stem = name + "_" + wire
        original_names.append(stem)
        file_id = i if distinct else stem
        physical[file_id] = ids[name, alias]
        if variant == "258":
            key = (name, wire)
        elif variant == "reference":
            key = (name, alias)
        else:
            # These two variants include fixed timestamp metadata in the
            # returned model name, so their exact-identity overlap is empty.
            key = (None, file_id)
        summaries[key] = file_id
    lost = []
    for pos, pair in enumerate(inputs):
        path = pos if distinct else original_names[pos]
        if physical[path] != ids[pair]:
            lost.append(ids[pair])
    names = Counter(inputs) & Counter(summaries.keys())
    exact = sum(ids[key] == physical[summaries[key]] for key in names)
    unique = len(set(original_names))
    counts = dict(requests=len(inputs), sets=len(physical), intact=len(inputs)-len(lost),
                  rows=len(summaries), identities=sum(names.values()),
                  distinct_expected_scores=len({physical[p] for p in summaries.values()}),
                  renamed=len(inputs)-unique if distinct else 0)
    return counts, dict(overwritten_ids=lost, exact=exact)


def main():
    if not __debug__:
        raise SystemExit("Enable assertions")
    r = runpy.run_path(str(HERE / "replay.py"))
    data = json.loads((HERE / "results.json").read_bytes())
    assert set(data) == {"base", "258", "353", "reference"}
    assert len(r["IDS"]) == 144 and set(r["IDS"].values()) == set(range(144))
    n = 0
    for variant, result in data.items():
        expected = {}
        for m, e, debug in product((0, 1), repeat=3):
            models = r["MODELS"][::-1] if m else r["MODELS"]
            names = r["EVALS"][::-1] if e else r["EVALS"]
            counts, batch = expect(variant, models, r["EFFORTS"], names, r["IDS"])
            assert result["counts_per_batch"] == counts
            expected[f"{m}{e}{debug}"] = batch
            n += counts["requests"]
        assert result == dict(counts_per_batch=counts, batches=expected)
    assert n == 4608
    print("4,608 synthetic result writes across 32 batches. File ownership and exact-match totals agree.")


if __name__ == "__main__":
    main()
