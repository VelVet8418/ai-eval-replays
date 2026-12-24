"""Optional check of six source files at each of three public revisions."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch import get, blob, require, REPO, HERE, PAIRS

METHOD = "gbench/analysis/perf_method.py"
INPUTS = "tests/test_scaffold_runner_inputs.py"
STUBS = "tests/test_perf_stubs.py"
PERF = "tests/test_perf_method.py"
STRESS = "tests/test_stress.py"
FILES = (METHOD, "gbench/runners/stress.py", PERF, STRESS, INPUTS, STUBS)
A, B = (PAIRS[k][1] for k in (165, 173))
C = "8d4657fc9563bcdb2113f7fd8a6a450f21f0b2c6"


def read(pair):
    rev, path = pair
    raw = get(f"https://raw.githubusercontent.com/{REPO}/{rev}/{path}")
    return dict(**blob(raw), sha256=hashlib.sha256(raw).hexdigest())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--online", required=True, action="store_true")
    p.parse_args()
    evidence = json.loads((HERE / "sources.json").read_bytes())
    cmp_url = f"https://api.github.com/repos/{REPO}/compare/{B}...{C}"
    graph = json.loads(get(cmp_url))
    require(graph["behind_by"] == 0 and graph["ahead_by"] == 3 and
            [e["sha"] for e in graph["commits"]] == evidence["commits"], "ancestry")
    tasks = [(rev, path) for rev in (A, B, C) for path in FILES]
    results = {rev: {} for rev in (A, B, C)}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for (rev, path), file in zip(tasks, pool.map(read, tasks)):
            require(file["oid"] == evidence["revisions"][rev]["blobs"][path], "file at " + rev)
            results[rev][path] = file
    sealed = HERE / "files.json"
    if sealed.exists():
        require(json.loads(sealed.read_bytes()) == results, "file digests")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
