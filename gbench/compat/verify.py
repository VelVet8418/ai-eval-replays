"""Offline cross-check for the pinned integration records. No upstream execution."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = "40cbfde81db9009ffd22c18804799c86faefae25"
SOURCE = "da6bf86466932d1d5baea1ae9d84718a6376d1f64366c7edb1fe5824b868d551"
CODE = "8a5faf45bb6f35ee94d9d7c0e6c05b59a444699a0a35da00704b3340f4a0e0b0"
CASES = "96593045ad53a369dafcfef633016970fe1db1deb66d17f27208c19476c26794"
VARIANTS = "b3dbc396362d5af2db287e3bab8a54b11f1cff735691a7b9d69fbc4cbae4f71a"
GRIDS = "ad78d59731354f46950c737bb8b3fa9677a7a889d391e57ce4555ebe881fe5dd"


def check(condition, label):
    if not condition:
        raise ValueError(label)


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def verify_host(data, host, itl, src):
    check(set(data) == {"host", "pair", "triple", "orders", "variants", "histograms"}
          and data["host"] == host, "platform")
    cases = data["triple"]["cases"]
    core = [row for row in cases if row[0] != "test_perf_stubs"]
    check(data["pair"]["cases"] == core and len(core) == 48, "retained cases")
    check(len(cases) == 50 and len(set(map(tuple, cases))) == 50, "case identities")
    pytest = "9.2.0" if host == "Windows" else "8.2.1"
    for key in ("pair", "triple"):
        run = data[key]
        check(set(run) == {"packages", "by_file", "exit", "cases"} and run["exit"] == 0, "exit")
        check(run["packages"] == f"3.12.4 {pytest} 2.5.5 3.14.5", "package versions")
        counts = Counter(f for f, name, status in run["cases"] if status == "passed")
        expected = dict(test_perf_method=33, test_scaffold_runner_inputs=4, test_specdec_runner=11)
        if key == "triple":
            expected["test_perf_stubs"] = 2
        check(counts == expected and run["by_file"] == {f: {"passed": n} for f, n in counts.items()},
              "per-file counts")
    check(digest(cases) == CASES, "complete case names and outcomes")
    check(data["orders"] == {"+".join(x): CODE for x in permutations(src["prs"])}, "six orders")
    v = data["variants"]
    check(v["triple"] == v["pair"] and v["pair"]["stress"] == v["165"]["stress"]
          == dict(v["base"]["stress"], itl_metric=4), "ITL method")
    check(v["base"]["stress"] == v["168"]["stress"] and v["base"]["stress"]["itl_metric"] == 3,
          "stress control")
    check(v["pair"]["specdec"] == v["168"]["specdec"] == dict(specdec_payload=2, tpot_metric=2)
          and all(t["serving"] == v["base"]["serving"] for t in v.values()), "SpecDec and serving")
    check(digest(v) == VARIANTS, "full component maps")
    check((itl["os"], itl["python"], itl["revision"], itl["seed"], itl["repeats"]) ==
          (host, "3.12.4", BASE, src["seed"], 2), "adjacent ITL provenance")
    common = {k: itl[k] for k in ("groups", "rows_sha256", "unique_pairs")}
    grids = data["histograms"]
    check(grids == {s: common for s in ("base->165", "168->pair", "168->triple")}, "ITL records")
    groups = common["groups"]
    check(sum(g["pairs"] for g in groups.values()) == common["unique_pairs"] == 1056, "pairs")
    for name, g in groups.items():
        check(g["decisions"] == g["pairs"] * 18 ==
              sum(g[k] for k in ("after_fail", "after_pass", "after_inconclusive")), name)
    check(digest(grids) == GRIDS, "full groups and decision digest")
    return [v, grids, data["orders"], core, cases]


def main(itl_dir):
    src = load(ROOT / "sources.json")
    check(src["base"] == BASE and digest(src) == SOURCE, "commit, diff and file manifest")
    replay = (itl_dir / "replay.py").read_bytes().replace(b"\r\n", b"\n")
    check(sha256(replay).hexdigest() == src["replay_sha256"], "adjacent experiment")
    records = []
    for host in ("Windows", "Linux"):
        name = host.lower() + ".json"
        records.append(verify_host(load(ROOT / name), host, load(itl_dir / name), src))
    check(records[0] == records[1], "cross-host mismatch")
    print("gbench compat OK: 48/48 and 50/50 on each host, 6 code orders, 1056 pairs, 19008 decisions")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--itl-dir", type=Path, default=ROOT.parent / "itl")
    main(parser.parse_args().itl_dir)
