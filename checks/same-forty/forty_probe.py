"""Run from a pinned gBench checkout with its test dependencies. All replies are local fixtures."""
import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(data):
    return json.dumps(data, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode("ascii")


def reject_network(event, args):
    # Windows asyncio creates a private socket pair over loopback for its wakeup pipe.
    if event in ("socket.connect", "socket.bind", "socket.getaddrinfo"):
        if event == "socket.getaddrinfo":
            host = args[0]
        elif getattr(args[0], "family", None) in (2, 10, 23):
            host = args[1][0]
        else:
            return
        if host not in ("127.0.0.1", "::1", b"127.0.0.1", b"::1"):
            raise RuntimeError("This probe does not use live endpoints")


def load_checkout():
    sys.addaudithook(reject_network)
    sys.path.insert(0, str(Path.cwd()))
    import pytest
    from gbench import cli, compare
    module = Path("gbench/compare.py")
    assert module.resolve() == Path(compare.__file__).resolve()
    spec = importlib.util.spec_from_file_location("compare_fixture", "tests/test_compare_runs.py")
    test = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(test)
    assert test.N == 40
    return cli, compare, test, pytest


def profiles(tiny):
    ks = [0, 6, 7, 12] if tiny else range(21)
    for total in ks:
        for wrong in (sorted(set([0, total//2, total])) if tiny else range(total+1)):
            yield total, wrong
    yield -1, 0  # a single comparison
    yield -2, 0  # there are no questions scored on both sides in the second comparison


def minimal(row):
    fields = ("questions", "test", "score_a", "score_b", "difference", "b_wins", "b_losses",
              "ties", "ci95", "p_value", "p_holm", "unscored_a", "unscored_b", "scored_only",
              "questions_not_fully_scored", "verdict", "notes")
    assert row["comparable"] and row["test"] == "mcnemar_exact"
    assert row["questions"] == 40 and row["missing_a"] == row["missing_b"] == 0
    return {k: row[k] for k in fields}


def experiment(tiny=False):
    cli, compare, test, pytest = load_checkout()
    lines, dictionary, labels = [], [], {}
    fixture_hashes = set()
    def intern(item):
        b = canonical(item)
        if b not in labels:
            labels[b] = len(dictionary)
            dictionary.append(item)
        return labels[b]
    raw_digest = hashlib.sha256()
    with tempfile.TemporaryDirectory() as td, pytest.MonkeyPatch.context() as mp:
        tmp = Path(td)
        records = {}
        def generate(model, wrong=(), dead=()):
            key = (model, tuple(wrong), tuple(dead))
            if key not in records:
                wd = tmp/("src"+str(len(records)))
                wd.mkdir()
                produce = test.run.__wrapped__(wd,mp)
                folder = produce(model,wrong=wrong,dead=dead)
                [file] = list(folder.glob("eval_*.json"))
                rec = json.loads(file.read_bytes())
                assert rec["model_short"] == model and rec["eval_name"] == "custom_jsonl"
                traces = rec["sample_traces"]
                assert len(traces) == 40
                assert len({v["global_idx"] for v in traces}) == 40
                fixture_hashes.add(sha(canonical([model, list(wrong), list(dead)])))
                records[key] = {p.name:p.read_bytes() for p in (file,folder/"metadata.json")}
            return records[key]
        inputs = [tmp/"left",tmp/"right"]
        def write(side, model, result):
            dest = inputs[side]/model
            dest.mkdir(parents=True,exist_ok=True)
            for filename, block in result.items():
                (dest/filename).write_bytes(block)
        singles = [tmp/"a",tmp/"b"]
        for i in range(2):
            singles[i].mkdir()
        for wins in ([6,7] if tiny else range(5,10)):
            for side in [0,1]:
                record = generate("focus", range(wins) if side == 0 else ())
                write(side,"focus",record)
                for file,blob in record.items():
                    (singles[side]/file).write_bytes(blob)
            for total,wrong in profiles(tiny):
                if total == -2:
                    write(0,"peer",generate("peer", range(20,40), range(20)))
                    write(1,"peer",generate("peer", dead=range(20,40)))
                elif total >= 0:
                    write(0,"peer",generate("peer",range(wrong),range(wrong,total)))
                    write(1,"peer",generate("peer"))
                paths = singles if total == -1 else inputs
                for flip in [0,1]:
                    left,right = paths[flip],paths[1-flip]
                    report = compare.compare_runs(left,right)
                    rows = report["suites"]
                    assert len(rows) == (1 if total == -1 else 2)
                    dest = tmp/"out"/str(len(lines))
                    buf = io.StringIO()
                    with contextlib.redirect_stdout(buf):
                        code = cli.main(["--compare",str(left),str(right),"--results-dir",str(dest)])
                    assert code == 0
                    [on_disk] = list(dest.glob("compared-*/comparison.json"))
                    assert json.loads(on_disk.read_bytes()) == report
                    assert compare.format_table(report) in buf.getvalue()
                    keyed = {r.get("model_short","focus"):minimal(r) for r in rows}
                    assert set(keyed) == ({"focus"} if total == -1 else {"focus","peer"})
                    raw_digest.update(canonical([wins,total,wrong,flip,keyed])+b"\n")
                    lines.append([wins,total,wrong,flip,intern(keyed["focus"]),
                                  intern(keyed["peer"]) if "peer" in keyed else None])
    return dict(rows=lines,table=dictionary,stream=raw_digest.hexdigest(),models=len(records),
                presets=sha(canonical(sorted(fixture_hashes))),python=sys.version.split()[0],
                pytest=pytest.__version__,module=sha(Path(compare.__file__).read_bytes()),
                fixture=sha(Path(test.__file__).read_bytes()),probe=sha(Path(__file__).read_bytes()))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable Python assertions before running this replay")
    record = experiment("--small" in sys.argv[2:])
    with Path(sys.argv[1]).open("xb") as out:
        out.write(canonical(record)+b"\n")
    print(len(record["rows"]), len(record["table"]), record["stream"])
