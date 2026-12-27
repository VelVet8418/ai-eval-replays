"""Check the two accepted changes using only the repository and Python 3.11+."""
from collections import Counter
import hashlib
import itertools
import json
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent
DEC25 = HERE.parents[1] / "checks" / "dec25"
HOSTS = {"Windows": ("9.2.0", "1.5.0"), "Linux": ("8.4.2", "1.4.0")}
COUNTS = {
    "before218-paths": 15, "merge218-paths": 15,
    "before217-merge": 21, "merge217-paths": 15, "merge217-merge": 25,
    "main-paths": 15, "main-merge": 25, "main-earlier": 236,
}
FAILED = {
    "test_the_simulator_is_sent_1024_plus_the_allowance_and_counts_a_cut_reply",
    "test_an_empty_reply_at_the_limit_asks_the_next_model_and_an_outage_is_marked",
    "test_the_server_patch_records_every_call_and_the_stage_a_failure_happened_in",
    "test_toolbench_simulator_patch_cascades_with_upstreams_request",
}
PINS = {
    "merges": "8d09ac3da42498bcb024ad84637dce1fdc18840e853743f0efb2b9f6fa89a51e",
    "revisions": "8465f2973ea231d0d199e863e339b420769c4b76608f305f7c8679ce1cd9f176",
    "drivers": "29bcfe5e00ff58a81297b8d2e2aeca495d38b290559623c15ef338ba249d8024",
}
SAMPLES = {
    "matrix-before.json": "9a96c44004534ab0f17712647d0d0a109c0326790c41bbc862d7d0a450648214",
    "before.json": "4a3ebcca4c937adf2070f449966ec7876fb0fb14597e18ec85cb25a4b8c9d0c4",
    "matrix-after.json": "8ecee047e1519775cf07568f566a0e316ac9c209129bbb4d383275c45767f824",
    "after.json": "ef23824c44db6d161ea5c3298e077eac93d3393622f0c4d1392da9fc6cbc0bb9",
}
SELECTION = "5757864624eca3b9cc65608a31e90fb577f558e210731bc8dfbda6614f2ed2bb"


def check(condition, message):
    if not condition:
        raise ValueError(message)


def digest(value):
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    return hashlib.sha256(data.encode("ascii")).hexdigest()


def read(path):
    def unique(pairs):
        result = dict(pairs)
        check(len(result) == len(pairs), "duplicate JSON key")
        return result
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def metadata(doc):
    check(doc["repo"] == "google-deepmind/gbench", "project")
    check(doc["checked"] == "2026-12-26T18:46:20+08:00", "metadata capture")
    origin = "https://github.com/" + doc["repo"]
    files = set()
    later_changes = set()
    for n in ["217", "218"]:
        pr = doc["merges"][n]
        check(pr["pr"] == origin + "/pull/" + n and pr["author"] == "VelVet8418", "PR identity")
        check(pr["merged_by"] == "lucianommartins" and len(pr["approved"]) == 1, "review")
        for prefix, field in [("before", "parent"), ("merge", "merge")]:
            check(doc["revisions"][prefix + n]["commit"] == pr[field], "revision mapping")
        for name, ids in pr["files"].items():
            check(ids["parent"] != ids["merge"] == ids["head"], "accepted file " + name)
            files.add(name)
            if ids["later"] != ids["merge"]:
                later_changes.add(name)
        runs = {run["name"]: run for run in pr["workflows"]}
        check(len(runs) == len(pr["workflows"]) == 6, "workflow count")
        check(all(run["conclusion"] == "success" for run in runs.values()), "workflow outcome")
        jobs = pr["unit_jobs"]
        check(set(jobs) == {"pytest (3.11)", "pytest (3.12)", "pytest-macos", "pytest-windows",
                            "fast-checks", "unit-tests", "web-frontend"}, "job names")
        for job in jobs.values():
            check(job["conclusion"] == "success" and
                  re.fullmatch(re.escape(runs["Unit Tests"]["url"]) + r"/job/[0-9]+", job["url"]),
                  "unit workflow job")
    check(len(files) == 5 and later_changes == {"gbench/merge.py",
          "tests/test_mcp_bench_toolbench_credentials_and_judge.py"}, "later file changes")
    for key, expected in PINS.items():
        check(digest(doc[key]) == expected, key + " metadata")
    for name, expected in doc["drivers"].items():
        b = (DEC25 / "replay" / "gbench" / name).read_bytes().replace(b"\r\n", b"\n")
        check(hashlib.sha256(b).hexdigest() == expected, name + " replay script")


