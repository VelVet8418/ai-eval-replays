"""Probe local UTF-8 read-ahead using the adjacent pinned converter replay."""
import argparse
import contextlib
import csv
import io
import json
import platform
import runpy
import sys
import tempfile
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROW = b'{"messages":[{"role":"user","content":"a"}]}\n'
EXPECTED = [{"turns": ["a"]}]


def cases(boundary):
    for name, pos, suffix in [
        ("json", boundary - 1, b"{\n"),
        ("invalid_last", boundary - 1, b"\xff\n"),
        ("invalid_next", boundary, b"\xff\n"),
        ("split_lead", boundary - 1, b"\xc2\n"),
        ("valid", boundary - 1, ROW),
    ]:
        yield name, [ROW + b" " * (pos - len(ROW)) + suffix]
    yield "sparse", [ROW, b"", b"\n \t\n", b"\xff\n"]


def prefix(shards):
    # Independent byte-line oracle. Decode only the first nonblank record.
    for data in shards:
        for raw in io.BytesIO(data):
            if raw.strip():
                return [{"turns": [json.loads(raw.decode("utf8"))["messages"][0]["content"]]}]
    raise AssertionError("missing prefix")


def run(root, mod, spec, trace):
    out = root / "out"
    out.unlink(missing_ok=True)
    requested, opened = [], []
    stats = dict(lines=0, records=0, raw_bytes=0)
    original = Path.open

    def resolve(repo, filename, repo_type):
        assert repo == spec.hf_name and repo_type == "dataset"
        requested.append(filename)
        return str(root / filename)

    @contextlib.contextmanager
    def observe(path, *args, **kwargs):
        with original(path, *args, **kwargs) as handle:
            opened.append(path.name)
            def lines():
                for line in handle:
                    stats["lines"] += 1
                    yield line
            try:
                yield lines()
            finally:
                stats["raw_bytes"] += handle.buffer.raw.tell()

    def instrument(path, *args, **kwargs):
        opener = observe if path.parent == root and path.name in spec.jsonl_files else original
        return opener(path, *args, **kwargs)

    iterator = mod.iter_dataset_rows
    def counted(*args, **kwargs):
        for row in iterator(*args, **kwargs):
            stats["records"] += 1
            yield row

    hub = SimpleNamespace(hf_hub_download=resolve)
    args = SimpleNamespace(output_path=out, max_rows=1, config_name=None, split=None)
    with contextlib.ExitStack() as stack:
        stack.enter_context(patch.dict(sys.modules, {"huggingface_hub": hub}))
        if trace:
            stack.enter_context(patch.object(Path, "open", instrument))
            stack.enter_context(patch.object(mod, "iter_dataset_rows", counted))
        try:
            _, count = mod.convert_dataset(spec, args)
            assert count == 1
            status = "ok"
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            status = type(exc).__name__
    assert requested == list(spec.jsonl_files[:len(requested)])
    if trace:
        assert opened == requested
    data = out.read_bytes() if out.exists() else None
    return (status, data, requested), dict(opens=len(opened), **stats)


def trial(root, suite):
    replay = runpy.run_path(str(suite / "replay.py"))
    probe = root / "probe"
    probe.write_bytes(ROW + b" " * 1048576)
    with probe.open("r", encoding="utf-8") as handle:
        assert next(handle) == ROW.decode()
        boundary = handle.buffer.raw.tell()
    assert len(ROW) < boundary < probe.stat().st_size
    for version, source in replay["build"](root).items():
        mod = ModuleType("offline_converter")
        mod.__file__ = replay["FILE"]
        with patch.dict(sys.modules, {mod.__name__: mod}):
            exec(compile(source, mod.__file__, "exec"), mod.__dict__)
        spec = mod.require_dataset_spec("livecodebench/code_generation_lite")
        for name, shards in cases(boundary):
            assert prefix(shards) == EXPECTED
            for i, filename in enumerate(spec.jsonl_files):
                (root / filename).write_bytes(shards[i] if i < len(shards) else b"")
            native, _ = run(root, mod, spec, False)
            observed, stats = run(root, mod, spec, True)
            assert observed == native
            status, data, requests = observed
            rows = "absent" if data is None else len(data.splitlines())
            if status == "ok":
                assert [json.loads(line) for line in data.splitlines()] == EXPECTED
            else:
                assert data in (None, b"", b'{"turns": ["a"]}\n', b'{"turns": ["a"]}\r\n')
            yield dict(case=name, version=version, boundary=boundary, status=status,
                       output_rows=rows, requests=len(requests), **stats)


def main():
    if not __debug__:
        raise SystemExit("Enable assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", type=Path, default=HERE.parent)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        rows = list(trial(Path(tmp), args.suite.resolve()))
    assert len(rows) == 24
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    print(platform.python_implementation(), platform.python_version(), platform.system(), file=sys.stderr)
    if args.check:
        assert buf.getvalue() == (HERE / "results.csv").read_text(encoding="utf8"), "snapshot differs"
        print("Matched all 24 measurements")
    else:
        sys.stdout.buffer.write(buf.getvalue().encode("utf8"))


if __name__ == "__main__":
    main()
