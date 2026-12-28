"""Replay the pinned DeepInfer rule scorer with fixed generated text."""

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from cases import controls, groups, recompute

BENCH = "eval/aime/bench.py"
VARIANTS = ("base", "proposal", "control")


def download(url, limit):
    """Retry a transient transport failure. The caller checks pinned bytes separately."""
    from http.client import IncompleteRead
    from time import sleep
    from urllib.error import HTTPError

    for attempt in range(4):
        try:
            with urlopen(url, timeout=65) as response:
                return response.read(limit)
        except HTTPError as exc:
            if attempt == 3 or exc.code not in {408, 429, 500, 502, 503, 504}:
                raise
        except (OSError, IncompleteRead):
            if attempt == 3:
                raise
        sleep(2**attempt)
    raise RuntimeError("unreachable")


def check(cond, why):
    if not cond:
        raise ValueError(why)


def read_inputs(folder):
    meta = json.loads((HERE / "inputs.json").read_bytes())
    result = {}
    for key, spec in meta.items():
        for name, sha in spec["files"].items():
            if folder:
                raw = (folder / spec["local"] / name).read_bytes()
            else:
                url = f"https://raw.githubusercontent.com/{spec['repo']}/{spec['commit']}/{name}"
                raw = download(url, 1000000)
            check(hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest() == sha, name)
            result[key, name] = raw
    return result


def materialize(source, work, variant):
    for (label, path), raw in source.items():
        if label == "proposal" and variant == "base":
            continue
        if label == "base" and path == BENCH and variant != "base":
            continue
        if path == BENCH and variant == "control":
            # A deliberately narrow policy check, independent of the submitted change.
            # Once a full grouped value ends the tail, do not backtrack to a draft.
            tag = b"    nums = _NUMBER_RE.findall(answer_text, start)"
            check(raw.count(tag) == 1, "expected tail search")
            guard = (
                r'    if re.search(r"(?<![\w.])[-+]?\d{1,3}(?:(?:,|\{,\}|\\,)\d{3})+[.!?]?\s*\Z", answer_text[start:]):'
                '\n        return None, "none"\n'
            )
            raw = raw.replace(tag, guard.encode() + tag)
        check(work in (work / path).resolve().parents, path)
        (work / path).parent.mkdir(parents=True, exist_ok=True)
        (work / path).write_bytes(raw)


def write_rows(file, rows):
    file.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf8", newline="\n"
    )


def run_cli(work, name, rows):
    path = work / name
    path.mkdir()
    tasks, raw = {}, []
    seen = Counter()
    for task, gold, text in rows:
        item = dict(task_id=task, question=f"Return the integer {gold}.", answer=gold)
        check(tasks.setdefault(task, item) == item, task)
        raw.append(dict(task_id=task, sample_idx=seen[task], finish_reason="stop", raw_text=text))
        seen[task] += 1
    write_rows(path / "data.jsonl", tasks.values())
    # Read back ranks with different ordering to catch reliance on row position.
    for rank in (0, 1):
        write_rows(path / f"raw_rank{rank:03}.jsonl", reversed(raw[rank::2]))
    meta = {"bench": "aime", "n_sample": max(seen.values())}
    (path / "meta.json").write_text(json.dumps(meta), encoding="utf8")
    cmd = [
        sys.executable,
        "-I",
        "-B",
        "-S",
        "-X",
        "utf8",
        "eval/score.py",
        "--out-dir",
        str(path),
        "--data-file",
        str(path / "data.jsonl"),
        "--judge",
        "rule",
    ]
    env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "COMSPEC") if k in os.environ}
    for key in ("HOME", "USERPROFILE", "TMP", "TEMP", "TMPDIR"):
        env[key] = str(work)
    cp = subprocess.run(cmd, cwd=work, env=env, capture_output=True, timeout=120)
    if cp.returncode:
        raise RuntimeError(cp.stderr.decode("utf8", "replace")[-1200:])
    meta = json.loads((path / "summary.json").read_bytes())
    lines = (path / "scored.jsonl").read_text("utf8").splitlines()
    graded = {}
    for line in lines:
        row = json.loads(line)
        key = (row["task_id"], row["sample_idx"])
        check(key not in graded, "duplicate grade")
        graded[key] = row
    check(len(lines) == len(rows) == meta["num_rollouts"] == meta["expected_rollouts"], "row count")
    check(len(tasks) == meta["num_tasks"] == meta["expected_tasks"], "task count")
    check(meta["coverage_complete"] is True and meta["ragged_samples"] is False, "coverage")
    check(meta["judge"] == "rule" and meta["judge_model"] is None, "rule only")
    check(meta["finish_reasons"] == {"stop": len(rows)}, "completion")
    outcomes = []
    for item in raw:
        row = graded[item["task_id"], item["sample_idx"]]
        check(all(row[k] == v for k, v in item.items()), "wrong saved text or ID")
        check(row["gold"] == tasks[item["task_id"]]["answer"], "gold mismatch")
        check(type(row["correct"]) is bool and row["correct"] is row["rule_correct"], "rule credit")
        outcomes.append([row["pred"], row["extract_source"], row["correct"]])
    oracle = recompute(rows, outcomes)
    check(all(meta[k] == v for k, v in oracle.items()), "Pass@k mismatch")
    check(meta["score"] == oracle["Pass@1"], "score mismatch")
    check(Counter(row[1] for row in outcomes) == meta["extract_sources"], "extraction counts")
    return {
        "grades": outcomes,
        "metrics": oracle,
        "tasks": len(tasks),
        "sources": meta["extract_sources"],
        "coverage": meta["coverage_complete"],
    }


def replay(source):
    data = {}
    for variant in VARIANTS:
        with tempfile.TemporaryDirectory(prefix="tail-") as tmp:
            work = Path(tmp).resolve()
            materialize(source, work, variant)
            data[variant] = {}
            for name, rows in [*groups(), ("controls", controls())]:
                result = run_cli(work, name, rows)
                print(variant, name, len(rows), result["metrics"], flush=True)
                data[variant][name] = result
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    how = parser.add_mutually_exclusive_group(required=True)
    how.add_argument("--sources", type=Path)
    how.add_argument("--fetch", action="store_true", help="read the pinned files from GitHub")
    parser.add_argument("--out", type=Path, help="write an independent result to a new file")
    args = parser.parse_args()
    got = replay(read_inputs(args.sources))
    if args.out:
        with args.out.open("x", encoding="utf8", newline="\n") as stream:
            stream.write(json.dumps(got, sort_keys=True, separators=(",", ":")) + "\n")
    else:
        check(got == json.loads((HERE / "observed.json").read_bytes()), "saved observations")
        print("All saved grades, sources and metrics matched.")


if __name__ == "__main__":
    main()