def selected(runs, host):
    check(runs.keys() == COUNTS.keys(), "run coverage")
    versions = dict(zip(("pytest", "pytest_asyncio"), HOSTS[host]))
    versions["python"] = "3.12.4"
    for key, size in COUNTS.items():
        row = runs[key]
        check(row["versions"] == versions and not row["skips"], "versions or skips " + key)
        check(len(row["cases"]) == size, "test count " + key)
        expected = FAILED if host == "Windows" and key == "before218-paths" else set()
        observed = {node.split("::")[-1] for node, state in row["cases"].items() if state == "failed"}
        check(observed == expected and row["exit"] == int(bool(expected)), "expected failures " + key)
        check(Counter(row["cases"].values()) == Counter(passed=size - len(expected), failed=len(expected)),
              "test outcomes " + key)
    ids = lambda key: set(runs[key]["cases"])
    check(all(ids(k) == ids("main-paths") for k in COUNTS if k.endswith("-paths")), "fixture selection")
    added = {"test_merge_refuses_colliding_output_names[%s-%d]" % (dry, shards)
             for dry, shards in itertools.product((False, True), (1, 2))}
    check(ids("before217-merge") < ids("merge217-merge") == ids("main-merge"), "merge coverage")
    check({s.split("::")[-1] for s in ids("merge217-merge") - ids("before217-merge")} == added,
          "new regression names")
    main = set().union(*(ids(k) for k in COUNTS if k.startswith("main-")))
    check(len(main) == 276, "overlapping test names")
    check(digest({k: [r["selection"], sorted(r["cases"])] for k, r in runs.items()}) == SELECTION,
          "test selectors or names")


def reference():
    return {name: read(DEC25 / "evidence" / "gbench" / name) for name in SAMPLES}


def synthetic(rows):
    expected = {}
    for after in [False, True]:
        suffix = "after.json" if after else "before.json"
        matrix = rows["matrix-" + suffix]
        cases = rows[suffix]
        pairs = {tuple(r["pair"]) for r in matrix}
        dims = itertools.product(pairs, ("hf", "remote-endpoint"), ("dry", "write", "link", "distinct"))
        check(len(pairs) == 15 and len(matrix) == 120 and
              {(tuple(r["pair"]), r["fmt"], r["variant"]) for r in matrix} == set(dims), "matrix coverage")
        for row in matrix:
            names = ["eval_{}_{}_{}.json".format(s, m, row["fmt"])
                     for s, m in zip(row["pair"], row["models"], strict=True)]
            variant = row["variant"]
            check((names[0] != names[1]) == (variant == "distinct"), "filename classification")
            refused = after and variant != "distinct"
            made = not refused and variant != "dry"
            wanted = (refused, 0 if refused else 2, 0 if refused else len(set(names)),
                      len(set(names)) if made else 0, 2 if made else None, made, variant == "distinct")
            keys = ["refused", "listed", "unique", "files", "summary", "made", "byte_equal"]
            check(tuple(row[k] for k in keys) == wanted, "matrix observation " + variant)
        grid = itertools.product((1, 2), ("collision", "control", "models", "formats"), (True, False))
        check(len(cases) == 16 and {(r["shards"], r["kind"], r["dry_run"]) for r in cases} == set(grid),
              "CLI coverage")
        for row in cases:
            clash = row["kind"] == "collision"
            refused = after and clash
            made = not refused and not row["dry_run"]
            check(row["expected_results"] == 2 and row["cli_exit"] == (2 if refused else 0)
                  and row["cli_listed"] == (0 if refused else 2) and row["dir_created"] == made
                  and len(row["result_files"]) == ((1 if clash else 2) if made else 0), "CLI observation")
        for rev in (["merge217", "main"] if after else ["before217"]):
            for key, name in [("matrix", "matrix-" + suffix), ("probe", suffix)]:
                check(digest(rows[name]) == SAMPLES[name], "archived rows " + name)
                expected[rev + "-" + key] = dict(reference=name, rows=len(rows[name]),
                                                 canonical_sha256=SAMPLES[name])
    return expected


def verify(doc, rows):
    metadata(doc)
    expected = synthetic(rows)
    check(doc["pytest"].keys() == doc["synthetic"].keys() == HOSTS.keys(), "host coverage")
    for host in HOSTS:
        selected(doc["pytest"][host], host)
        check(doc["synthetic"][host] == expected, "replay digests " + host)


if __name__ == "__main__":
    verify(read(HERE / "evidence.json"), reference())
    print("gbench #217 and #218: 5 accepted files, 12 workflows, 276 distinct passes per host.")
    print("Three revisions per host matched all 120 matrix rows and 16 CLI cases.")
