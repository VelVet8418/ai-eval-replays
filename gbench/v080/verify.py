"""Reconstruct the finite experiments without importing gbench or running a model."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import runpy
from fractions import Fraction


HERE = Path(__file__).resolve().parent
EVIDENCE = HERE / "evidence"
REV = "2a3519e50b87bd4672a82cb91a6061949520ea55"
HOSTS = ("Windows", "Linux")
PINS = {
    "hosts": "ce063b2697b1dc9d07b09a34493699d07d109870377574a8b480a4992e6106bf",
    "release": "db805d50c8c1c453b874fdc757ea5dbcf2c7aa9a5489e7347392c8a1d6769bca",
}
SHAPES = ((4, 2), (6, 2), (6, 3), (8, 2), (8, 4))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def digest(data):
    return sha256(data).hexdigest()


def read(name):
    def unique(fields):
        result = dict(fields)
        require(len(fields) == len(result), "duplicate key in " + name)
        return result
    data = (EVIDENCE / (name + ".json")).read_bytes()
    if name in PINS:
        require(digest(data) == PINS[name], "snapshot " + name)
    return json.loads(data, object_pairs_hook=unique)


def equal(got, want, name):
    # Serialization also distinguishes a boolean from an integer.
    require(canonical(got) == canonical(want), name)


def score(bits):
    return [len(bits), bits.count("1"), float(round(Fraction(100 * bits.count("1"), len(bits)), 2))]


def runner(fixed):
    rows = []
    for omit, reverse, dry in product(("none", "lose_right", "lose_left"), (False, True), (False, True)):
        block = fixed and omit != "none"
        saved = not (block or dry)
        bits = {"none":"1010", "lose_right":"101", "lose_left":"100"}[omit]
        rows.append(dict(omit=omit, reversed=reverse, dry_run=dry, exit=2 if block else 0,
                         created=saved, results=int(saved), accuracy=score(bits)[2] if saved else None,
                         total=len(bits) if saved else None, comparable=False if saved else None))
    return dict(cli=rows, full=50.0, shards=[100.0, 0.0], simulated_replies=8)


def traces(record, fixed):
    require(set(record) == {"runner", "controls", "cases"}, "trace sections")
    equal(record["runner"], runner(fixed), "JSONL + command line")
    equal(record["controls"], {
        "unchanged":[4,2,50.0], "legacy":[4,2,50.0], "excluded":[4,2,66.67],
        "outage":[4,2,66.67], "empty":[2,2,100.0], "attempts":[4,2,50.0],
    }, "saved but unscored replies, attempts and legacy counts")
    designs = ((n, format(i, "0%db" % size)) for size, n in SHAPES for i in range(2 ** size))
    counts = Counter()
    for (n, bits), block in zip(designs, record["cases"], strict=True):
        whole = score(bits)
        variants = []
        counts["whole"] += 1
        for location, value in enumerate(bits):
            # Deleting one binary answer preserves the shard fraction iff all its
            # answers are identical. Each shard in these designs has at least two.
            peers = bits[location % n::n]
            if peers.count(value) != len(peers):
                result = "accuracy"
            elif fixed:
                result = "count"
            else:
                result = score(bits[:location] + bits[location+1:])
            if isinstance(result, str):
                counts[result] += 1
            else:
                counts["higher" if result[2] > whole[2] else
                       "lower" if result[2] < whole[2] else "equal"] += 1
            variants.append(result)
        equal(block, [n, bits, whole, variants], "trace row %d / %s" % (n, bits))
    return dict(counts)


def expected_sources(fixed):
    a = ("gsm8k", "a", "hf")
    b = ("gsm8k", "b", "hf")
    c = ("gsm8k", "a", "remote")
    d = ("hellaswag", "a", "hf")
    layouts = {"single":[a], "disjoint":[a,d], "models":[a,b], "formats":[a,c],
               "mixed":[a,c,b,d], "same-key":[a,a],
               "same-name":[("gsm8k","base_m","hf"), ("gsm8k_base","m","hf")]}
    for name, groups in layouts.items():
        for sharded in (False, True):
            sources, index, results = [], {}, {}
            repeated = Counter(suite for suite, _, _ in groups)
            for j, (suite, model, fmt) in enumerate(groups):
                count = (3 if fmt == "remote" else 2) if sharded else 1
                stem = "eval_" + "_".join((suite, model, fmt))
                paths = []
                for i in range(1, count + 1):
                    suffix = f".shard-{i}of{count}" if sharded else ""
                    paths.append(f"run-{j}-{i}/{stem}{suffix}.json")
                sources.append([suite, model, fmt, paths])
                results[stem + ".json"] = [suite, model, fmt, 0.0 if j % 2 else 100.0,
                                           paths if sharded else None]
                extra = dict(shards=count) if sharded else {}
                if fixed and repeated[suite] > 1:
                    confs = index.setdefault(suite, {"configurations":[]})["configurations"]
                    confs.append(dict(model_short=model, format=fmt, files=paths, **extra))
                else:
                    index[suite] = dict(files=paths, **extra) if sharded else paths[0]
            modes = ["write", "dry"] + ([] if sharded else ["link"])
            if name in {"models", "formats", "mixed", "same-name"}:
                modes.extend(["cli", "cli-dry"])
            for mode, reverse in product(modes, (False, True)):
                code = {"same-key":"duplicate", "same-name":"collision"}.get(name, 0)
                if code and mode.startswith("cli"):
                    code = 2
                made = code == 0 and not mode.endswith("dry")
                names = sorted(results) if made or (code == 0 and mode == "dry") else []
                yield dict(shape=name, sharded=sharded, inputs=sources, mode=mode, reverse=reverse,
                           code=code, created=made, planned=names, index=index if made else None,
                           outputs=[results[n] for n in names] if made else [])


def sources(record, fixed):
    for i, (got, want) in enumerate(zip(record, expected_sources(fixed), strict=True)):
        equal(got, want, f"source row {i} {want['shape']} {want['mode']}")
    return sum(row["index"] is not None for row in record)


def release(doc):
    require(doc["revision"] == REV and doc["tag"] == "v0.8.0", "release identity")
    require([item["number"] for item in doc["included"]] == [142,165,173,217,218], "included PRs")
    nodes = doc["nodes"]
    require(nodes == sorted(set(nodes)) and len(nodes) == 278, "unique release tests")
    require(set(doc["tests"]) == set(HOSTS), "host list")
    observed = Counter()
    for node in nodes:
        matches = [k for k, selection in doc["selection"].items()
                   if any(node == flag or node.startswith(flag + "::") for flag in selection)]
        require(len(matches) == 1, node)
        observed[matches[0]] += 1
    require(observed == {"earlier":236, "paths":15, "merge":27}, "release selection")
    for host in HOSTS:
        result = doc["tests"][host]
        require(result["nodeids_sha256"] == digest(canonical(nodes)), "node IDs " + host)
        require(result["passed"] == len(nodes) and result["skipped"] == 0, "passes " + host)


def verify():
    release(read("release"))
    reg = runpy.run_path(str(HERE / "regressions.py"))
    reg["verify"](reg["read"]())
    runpy.run_path(str(HERE / "edges.py"))["verify"]()
    print("Selected tests | 1135 IDs across overlapping runs, 112/112 per host for native stubs.")
    manifest = read("hosts")
    require(manifest["revision"] == REV, "probe revision")
    for name, pin in manifest["files"].items():
        require(digest((HERE / name).read_bytes()) == pin, name)
    samples = {}
    for name, hashes in manifest["digests"].items():
        record = read(name)
        equal(hashes, {host:digest(canonical(record)) for host in HOSTS}, name + " host hashes")
        samples[name] = record
    require(traces(samples["before-trace"], False) == {
        "whole":656, "accuracy":3328, "higher":768, "lower":768, "equal":64}, "before totals")
    require(traces(samples["after-trace"], True) == {
        "whole":656, "accuracy":3328, "count":1600}, "after totals")
    before, after = samples["before-sources"], samples["after-sources"]
    require(sources(before, False) == sources(after, True) == 42, "emitted indexes")
    require(len(before) == len(after) == 102 and
            sum(a != b for a, b in zip(before, after, strict=True)) == 30, "index changes")
    print("v0.8.0 | 5 included changes, 278 selected passes on each host.")
    print("Scores | 656 complete, 4928 missing one, 1536 shifted scores, 0 after the guard.")
    print("Sources | 102 cases, 42 indexes, 30 repaired, all outputs unchanged.")


if __name__ == "__main__":
    verify()
