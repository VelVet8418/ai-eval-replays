"""Rebuild only the six binary fields used in this independent audit."""
from hashlib import sha1, sha256
import json
from pathlib import Path
import subprocess
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
REV = "3f3a50b15ed3a7362562dd3153bae373dde8f4d5"
FIELDS = ("submission_exists", "valid_submission", "above_median",
          "gold_medal", "silver_medal", "bronze_medal")
SPLIT_HASH = "aa6a4dbfd19fee0536235be78361968603c84f0d4e06d4ed0ddc9bb212023057"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def project(rows, ids):
    table = {}
    for row in rows:
        key = str(row["competition_id"])
        require(key in ids and key not in table, "Unknown or repeated competition")
        bits = tuple(int(bool(row[k])) for k in FIELDS)
        table[key] = bits + (int(any(bits[-3:])),)
    return [table.get(key) for key in ids]


def digest(table):
    return sha256(json.dumps(table, separators=(",", ":")).encode()).hexdigest()


def load(repo=None, projection=None, *, path_order=False):
    """Return scores in manifest order or the aggregator's lexicographic path order."""
    manifest = json.loads((ROOT / "inputs.json").read_bytes())
    if projection:
        data = json.loads(Path(projection).read_bytes())
        ids = sorted(data["split"])
        by_hash = {r["sha256"]: r for r in data["reports"]}
        require(len(by_hash) == len(data["reports"]) == 21, "Expected 21 distinct reports")
    elif repo is None:
        with urlopen(f"https://api.github.com/repos/openai/mle-bench/git/trees/{REV}?recursive=1", timeout=45) as response:
            tree = json.load(response)
        require(not tree["truncated"], "Truncated Git tree")
        paths = {x["sha"]: x["path"] for x in tree["tree"] if x["path"].startswith("runs/")}
        url = f"https://raw.githubusercontent.com/openai/mle-bench/{REV}/experiments/splits/split75.txt"
        with urlopen(url, timeout=45) as response:
            ids = sorted(response.read().decode().split())
    else:
        def git(*args):
            return subprocess.check_output(["git", "-C", str(repo), *args])

        ids = sorted(git("show", REV + ":experiments/splits/split75.txt").decode().split())
        paths = {}
        for item in git("ls-tree", "-r", "-z", REV, "runs").split(b"\0"):
            if item:
                info, path = item.split(b"\t", 1)
                paths[info.split()[-1].decode()] = path.decode()
    require(len(set(ids)) == len(ids) == 75, "Expected 75 unique competitions")
    require(sha256("\n".join(ids).encode()).hexdigest() == SPLIT_HASH, "Split mismatch")
    groups = {}
    order = {}
    for item in manifest:
        group = item["group"]
        h = item["sha256"]
        if projection:
            obj = by_hash[h]
            require(obj["verified_lfs"] is True, "Report has no prior LFS verification")
            rows = obj["rows"]
            if path_order:
                path = obj["path"]
        else:
            path = paths[item["pointer"]]
            url = f"https://media.githubusercontent.com/media/openai/mle-bench/{REV}/{path}"
            with urlopen(url, timeout=60) as response:
                raw = response.read(200000)
            require(sha256(raw).hexdigest() == h, "Report content mismatch")
            ptr = f"version https://git-lfs.github.com/spec/v1\noid sha256:{h}\nsize {len(raw)}\n".encode()
            oid = sha1(b"blob " + str(len(ptr)).encode() + b"\0" + ptr).hexdigest()
            require(oid == item["pointer"], "LFS pointer mismatch")
            rows = json.loads(raw)["competition_reports"]
        table = project(rows, ids)
        require(digest(table) == item["projection"], "Score projection mismatch")
        groups.setdefault(group, []).append(table)
        if path_order:
            order.setdefault(group, []).append(path)
    require(len(groups) == 7 and all(len(g) == 3 for g in groups.values()), "Bad manifest")
    if path_order:
        # Indexed from 1 in each group's original input manifest. This also guards
        # against projections that preserve the scores but silently reorder runs.
        expected = dict(E01="132", E02="321", E03="213", E04="123",
                        E05="123", E06="312", E07="231")
        for key, paths in order.items():
            require(len(set(paths)) == 3, "Duplicate report path")
            indices = sorted(range(3), key=paths.__getitem__)
            require("".join(str(i+1) for i in indices) == expected[key], "Path order mismatch")
            groups[key] = [groups[key][i] for i in indices]
    return groups
