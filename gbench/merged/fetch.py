"""Optional live check against public commit URLs. No credentials or checkout required."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import time
import urllib.request

HERE = Path(__file__).resolve().parent
REPO = "google-deepmind/gbench"
BASE = "https://github.com/" + REPO
PAIRS = {
    142: ("af1aa69a4a807e54cf14f7649c683c286c60ac41", "e235c2c480257d83eafb92facbb4db668044b9b0",
          ["tests/test_scaffold_runner_inputs.py"]),
    165: ("10fdd7348baa4cc648e8720a1eb63321ab230172", "b34e567e0cec461a46f2139594c7089b3dd08f31",
          ["gbench/analysis/perf_method.py", "tests/test_perf_method.py"]),
    173: ("7cafc97ac2c93eba19866105168a07b0725ef96e", "dcfbbc329e24d92ca7099812cf21c8e2f7ffe36e",
          ["tests/test_perf_stubs.py"]),
}


def require(ok, key):
    if not ok:
        raise ValueError(key)


def blob(b):
    return dict(size=len(b), oid=hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest())


def get(url):
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "ai-eval-replays-merge-check"})
            with urllib.request.urlopen(req, timeout=30) as response:
                data = response.read(1000001)
                require(response.status == 200 and len(data) <= 1000000, "public response")
                return data
        except OSError:
            if attempt == 3:
                raise
            time.sleep(2 + attempt)


def live(row):
    number = row["number"]
    head, merge, paths = PAIRS[number]
    root = "https://api.github.com/repos/" + REPO
    pr = json.loads(get(f"{root}/pulls/{number}"))
    require(pr["merged"] and pr["merge_commit_sha"] == merge and pr["head"]["sha"] == head,
            "GitHub merge")
    require(pr["merged_at"] == row["merged_at"] and pr["user"]["login"] == row["author"],
            "GitHub attribution")
    commit = json.loads(get(f"{root}/commits/{merge}"))
    require(commit["sha"] == merge and commit["author"]["login"] == row["author"], "commit author")
    require(sorted(f["filename"] for f in commit["files"]) == paths and commit["stats"] == row["stats"],
            "commit paths")
    require([p["sha"] for p in commit["parents"]] == row["parents"], "commit parent")
    results = []
    for path in paths:
        a, b = (get(f"https://raw.githubusercontent.com/{REPO}/{ref}/{path}") for ref in (head, merge))
        require(a == b and blob(a) == row["head"][path] == row["merged"][path], "file contents")
        results.append(dict(path=path, bytes=len(a), sha256=hashlib.sha256(a).hexdigest()))
    return dict(pr=number, files=results)


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--online", action="store_true", required=True,
                      help="read the three PRs, three merge commits and eight files from GitHub")
    args.parse_args()
    records = json.loads((HERE / "receipts.json").read_bytes())["entries"]
    require([r["number"] for r in records] == list(PAIRS), "complete PR list")
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(live, records))
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
