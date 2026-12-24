"""Check how local replays respond to altered evidence. No network or extra packages."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import gzip
import json
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
GROUPS = {
    "checks/gpt-sampling": ("verify",),
    "checks/deepinfer-window": ("verify",),
    "checks/qlib/native": ("verify",),
    "gbench/clock": ("recheck", "audit"),
    "mle/assembly/ranking/reading": ("verify", "plan"),
    "checks/deepep/orders": ("replay", "independent_oracle"),
    "checks/parsers/chart/revision": ("verify",),
    "checks/doctor/metadata": ("verify", "verify_whole"),
    "checks/doctor/metadata/revision": ("verify",),
    "gbench/compat": ("verify",),
    "gemini/receiver": ("replay",),
}


def replace_once(before, after):
    def apply(data):
        if before not in data:
            raise ValueError(f"missing pattern {before!r}")
        return data.replace(before, after, 1)
    return apply


def change_archive(transform):
    def apply(data):
        obj = json.loads(gzip.decompress(data))
        before = json.dumps(obj)
        transform(obj)
        if json.dumps(obj) == before:
            raise ValueError("archive content did not change")
        return gzip.compress(json.dumps(obj, separators=(",", ":")).encode(), mtime=0)
    return apply


def swap_times(doc):
    rows = sorted(doc["2304"]["holdout"], key=lambda r: r["ms"])
    rows[0]["ms"], rows[1]["ms"] = rows[1]["ms"], rows[0]["ms"]


def drop_first_record(data):
    header, _, rest = data.split(b"\n", 2)
    return header + b"\n" + rest


def controls():
    for name in ("results.csv", "routes.csv"):
        yield "checks/gpt-sampling", "verify", name, drop_first_record, "unexpected row count"
    yield ("checks/deepinfer-window", "verify", "results.json",
           replace_once(b'"rejected": 36', b'"rejected": 35'), "unexpected interval or caller counts")
    for patch in ("tests.patch", "fix.patch"):
        yield "checks/qlib/native", "verify", patch, lambda x: x + b"\n", patch + " hunk"
    yield "checks/qlib/native", "verify", "results.json", replace_once(b"23390", b"23391"), "unexpected run"

    clock = "gbench/clock"
    yield clock, "recheck", "stub-clock.patch", lambda x: x + b"\n", "final patch bytes"
    yield clock, "audit", "linux.json", lambda x: x + b" ", "AssertionError: linux.json"
    for transform in (
        lambda d: d["final"]["Windows"]["trace"][0].update(delay_ns=[8000000] * 2400),
        lambda d: d["final"]["Windows"]["paired"][0]["client_ms"][0].__setitem__(0, 99999999),
        lambda d: d["final"]["Windows"]["trace"][1]["metric"].update(p99_itl_per_token_ms=99999999),
        lambda d: d["final"]["Linux"]["paired"][1]["client_ms"].pop(),
    ):
        yield clock, "recheck", "observations.json.gz", change_archive(transform), "observation bytes"

    reader = "mle/assembly/ranking/reading"
    yield reader, "verify", "result.json", replace_once(b'"attempts": 1158', b'"attempts": 1159'), "AssertionError"
    for transform in (lambda d: d["2304"]["holdout"][0].update(output=2305), swap_times):
        yield reader, "verify", "labels.json.gz", change_archive(transform), "label bytes"

    def wrong_reads(data):
        edit = replace_once(b"0,1,0,1,0]", b"0,1,0,1,1]")
        return gzip.compress(edit(gzip.decompress(data)), mtime=0)
    yield "checks/deepep/orders", "replay", "observations.jsonl.gz", wrong_reads, "read counts 0"
    yield "checks/deepep/orders", "replay", "expected.json", replace_once(b"4536", b"4537"), "recorded summary"
    yield ("checks/parsers/chart/revision", "verify", "result.json",
           replace_once(b"849", b"848"), "Result differs from saved replay")

    doctor = "checks/doctor/metadata"
    for replacement in (b"true", b"0"):
        edit = replace_once(b'"doctor_return": false', b'"doctor_return": ' + replacement)
        yield doctor, "verify", "results.json", edit, "records for Linux"
    yield doctor, "verify_whole", "whole.json", replace_once(b"385", b"384"), "whole.json"
    for old, new in [(b'"cli_exit": 0', b'"cli_exit": 1'), (b"15 passed", b"16 passed")]:
        yield doctor + "/revision", "verify", "results.json", replace_once(old, new), "record checksum"

    joint = "gbench/compat"
    yield joint, "verify", "linux.json", replace_once(b"8a5faf45bb", b"0a5faf45bb"), "six orders"
    yield joint, "verify", "windows.json", replace_once(b'"after_fail": 96', b'"after_fail": 95'), "ITL records"
    yield joint, "verify", "sources.json", replace_once(b"3514febd", b"0014febd"), "commit, diff and file manifest"
    for old, new in [(b'"run_return": 0', b'"run_return": false'),
                     (b'"display_requested": true', b'"display_requested": false')]:
        yield "gemini/receiver", "replay", "results.json", replace_once(old, new), "Unexpected control flow"


def run(job):
    folder, script, name, edit, expected = job
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "study"
        source = ROOT / folder
        work.mkdir()
        for item in source.iterdir():
            if item.is_file() and (item.name in ("requirements.txt", "QLIB-LICENSE") or
                                   item.suffix in (".base", ".csv", ".gz", ".json", ".patch", ".py")):
                shutil.copyfile(item, work / item.name)
        if folder == "checks/deepep/orders":
            shutil.copyfile(source.parent / "test_counts.py", work.parent / "test_counts.py")
        if folder == "gbench/compat":
            adjacent = work.parent / "itl"
            adjacent.mkdir()
            for filename in ("replay.py", "linux.json", "windows.json"):
                shutil.copyfile(source.parent / "itl" / filename, adjacent / filename)
        if name:
            path = work / name
            raw = path.read_bytes()
            changed = edit(raw)
            if raw == changed:
                raise ValueError(name + " did not change")
            path.write_bytes(changed)
        cmd = [sys.executable, "-I", "-B", "-S", "-X", "utf8", script + ".py"]
        result = subprocess.run(cmd, cwd=work, capture_output=True, timeout=180)
        detail = result.stderr.decode("utf8", "replace").splitlines()
        if expected is None:
            ok = result.returncode == 0
        else:
            ok = result.returncode == 1 and detail and expected in detail[-1]
        if not ok:
            raise RuntimeError((folder, script, name, expected, result.returncode, detail[-5:]))
    return int(expected is not None)


def main():
    clean = [(folder, script, None, None, None) for folder, scripts in GROUPS.items() for script in scripts]
    changed = list(controls())
    if (len(clean), len(changed)) != (15, 28):
        raise ValueError("test count")
    with ThreadPoolExecutor(max_workers=4) as pool:
        passed = list(pool.map(run, clean))
        rejected = list(pool.map(run, changed))
    print(f"{len(passed)} clean commands passed. {sum(rejected)} altered records rejected across {len(GROUPS)} studies.")


if __name__ == "__main__":
    main()
