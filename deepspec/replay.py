"""Replay four pinned DeepSpec converter variants against synthetic local shards."""
import contextlib
import csv
import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

DATA = Path(__file__).resolve().parent / "inputs"
FILE = "eval_datasets/convert_eval_datasets_to_jsonl.py"
BLOBS = {"base": "5f63ce7c6b674ba406e4118a6d352121973b1053",
         "100": "4131d6ded67ca9a8c8826371e0d300210d26a628",
         "101": "aaddcb69b95cb2b653f3efc959ea3c145c626a5a"}


def build(root):
    base = (DATA / "converter.base").read_bytes().replace(b"\r\n", b"\n")
    files = {}
    for version, blob in BLOBS.items():
        path = root / version / FILE
        files[version] = path
        path.parent.mkdir(parents=True)
        path.write_bytes(base)
        if version != "base":
            diff = (DATA / (version + ".diff")).read_bytes().replace(b"\r\n", b"\n")
            subprocess.run(["git", "-c", "core.autocrlf=false", "apply", "--no-index", "-"],
                           cwd=root / version, input=diff, check=True,
                           env=dict(os.environ, GIT_CEILING_DIRECTORIES=str(root)))
        data = path.read_bytes()
        assert hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest() == blob
    merged = subprocess.check_output(["git", "merge-file", "-p", files["100"], files["base"], files["101"]])
    return {**{k: p.read_bytes() for k, p in files.items()}, "combined": merged}


def plans():
    for limit in (1, 2, 3, 4, 7, 10):
        yield "clean_limit", limit, "ok"
        yield "past_limit", limit, "bad_line" if limit % 2 else "missing_shard"
    for limit in (None, 12, 15):
        yield "complete", limit, "ok"
    for limit in (0, -1):
        for fault in ("ok", "bad_first"):
            yield "nonpositive", limit, fault
    for fault in ("bad_line", "missing_shard", "interrupt", "invalid_turn"):
        yield "required", 5, fault
    yield "existing", 2, "ok"


def one(root, converter, spec, output, limit, fault, offset):
    # A real file backs each of the six names in the upstream LiveCodeBench spec.
    for i, name in enumerate(spec.jsonl_files):
        path = root / name
        if fault == "missing_shard" and i * 2 == offset:
            path.unlink(missing_ok=True)
            continue
        with path.open("w", encoding="utf8") as handle:
            for j in (i * 2, i * 2 + 1):
                row = {"messages": [{"role": "user", "content": f"sample-{j}"}]}
                if fault == "invalid_turn" and j == offset:
                    row["messages"][0]["content"] = ""
                bad = fault in ("bad_line", "bad_first") and j == offset
                handle.write(("{" if bad else json.dumps(row)) + "\n")

    events = dict(requests=0, next_calls=0, lines=0)
    def resolve(repo, filename, repo_type):
        assert repo == spec.hf_name and repo_type == "dataset"
        events["requests"] += 1
        assert filename == spec.jsonl_files[events["requests"] - 1]
        if fault == "interrupt" and events["requests"] == 2:
            raise KeyboardInterrupt
        return str(root / filename)

    original = Path.open
    @contextlib.contextmanager
    def measured(path, *args, **kwargs):
        with original(path, *args, **kwargs) as handle:
            def lines():
                while True:
                    events["next_calls"] += 1
                    line = next(handle, None)
                    if line is None:
                        return
                    events["lines"] += 1
                    yield line
            yield lines()

    def opened(path, *args, **kwargs):
        if path.parent == root and path.name in spec.jsonl_files:
            return measured(path, *args, **kwargs)
        return original(path, *args, **kwargs)

    args = SimpleNamespace(output_path=output, max_rows=limit, config_name=None, split=None)
    hub = SimpleNamespace(hf_hub_download=resolve)
    with patch.dict(sys.modules, {"huggingface_hub": hub}), patch.object(Path, "open", opened):
        try:
            _, written = converter.convert_dataset(spec, args)
            status = "ok"
        except (FileExistsError, FileNotFoundError, json.JSONDecodeError, KeyboardInterrupt, ValueError) as exc:
            status = type(exc).__name__
    rows = "absent"
    if output.exists():
        if output.read_bytes() == b"existing":
            rows = "preserved"
        else:
            parsed = [json.loads(s) for s in output.read_text(encoding="utf8").splitlines()]
            rows = len(parsed)
            assert parsed == [{"turns": [f"sample-{i}"]} for i in range(rows)]
    if status == "ok":
        assert written == rows == (12 if limit is None else max(0, min(12, limit)))
    return dict(status=status, output=rows, **events)


def trial():
    with tempfile.TemporaryDirectory(dir=".") as tmp:
        root = Path(tmp).resolve()
        for version, source in build(root).items():
            module = ModuleType("offline_converter")
            module.__file__ = FILE
            with patch.dict(sys.modules, {module.__name__: module}):
                exec(compile(source, FILE, "exec"), module.__dict__)
            spec = module.require_dataset_spec("livecodebench/code_generation_lite")
            assert len(spec.jsonl_files) == 6
            stops = version in ("100", "combined")
            cleans = version in ("101", "combined")
            for i, (group, limit, fault) in enumerate(plans()):
                out = root / (version + "-" + str(i) + ".jsonl")
                if group == "existing":
                    out.write_bytes(b"existing")
                offset = limit if group == "past_limit" else 0 if group == "nonpositive" else 2
                first = one(root, module, spec, out, limit, fault, offset)
                retry = dict(status="", output="", requests="", next_calls="", lines="")
                failed = group == "required" or (group == "past_limit" and not stops) or fault == "bad_first"
                if failed:
                    assert first["status"] == {"bad_line": "JSONDecodeError", "bad_first": "JSONDecodeError",
                        "missing_shard": "FileNotFoundError", "interrupt": "KeyboardInterrupt",
                        "invalid_turn": "ValueError"}[fault]
                    assert first["output"] == ("absent" if cleans else offset)
                    retry = one(root, module, spec, out, limit, "ok", 0)
                    assert retry["status"] == ("ok" if cleans else "FileExistsError")
                    if not cleans:
                        assert retry["output"] == offset and retry["requests"] == 0
                elif group == "existing":
                    assert first["status"] == "FileExistsError" and first["output"] == "preserved"
                    assert first["requests"] == 0
                else:
                    assert first["status"] == "ok"
                if group == "clean_limit":
                    assert first["lines"] == limit + int(not stops)
                    assert first["requests"] == (first["lines"] + 1) // 2
                if group == "nonpositive":
                    assert first["lines"] == first["requests"] == 1
                if group == "past_limit" and stops:
                    assert first["lines"] == limit
                yield dict(version=version, group=group, limit=limit if limit is not None else "all",
                           fault=fault, **first, **{"retry_" + k: v for k, v in retry.items()})


def main():
    if not __debug__:
        raise SystemExit("Enable Python assertions")
    rows = list(trial())
    assert len(rows) == 96 and rows == list(trial())
    print(platform.system(), platform.python_version(), file=sys.stderr)
    writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    main()
