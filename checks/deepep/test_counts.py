"""Compare two pinned DeepEP counting helpers with token-wise sets on CPU."""
import argparse
import ast
from collections import Counter
import hashlib
from itertools import product
import json
from pathlib import Path
from types import SimpleNamespace as NS
from typing import Optional, Tuple

HERE = Path(__file__).resolve().parent
PINS = {
    "009ee50": "c7a8c718039a54e62c6e5e7280912527cef69703fbaf4334aaa318e87d956941",
    "3667e3c": "286a11ca65675cd163fda8945b776f2db6d5a8c13a4c59866e16c8fde342eb4d",
}
# Logical domains, local domain, hybrid flag. EP8, 32 experts per rank.
TOPOLOGIES = ((1, 0, 0), (1, 0, 1), (2, 0, 1), (2, 1, 1))


def check(condition, note):
    if not condition:
        raise ValueError(note)


def matrices():
    for choices in product((-1, 0, 3, 4), repeat=6):
        yield [[-1 if r == -1 else 32 * r + j
                for j, r in enumerate(choices[a:a + 3])] for a in (0, 3)]


def controls():
    for label, one in (("local", [0, 1, 32, 33, 64, 65]),
                       ("split", [126, 127, 128, 129, 130, 131]),
                       ("spread", [0, 32, 64, 96, 128, 160])):
        for n in (1, 2, 32, 4096):
            yield label, n, [one[i % 6:] + one[:i % 6] for i in range(n)]


def counts(rows, step, local=None, domains=1):
    width = 256 // domains
    return sum(len({e // step for e in row if e >= 0 and e // width != local}) for row in rows)


def reference(rows, topology, multi, ignore, expand):
    domains, local, hybrid = topology
    domain_width = 256 // domains
    reduced_by_domain = multi and hybrid and domains > 1
    reduce_step = domain_width if reduced_by_domain else (32 if multi or not expand else 1)
    read = counts(rows, reduce_step)
    transfer_step = domain_width if multi else (1 if expand else 32)
    remote = counts(rows, transfer_step, local if ignore else None, domains) if domains > 1 else 0
    return remote, read


def prediction(rows, topology, multi, ignore, expand, expected):
    """Independent description of the two baseline effects."""
    domains, local, hybrid = topology
    first = rows[0][0]
    out, read = expected
    if multi and hybrid and domains == 1:
        read = sum(any(x >= 0 for x in row) for row in rows)
    if first == -1:
        read += 1
    if not multi and (ignore or domains > 1):
        if first == -1 or (ignore and first // (256 // domains) == local):
            out += 1
    return out, read


def prepare(folder):
    import torch
    check(torch.__version__.split("+")[0] == "2.10.0", "use torch 2.10.0")
    torch.set_num_threads(1)
    functions = []
    for revision, digest in PINS.items():
        source = (folder / (revision + ".txt")).read_bytes()
        check(hashlib.sha256(source).hexdigest() == digest, revision)
        fn, = [n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.FunctionDef)
               and n.name == "get_combine_bytes"]
        ctx = dict(torch=torch, Tuple=Tuple, Optional=Optional, num_experts=256,
                   num_bytes_per_combine_token=1, num_recv_tokens=0, num_max_tokens_per_rank=4096,
                   num_scaleup_recv_tokens=0, src_token_global_idx=torch.empty(0, dtype=torch.int64),
                   recv_topk_idx=torch.empty((0, 3), dtype=torch.int64))
        exec(compile(ast.Module([fn], type_ignores=[]), revision, "exec"), ctx)
        functions.append(ctx["get_combine_bytes"])

    def load(rows, dtype):
        tensor = torch.tensor(rows, dtype=getattr(torch, dtype), device="cpu")
        for fn in functions:
            fn.__globals__["topk_idx"] = tensor

    def run(topo, multi, ignore, expand, send):
        domains, local, hybrid = topo
        args = NS(allow_multiple_reduction=multi, allow_hybrid_mode=hybrid, ignore_local_traffic=ignore)
        buf = NS(scaleout_rank_idx=local, scaleup_rank_idx=0)
        pair = []
        for fn in functions:
            fn.__globals__.update(num_scaleup_ranks=8 // domains, num_scaleout_ranks=domains,
                                  buffer=buf, args=args, num_scaleout_send_tokens=send)
            remote, _, read = fn(expand)
            pair.append((remote, read))
        return tuple(pair)
    return load, run


def study(folder=None):
    live = folder is not None
    if live:
        load, run = prepare(folder)
    groups = {}
    compact = []
    digest = hashlib.sha256()
    strata = Counter()
    total = Counter()

    def compare(rows, key, dtype):
        if live:
            load(rows, dtype)
        for topo, multi, ignore, expand in product(TOPOLOGIES, (0, 1), (0, 1), (0, 1)):
            expected = reference(rows, topo, multi, ignore, expand)
            predicted = prediction(rows, topo, multi, ignore, expand, expected)
            # For multiple reduction, the unchanged dispatch input is supplied.
            old, new = run(topo, multi, ignore, expand, expected[0] if multi else 0) if live else (predicted, expected)
            check((old, new) == (predicted, expected), (key, topo, multi, ignore, expand, old, new, expected))
            digest.update(("%s %s %s %d %d %d %r %r\n" %
                           (key, dtype, topo, multi, ignore, expand, old, new)).encode())
            if key.startswith("grid"):
                group = "".join(map(str, (*topo, multi, ignore, expand)))
                bad = dict(pairs=1, old_wrong=int(old != expected), new_wrong=int(new != expected),
                           old_remote_over=int(old[0] > expected[0]), old_read_over=int(old[1] > expected[1]),
                           old_read_under=int(old[1] < expected[1]))
                groups.setdefault(group, Counter()).update(bad)
                total.update(bad)
            else:
                compact.append([key, dtype, *topo, multi, ignore, expand, *old, *new])

    for index, rows in enumerate(matrices()):
        for row in rows:
            active = [x for x in row if x >= 0]
            check(len(active) == len(set(active)), "repeated expert")
        strata["all_masked" if max(map(max, rows)) < 0 else "first_masked" if rows[0][0] < 0
               else "first_valid"] += 1
        compare(rows, "grid" + str(index), "int64")
    for label, n, rows in controls():
        for dtype in ("int32", "int64"):
            compare(rows, label + "-" + str(n), dtype)
    check(len(compact) == 768 and total["pairs"] == 131072, "schedule")
    return dict(strata=strata, grid=groups, grid_total=total, controls=compact,
                pairs=total["pairs"] + len(compact), digest=digest.hexdigest())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sources", type=Path)
    parser.add_argument("--save", type=Path)
    args = parser.parse_args()
    result = study(args.sources)
    if args.save:
        check(args.sources and not args.save.exists(), "a new output and both sources are required")
        args.save.write_text(json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n",
                             encoding="utf8", newline="\n")
    else:
        check(result == json.loads((HERE / "expected.json").read_bytes()), "saved observations")
    print(json.dumps({k: result[k] for k in ("pairs", "grid_total", "strata", "digest")}, sort_keys=True))


if __name__ == "__main__":
    main()
