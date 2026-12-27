"""Record the lineage of synthetic gbench merges and joins, without model requests."""
import contextlib
import io
import itertools
import json
from pathlib import Path
import sys
import tempfile

from gbench import cli
from gbench.merge import MergeError, merge_runs, union_runs
from gbench.runners.evals import eval_result_filename

A = ("gsm8k", "a", "hf")
B = ("gsm8k", "b", "hf")
C = ("gsm8k", "a", "remote")
D = ("hellaswag", "a", "hf")
SHAPES = {
    "single": [A],
    "disjoint": [A, D],
    "models": [A, B],
    "formats": [A, C],
    "mixed": [A, C, B, D],
    "same-key": [A, A],
    "same-name": [("gsm8k", "base_m", "hf"), ("gsm8k_base", "m", "hf")],
}


def inputs(root, shape, sharded):
    dirs, sources = [], []
    for j, (suite, model, fmt) in enumerate(SHAPES[shape]):
        n = (3 if (model, fmt) == ("a", "remote") else 2) if sharded else 1
        files = []
        for i in range(1, n + 1):
            folder = root / f"run-{j}-{i}"
            folder.mkdir(parents=True)
            ok = j % 2 == 0
            data = dict(benchmark_type="eval", eval_name=suite, model_name="lab/" + model,
                        model_short=model, format=fmt, total_questions=1, status="success",
                        sample_traces=[dict(sample_key=f"q{i}", global_idx=i-1,
                                            is_correct=ok, category="toy")],
                        accuracy=float(100*ok), correct_answers=int(ok))
            if sharded:
                data.update(shard=f"{i}/{n}", shard_index=i, shard_count=n, shard_applied=True)
            path = folder / eval_result_filename(suite, model, fmt, shard=data)
            path.write_text(json.dumps(data), encoding="utf8")
            (folder / "metadata.json").write_text(json.dumps({"gbench":{"commit":"same"}}), encoding="utf8")
            dirs.append(folder)
            files.append(path.relative_to(root).as_posix())
        sources.append([suite,model,fmt,files])
    return dirs, sources


def relative(value, root):
    if isinstance(value, dict):
        return {k: relative(v, root) for k, v in value.items()}
    if isinstance(value, list):
        return [relative(v, root) for v in value]
    if isinstance(value, str) and Path(value).is_absolute():
        return Path(value).relative_to(root).as_posix()
    return value


def run(row, root, dirs, sources, mode, reverse):
    dest = root / f"out-{mode}-{int(reverse)}"
    if reverse:
        dirs = dirs[::-1]
    dry = mode == "dry"
    code = 0
    paths = []
    if mode in ("cli", "cli-dry"):
        args = ["--merge", *map(str,dirs), "--results-dir", str(dest)]
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            code = cli.main(args + (["--dry-run"] if mode == "cli-dry" else []))
        paths = sorted(dest.rglob("eval_*.json"))
    else:
        try:
            if mode == "link":
                paths = union_runs(dirs, dest, link=True)
            else:
                paths = merge_runs(dirs, dest, dry_run=dry)
        except MergeError as exc:
            code = ("collision" if "would both write" in str(exc)
                    else "duplicate" if "appears" in str(exc) else "other")
    metas = list(dest.rglob("metadata.json"))
    assert len(metas) <= 1
    meta = relative(json.loads(metas[0].read_bytes())["suites"], root) if metas else None
    actual = []
    for path in sorted(paths):
        if not path.is_file():
            assert dry
            continue
        data = json.loads(path.read_bytes())
        actual.append([data["eval_name"], data["model_short"], data["format"],
                       data["accuracy"], relative(data.get("merged_from"), root)])
    return dict(**row, mode=mode, reverse=reverse, code=code, created=dest.exists(),
                planned=sorted(p.name for p in paths), outputs=actual, index=meta)


def main():
    results = []
    with tempfile.TemporaryDirectory() as td:
        for shape, sharded in itertools.product(SHAPES, (False, True)):
            root = Path(td) / f"case-{shape}-{sharded}"
            dirs, sources = inputs(root, shape, sharded)
            row = dict(shape=shape, sharded=sharded, inputs=sources)
            modes = ["write","dry"] + ([] if sharded else ["link"])
            if shape in ("models", "formats", "mixed", "same-name"):
                modes += ["cli", "cli-dry"]
            for mode, reverse in itertools.product(modes, (False, True)):
                results.append(run(row,root,dirs,sources,mode,reverse))
    Path(sys.argv[1]).write_text(json.dumps(results,separators=(",", ":"))+"\n",encoding="utf-8")
    print("observations", len(results), "metadata", sum(r["index"] is not None for r in results))


if __name__ == "__main__":
    main()
