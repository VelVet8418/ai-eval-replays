"""Compare two pinned DeepInfer rule scorers with signed integer fixtures."""
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import ModuleType
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
TARGET = "eval/aime/bench.py"
BASE = "cae994b4ad6bd7db9ab719b59f378b6b37b24d866c52de8c57c30feddf803546"
PATCH = "bdf3184e0a51890878f6fc80123d519cf31fc867f04922090aacb30648faca48"
AFTER = "8495c6e3cd0476e2b49ab48abbe6021eba82ac3e"


def pinned(path, sha):
    data = path.read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(data).hexdigest() == sha, path
    return data


def unavailable(*args, **kwargs):
    raise AssertionError("dataset access outside this test")


def load(data, path):
    module = ModuleType("local_rule")
    module.__file__ = str(path)
    common = ModuleType("common.io")
    common.require_file = unavailable
    with patch.dict(sys.modules, {module.__name__: module, "common.io": common}), patch.object(sys, "path", sys.path[:]):
        exec(compile(data, TARGET, "exec"), module.__dict__)
    return module.score_rollout


def scorers(source, diff):
    before = pinned(source, BASE)
    change = pinned(diff, PATCH)
    with tempfile.TemporaryDirectory(dir=".") as tmp:
        root = Path(tmp).resolve()
        target = root / TARGET
        target.parent.mkdir(parents=True)
        target.write_bytes(before)
        subprocess.run(["git", "-c", "core.autocrlf=false", "apply", "--no-index",
                        "--include=" + TARGET, "-"], cwd=root, input=change,
                       env=dict(os.environ, GIT_CEILING_DIRECTORIES=str(root)), check=True)
        after = target.read_bytes()
        assert hashlib.sha1(f"blob {len(after)}\0".encode() + after).hexdigest() == AFTER
        return load(before, target), load(after, target)


def compare(pair, text, gold):
    def run(score):
        row = score({"raw_text": text}, {"answer": str(gold)})
        assert row["raw_text"] == text and row["gold"] == str(gold)
        return row["pred"], row["extract_source"], row["correct"]
    return tuple(map(run, pair))


def confusion(expected, actual):
    return ("t" if expected == actual else "f") + ("p" if actual else "n")


def grid(pair):
    digest = hashlib.sha256()
    rows = []
    totals = {}
    for style, size in [("plain", 1000), ("padded", 100)]:
        for kind in ("tail_number", "boxed"):
            for sign, symbol, factor in [("unsigned", "", 1), ("plus", "+", 1),
                                         ("ascii", "-", -1), ("unicode", "−", -1)]:
                for ref in ("magnitude", "neighbor"):
                    counts = dict.fromkeys(("pairs", "base_tp", "base_tn", "base_fp", "base_fn",
                                            "new_tp", "new_tn", "new_fp", "new_fn", "fixed",
                                            "regressed", "unchanged", "prediction_only"), 0)
                    for mag in range(size):
                        value = factor * mag
                        digits = str(mag) if style == "plain" else f"{mag:03d}"
                        token = symbol + digits
                        text = "Answer: " + token if kind == "tail_number" else r"\boxed{" + token + "}"
                        gold = mag if ref == "magnitude" else (mag + 1) % 1000
                        expected = value == gold
                        a, b = compare(pair, text, gold)
                        assert a[1] == b[1] == kind
                        counts["pairs"] += 1
                        counts["base_" + confusion(expected, a[2])] += 1
                        counts["new_" + confusion(expected, b[2])] += 1
                        if a[2] == b[2]:
                            counts["unchanged"] += 1
                            counts["prediction_only"] += int(a[0] != b[0])
                        else:
                            counts["fixed" if b[2] == expected else "regressed"] += 1
                        record = [text, gold, value, a, b]
                        digest.update((json.dumps(record, separators=(",", ":")) + "\n").encode("ascii"))
                    for key, count in counts.items():
                        totals[key] = totals.get(key, 0) + count
                    rows.append(dict(format=kind, digits=style, sign=sign, reference=ref, **counts))
    return rows, dict(**totals, rows_sha256=digest.hexdigest())


def boundaries(pair):
    # Single signed integers remain determinate even with trailing whitespace.
    for prefix in ("Answer: ", "<think>7</think>"):
        for token in ("-42", "−42"):
            for spaces in (397, 398):
                yield probe(pair, prefix + token, spaces, 42, "reject")
    for text in ("100 −42", "100−42", "− 42", "−42.5", "−1042", "42.", r"\boxed{− 42}",
                 "−42 or 42", "42 or −42", r"\boxed{100 −42}"):
        yield probe(pair, text, 0, 42, "unrated")


def probe(pair, body, spaces, gold, oracle):
    a, b = compare(pair, body + " " * spaces, gold)
    return dict(body=body, trailing_spaces=spaces, gold=gold, oracle=oracle,
                base_pred=a[0], base_path=a[1], base_accept=int(a[2]),
                new_pred=b[0], new_path=b[1], new_accept=int(b[2]))


def table(rows):
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=rows[0], lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue()


def main():
    if not __debug__:
        raise SystemExit("Enable assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("patch", type=Path)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--out", type=Path, default=Path.cwd())
    args = parser.parse_args()
    pair = scorers(args.source, args.patch)
    rows, summary = grid(pair)
    probes = list(boundaries(pair))
    products = {"grid.csv": table(rows), "boundaries.csv": table(probes),
                "summary.json": json.dumps(summary, indent=2) + "\n"}
    for name, body in products.items():
        if args.check:
            assert (HERE / name).read_text(encoding="utf8") == body, name
        else:
            args.out.mkdir(parents=True, exist_ok=True)
            (args.out / name).write_bytes(body.encode("utf8"))
    print(products["summary.json"], end="")


if __name__ == "__main__":
    main()
