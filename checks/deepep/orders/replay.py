"""Replay the order controls with PyTorch or verify every saved observation offline."""
import argparse
import ast
from collections import Counter
import gzip
import hashlib
from itertools import permutations
import json
from pathlib import Path
import runpy
from types import SimpleNamespace
from typing import Optional, Tuple

HERE = Path(__file__).resolve().parent
DRIVER = runpy.run_path(str(HERE.parent / "test_counts.py"))
check = DRIVER["check"]
VERSIONS = ("base", "mask_only", "group_only", "head")
LOG = HERE / "observations.jsonl.gz"


def load(sources):
    import torch
    check(torch.__version__.split("+")[0] == "2.10.0", "use torch 2.10.0")
    torch.set_num_threads(1)
    functions = []
    for revision, digest in DRIVER["PINS"].items():
        raw = (sources / (revision + ".txt")).read_bytes()
        check(hashlib.sha256(raw).hexdigest() == digest, revision)
        fn, = (f for f in ast.walk(ast.parse(raw))
               if isinstance(f, ast.FunctionDef) and f.name == "get_combine_bytes")
        functions.append(ast.unparse(fn))

    # Exchange just the grouping condition, retaining each revision's masking.
    base, head = functions
    before = "if args.allow_hybrid_mode:"
    after = "if args.allow_hybrid_mode and num_scaleout_ranks > 1:"
    check(base.count(before) == head.count(after) == 1, "single grouping condition")
    helpers = []
    for name, code in zip(VERSIONS, (base, head.replace(after, before),
                                     base.replace(before, after), head), strict=True):
        scope = dict(torch=torch, Tuple=Tuple, Optional=Optional, num_experts=256,
                     num_scaleup_ranks=8, num_scaleout_ranks=1, num_scaleup_recv_tokens=0,
                     num_scaleout_send_tokens=0, num_bytes_per_combine_token=1,
                     args=SimpleNamespace(allow_hybrid_mode=True, allow_multiple_reduction=True,
                                          ignore_local_traffic=False))
        exec(compile(code, name, "exec"), scope)
        helpers.append(scope["get_combine_bytes"])

    def get_reads(rows):
        tensor = torch.tensor(rows, dtype=torch.int64, device="cpu")
        output = []
        for fn in helpers:
            fn.__globals__["topk_idx"] = tensor
            remote, _, reads = fn(False)
            check(remote == 0, "single domain")
            output.append(reads)
        return output

    return get_reads


def summarize(raw, get_reads=None):
    """Check input identities, four results and counts against two independent derivations."""
    acc = Counter()
    digest = hashlib.sha256()
    distinct_inputs = set()
    both_active = active_cancellations = 0
    for index, (first, second) in enumerate(DRIVER["matrices"]()):
        acc["matrices"] += 1
        distinct = [len({e // 32 for e in row if e >= 0}) for row in (first, second)]
        reference = sum(distinct)
        occupied = sum(k > 0 for k in distinct)
        seen = {name: set() for name in VERSIONS}
        for order in permutations(range(3)):
            a = [first[i] for i in order]
            rows = [a, second]
            prefix = [index, list(order), *rows, reference]
            if get_reads:
                observed = get_reads(rows)
                line = (json.dumps(prefix + observed, separators=(",", ":")) + "\n").encode()
                raw.write(line)
            else:
                line = raw.readline()
                check(line, f"missing record {index} {order}")
                row = json.loads(line)
                check(row[:5] == prefix and len(row) == 9, f"routing input {index} {order}")
                observed = row[5:]
            digest.update(line)
            extra = int(a[0] == -1)
            expected = [occupied + extra, occupied, reference + extra, reference]
            check(observed == expected, f"read counts {index} {order}")
            acc["ordered"] += 1
            for name, actual in zip(VERSIONS, observed, strict=True):
                seen[name].add(actual)
                acc[name + "_under"] += int(actual < reference)
                acc[name + "_over"] += int(actual > reference)
                acc[name + "_equal"] += int(actual == reference)
            old, mask, group, _ = observed
            cancelled = old == reference and mask != reference and group != reference
            acc["cancelled"] += int(cancelled)
            distinct_inputs.add((tuple(a), tuple(second)))
            if all(distinct):
                both_active += 1
                active_cancellations += int(cancelled)
        for name, values in seen.items():
            acc[name + "_unstable"] += int(len(values) > 1)
    if get_reads is None:
        check(raw.read(1) == b"", "unexpected extra record")
    check(len(distinct_inputs) == 22528, "distinct reordered inputs")
    check((both_active, active_cancellations) == (23814, 2700), "nonempty tokens")
    formula = runpy.run_path(str(HERE / "independent_oracle.py"))["counts"]()
    check(dict(acc) == formula, "row multiplicities")
    return dict(counts=dict(acc), sha256=digest.hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, help="folder with the two pinned upstream files")
    parser.add_argument("--save", type=Path, help="create a new gzip file from a native run")
    args = parser.parse_args()
    if args.save and not args.sources:
        parser.error("--save requires --sources")
    if args.sources:
        import io
        reads = load(args.sources)
        buf = io.BytesIO()
        report = summarize(buf, reads)
        if args.save:
            with args.save.open("xb") as out:
                with gzip.GzipFile(filename="", mode="wb", fileobj=out, mtime=0) as zipped:
                    zipped.write(buf.getvalue())
    else:
        with gzip.open(LOG, "rb") as raw:
            report = summarize(raw)
    if not args.save:
        check(report == json.loads((HERE / "expected.json").read_bytes()), "recorded summary")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
