"""Recreate the five-report projection from fixed public objects, then run two pinned aggregators."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha1, sha256
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
LIB = runpy.run_path(str(HERE.parent / "native_reports.py"))
AUDIT = runpy.run_path(str(HERE / "verify.py"))
require = AUDIT["check"]
RAW = "https://raw.githubusercontent.com/openai/mle-bench/"
MEDIA = "https://media.githubusercontent.com/media/openai/mle-bench/"
TREE = "https://api.github.com/repos/openai/mle-bench/git/trees/"
INDEX = "runs/run_group_experiments.csv"
SPLIT = "experiments/splits/split75.txt"
SCRIPT = "experiments/aggregate_grading_reports.py"


def once(url, size):
    req = Request(url, headers={"User-Agent": "MLE-Bench-aggregation-replay"})
    with urlopen(req, timeout=90) as response:
        require(response.status == 200 and urlsplit(response.geturl()).hostname == urlsplit(url).hostname,
                "public URL")
        raw = response.read(size + 1)
    require(len(raw) <= size, "unexpected file length")
    return raw


def get(url, size=2_000_000):
    for i in range(4):
        try:
            return once(url, size)
        except HTTPError as exc:
            if exc.code not in (408, 429, 500, 502, 503, 504) or i == 3:
                raise
        except (TimeoutError, ConnectionError, URLError):
            if i == 3:
                raise
        sleep(2 ** i)


def get_tree(rev, repo):
    if repo:
        contents = subprocess.check_output(["git", "-C", str(repo), "ls-tree", "-r", "-z", rev])
        return {p.decode(): s.split()[2].decode() for part in contents.split(b"\0") if part
                for s, p in [part.split(b"\t", 1)]}
    data = json.loads(get(TREE + rev + "?recursive=1"))
    require(not data["truncated"], "git tree")
    return {r["path"]: r["sha"] for r in data["tree"] if r["type"] == "blob"}


def blob(data):
    return sha1(b"blob %d\0" % len(data) + data).hexdigest()


def lfs(rev, path, pin, pointer):
    data = get(MEDIA + rev + "/" + quote(path), 500_000)
    require(sha256(data).hexdigest() == pin, "LFS bytes")
    ptr = f"version https://git-lfs.github.com/spec/v1\noid sha256:{pin}\nsize {len(data)}\n".encode()
    require(blob(ptr) == pointer, "LFS pointer")
    return data


def fetch(directory, repo):
    pins = json.loads((HERE / "inputs.json").read_bytes())
    current, prior = pins["git"], pins["mapping_revision"]
    now, old = get_tree(current, repo), get_tree(prior, repo)
    require(old[INDEX] == pins["mapping_pointer"] and now[INDEX] == pins["conflict_pointer"], "index objects")
    mapping = lfs(prior, INDEX, pins["mapping_sha256"], old[INDEX])
    conflict = lfs(current, INDEX, pins["conflict_sha256"], now[INDEX])
    require(b"<<<<<<<" in conflict and b">>>>>>>" in conflict, "issue 168")
    groups = sorted(r["run_group"] for r in csv.DictReader(mapping.decode().splitlines())
                    if r["experiment_id"] == "models-o1-preview-aide")
    require(len(set(groups)) == len(groups) == 5, "five run groups")
    paths = []
    for group in groups:
        [path] = [p for p in now if p.startswith("runs/" + group + "/") and p.endswith("grading_report.json")]
        require(old[path] == now[path], "unchanged report")
        paths.append(path)
    require(paths == sorted(paths), "group order")
    split = get(RAW + current + "/" + SPLIT)
    require(old[SPLIT] == now[SPLIT] == blob(split) and sha256(split).hexdigest() == pins["split"], "split")
    (directory / "split75.txt").write_bytes(split)

    def project(task):
        label, path, item = task
        require(now[path] == item["pointer"], "path assignment")
        raw = lfs(current, path, item["sha256"], item["pointer"])
        require(len(raw) == item["bytes"], "report size")
        keys = ("competition_id", *LIB["FIELDS"])
        rows = [{k: r[k] for k in keys} for r in json.loads(raw)["competition_reports"]]
        data = (json.dumps({"competition_reports": rows}, separators=(",", ":")) + "\n").encode()
        require(sha256(data).hexdigest() == item["projection"], "seven-field projection")
        (directory / (label + ".json")).write_bytes(data)

    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(project, zip("ABCDE", paths, pins["reports"], strict=True)))
    for name, (rev, pin) in zip(("base.py", "head.py"), LIB["PINS"].items(), strict=True):
        code = get(RAW + rev + "/" + SCRIPT, 200_000)
        require(sha256(code).hexdigest() == pin, "script " + name)
        (directory / name).write_bytes(code)


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--fetch", action="store_true", help="read the pinned upstream sources and grading reports")
    group.add_argument("--prepared", type=Path, help="supply A.json through E.json, split75.txt, base.py and head.py")
    parser.add_argument("--repo", type=Path, help="read the Git trees locally with --fetch")
    parser.add_argument("--site", type=Path, action="append", default=[], help="trusted dependency directory")
    opts = parser.parse_args()
    if opts.repo and not opts.fetch:
        parser.error("--repo requires --fetch")
    AUDIT["verify"](AUDIT["read"]())
    with tempfile.TemporaryDirectory() as work:
        temp = Path(work).resolve()
        directory = opts.prepared.resolve() if opts.prepared else temp
        if opts.fetch:
            fetch(temp, opts.repo)
        clean = {k: os.environ[k] for k in ("SystemRoot", "PATH", "WINDIR", "COMSPEC") if k in os.environ}
        for name in ("HOME", "TEMP", "TMP", "TMPDIR", "USERPROFILE", "LOCALAPPDATA", "APPDATA", "XDG_CACHE_HOME"):
            clean[name] = str(temp)
        clean.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
        args = [sys.executable, "-I", "-B", "-X", "utf8", HERE / "probe.py", directory,
                directory / "split75.txt", directory / "base.py", directory / "head.py", temp / "result.json"]
        subprocess.run([*args, *(p.resolve() for p in opts.site)], env=clean, cwd=temp, check=True, timeout=600)
        require((temp / "result.json").read_bytes() == (HERE / "observations.json").read_bytes(), "saved totals")
        print("Matched the complete aggregate record.")


if __name__ == "__main__":
    run()
