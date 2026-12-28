"""Verify the fixed gbench signal test results and the separate integration runs."""

from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
EARLIER = HERE.parent / "v080"
PINS = {
    "results.json": "098ec234b272bfb923f942fa13d22c43b5bd2106857b6554bc0ae2dd94a3d97e",
    "integration.json": "5d68b5e05f476190c5bcf03782469b8e8a72848184ffe399f738a7f3e6858d76",
    "sigterm-handling.patch": "fc8098e5b194bdc5e997db03f680f398fc83da20283057bd106fe13f561ac7f8",
}
BASE = "2bbf4a36407b374f7ba1f4cb78e0c8f1129536ee"
HOSTS = ("Windows", "Linux")
GATES = ("golden", "identifiers", "ruff-scope", "ruff-test", "ruff-undefined")
PATTERNS = {
    "focus": {"PPPP": 206, "-P-P": 7, "FFFF": 3, "FPPP": 3, "--PP": 1},
    "regression": {"PPPP": 328, "FFPP": 11, "SSPP": 1},
    "extended": {"PPPP": 442, "FFFF": 13, "FFPP": 9, "FPPP": 3, "-P-P": 2},
    "policy": {"PPPP": 29},
}


def check(condition, label):
    if not condition:
        raise ValueError(label)


def digest(data):
    return sha256(
        json.dumps(
            data, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def load(name):
    data = (HERE / name).read_bytes()
    check(sha256(data).hexdigest() == PINS[name], name)
    return json.loads(data)


def signal_checks(info):
    check(info["base"] == BASE and info["sha256"] == PINS["sigterm-handling.patch"], "source")
    check(digest(info["gates"]) == digest(dict.fromkeys(GATES, 0)), "gates")
    check(set(info["hosts"]) == set(HOSTS), "hosts")
    patch = (HERE / "sigterm-handling.patch").read_bytes()
    check(sha256(patch).hexdigest() == info["sha256"], "patch checksum")
    changed = re.findall(r"^\+\+\+ b/(tests/\S+\.py)$", patch.decode(), re.MULTILINE)
    ids = info["targets"]
    check(len(changed) == 4 and {k.split("::")[0] for k in ids} == set(changed), "test files")
    check(
        len(ids) == len(set(ids)) == 7 and patch.count(b"signal.raise_signal(signal.SIGTERM)") == 7,
        "seven cases",
    )
    check(patch.count(b"os.kill(os.getpid(), signal.SIGTERM)") == 7, "old calls")
    for host, d in info["hosts"].items():
        win = host == "Windows"
        check(
            d["versions"]
            == {
                "python": "3.12.4",
                "pytest": "9.2.0" if win else "8.4.2",
                "pytest_asyncio": "1.5.0" if win else "1.4.0",
            },
            "runtime",
        )
        check(d["original_isolated_exits"] == ([15] * 7 if win else None), "original exits")
        before, after = d["before"], d["after"]
        check(len(after) == 123 and set(ids).issubset(after), "file coverage")
        check(all(after[t] == "passed" for t in ids), "signal results")
        check(
            before == ({k: v for k, v in after.items() if k not in ids} if win else after),
            "shared tests",
        )
        counts = {"passed": 115, "failed": 7, "skipped": 1} if win else {"passed": 120, "failed": 3}
        check(Counter(after.values()) == counts, "non-passing tests")
        check(len(d["policy"]) == 29 and set(d["policy"].values()) == {"passed"}, "policy")
        check(len(d["rounds"]) == 10, "number of runs")
        for i, row in enumerate(d["rounds"]):
            order = [(i + j) % 7 for j in range(7)]
            if i % 2:
                order.reverse()
            check(digest(row) == digest([[j, "passed"] for j in order]), "ordered trial")
    w, l = [info["hosts"][host] for host in HOSTS]
    check(w["policy"] == l["policy"] and w["after"].keys() == l["after"].keys(), "shared IDs")
    check(
        all(w["after"][k] == "failed" for k, v in l["after"].items() if v == "failed"), "common failures"
    )


def integration_checks(info, data):
    check(data["base"] == BASE, "integration base")
    check(
        set(data["patches"]) == {"source-index.patch", "missing-traces.patch", "mount-paths.patch"},
        "other changes",
    )
    for file, h in data["patches"].items():
        check(sha256((EARLIER / file).read_bytes()).hexdigest() == h, file)
    names = {
        side + "-" + case
        for side in ("before", "after")
        for case in ("trace.json", "sources.json", "edge.json.gz")
    }
    check(set(data["observations"]) == names, "saved probes")
    for file, receipt in data["observations"].items():
        raw = (EARLIER / "evidence" / file).read_bytes()
        expected = digest(json.loads(gzip.decompress(raw) if file.endswith(".gz") else raw))
        check(receipt == dict.fromkeys(HOSTS, expected), "prior evidence " + file)
    sets = data["sets"]
    check(set(sets) == set(PATTERNS), "suite names")
    for label, expected in PATTERNS.items():
        files, rows = sets[label]["files"], sets[label]["outcomes"]
        check(Counter(rows.values()) == expected, label)
        check(
            len(files) == len(set(files)) and set(files) == {k.split("::")[0] for k in rows},
            "file coverage",
        )
        check(all(f.startswith("tests/test_") and f.endswith(".py") for f in files), "test paths")
    focus = sets["focus"]["outcomes"]
    shared = set(focus) & set(sets["extended"]["outcomes"])
    check(shared and all(focus[t] == sets["extended"]["outcomes"][t] for t in shared), "overlap")
    target = info["targets"][0]
    check(focus.get(target) == "--PP", "Windows exclusion")
    check(set(data["combined"]) == set(HOSTS), "integration hosts")
    for i, host in enumerate(HOSTS):
        rec = info["hosts"][host]
        check(set(rec["policy"]) == set(sets["policy"]["outcomes"]), "policy IDs")
        full = {k: {"P": "passed", "F": "failed"}[v[2 * i + 1]] for k, v in focus.items() if k != target}
        full[target] = "passed"
        check(Counter(full.values()) == {"passed": 217, "failed": 3}, "full selection")
        check(data["combined"][host] == {"focus": digest(full), "files": digest(rec["after"])}, host)


if __name__ == "__main__":
    info = load("results.json")
    signal_checks(info)
    integration_checks(info, load("integration.json"))
    print("gbench       7 signal tests x 10 orders on each host. 123 outcomes per host.")
    print("             Four patches together. 217 passed and 3 pre-existing failures on both hosts.")
