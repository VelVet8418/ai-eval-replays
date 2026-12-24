"""Copy verified SDK inputs into a new directory. Downloads and tests require explicit flags."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import urllib.request
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from verify import COLUMNS, COMMITS, NOW, SECOND, TREES, check, inputs, validate  # noqa: E402


def collect(label, local, manifest):
    expected = manifest["files"][label]
    if local is None:
        pin = COMMITS[label]
        url = "https://codeload.github.com/anthropics/claude-agent-sdk-python/zip/" + pin
        with urllib.request.urlopen(url, timeout=60) as response:
            raw = response.read(16_000_001)
        check(len(raw) <= 16_000_000, "Unexpected archive size")
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            check(archive.comment == pin.encode(), "Archive commit mismatch")
            paths = archive.namelist()
            check(len(paths) == len(set(paths)), "Repeated member in SDK archive")
            data = {name: archive.read("claude-agent-sdk-python-" + pin + "/" + name) for name in expected}
    else:
        data = {name: (local / label / name).read_bytes() for name in expected}
    for name, body in data.items():
        check(hashlib.sha256(body).hexdigest() == expected[name], f"SHA-256 mismatch for {label}/{name}")
    return data


def prepare(dest, local):
    manifest = inputs()
    sources = {name: collect(name, local, manifest) for name in COMMITS}
    overlay = dict(sources["main"])
    for change in manifest["changes"]:
        name = change["filename"]
        old, new = sources["base"][name], sources["head"][name]
        check(overlay[name] == old, "Target already changed on main")
        check(len(new.splitlines()) - len(old.splitlines()) == change["additions"] - change["deletions"],
              "Line delta changed")
        oid = hashlib.sha1(b"blob " + str(len(new)).encode() + b"\0" + new).hexdigest()
        check(oid == change["sha"], "PR Git blob mismatch")
        overlay[name] = new
    sources["combined"] = overlay
    for key, files in sources.items():
        for name, body in files.items():
            check(hashlib.sha256(body).hexdigest() == manifest["files"][key][name], "Invalid SDK input")
            path = dest / key / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as f:
                f.write(body)
    print("Verified 32 files at each of 3 commits, 3 Git blobs and the 32-file overlay.", flush=True)


def run_tree(dest, tree):
    records = {}
    for mode in ("native", "new", "suite"):
        work = dest / "runs" / tree / mode
        work.mkdir(parents=True)
        env = os.environ.copy()
        for name in ("home", "tmp", "cache"):
            (work / name).mkdir()
        env.update(HOME=str(work / "home"), USERPROFILE=str(work / "home"),
                   TMPDIR=str(work / "tmp"), TMP=str(work / "tmp"), TEMP=str(work / "tmp"),
                   XDG_CACHE_HOME=str(work / "cache"), PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
        for name in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS"):
            env.pop(name, None)
        cmd = [sys.executable, "-I", "-B", "-X", "utf8", str(HERE / "exercise.py"), str(dest), tree, mode]
        with (work / "log.txt").open("xb") as stream:
            proc = subprocess.run(cmd, cwd=work, env=env, stdout=stream, stderr=subprocess.STDOUT, timeout=600)
        check(proc.returncode == 0, f"Check runs/{tree}/{mode}/log.txt")
        records[mode] = json.loads((work / "record.json").read_bytes())
    new = records["new"]
    deps = new.pop("dependencies")
    check(deps == records["suite"].pop("dependencies"), "Test environment changed")
    return {"rows": records["native"], "new": new, "suite": records["suite"]}, deps


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="New directory outside this replay directory")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--fetch", action="store_true", help="Download the three pinned SDK archives")
    group.add_argument("--inputs", type=Path, help="Existing base/, head/ and main/ source directories")
    parser.add_argument("--run", action="store_true", help="Execute SDK code and tests with installed dependencies")
    parser.add_argument("--jobs", type=int, choices=range(1, 5), default=1, help="Concurrent source trees")
    args = parser.parse_args()
    dest = args.destination.resolve()
    if dest == HERE or HERE in dest.parents:
        parser.error("Choose a directory outside the replay directory")
    if args.destination.exists() or args.destination.is_symlink():
        parser.error("Destination already exists. Choose a new directory.")
    try:
        dest.mkdir()
        prepare(dest, args.inputs)
        if not args.run:
            return
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            rows = list(pool.map(lambda t: run_tree(dest, t), TREES))
        records = {t: pair[0] for t, pair in zip(TREES, rows)}
        check(all(pair[1] == rows[0][1] for pair in rows), "Dependency versions changed")
        changed, prior = validate(records)
        host = {"python": platform.python_version(), "dependencies": rows[0][1], "records": records}
        result = {"columns": COLUMNS, "clock_ms": NOW, "second": SECOND, "hosts": {platform.system(): host}}
        with (dest / "observed.json").open("x", encoding="utf8", newline="\n") as f:
            json.dump(result, f, indent=2)
            f.write("\n")
        print(f"{len(changed)} native exceptions handled, {len(prior)} existing local fallbacks. "
              "Targeted 1/3 -> 3/3, suites 185/185 and 188/188. See observed.json.")
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired, zipfile.BadZipFile) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
