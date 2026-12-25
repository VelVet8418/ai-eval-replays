"""Offline checks for two gbench submissions, 3FS, Agents JS and the paired labels.
No upstream package or client is imported. Use Python 3.10+ with assertions enabled.
"""

from collections import Counter
from itertools import permutations, product
from pathlib import Path
import hashlib
import json

if not __debug__:
    raise SystemExit("Use Python without -O to keep the assertions active.")

B = Path(__file__).resolve().parent
E = B / "evidence"


def get(name, root=E):
    return json.loads((root / name).read_bytes())


def sha(b):
    return hashlib.sha256(b).hexdigest()


def gbench():
    def read(name):
        return get("gbench/" + name + ".json")
    linux = read("linux-complete")
    pin = linux["pin"]
    assert pin == "9dd8118be0a91d43f6bff29437fd33d1ae1e8242"
    assert linux["files"] == 1327 and read("refresh")["current"] == pin
    for key in ("matrix-before", "matrix-after", "before", "after"):
        assert linux["runs"][key]["exit"] == 0 and linux["runs"][key]["record"] == read(
            key
        ), key
    names = read("registry")
    prefix = {
        (a, b) for a, b in permutations(names["names"], 2) if b.startswith(a + "_")
    }
    assert len(prefix) == 15 and prefix == {
        tuple(p["suites"]) for p in names["prefix_pairs"]
    }
    combo = set()
    before, after = map(read, ("matrix-before", "matrix-after"))
    figure = B / ("重名演示.html" if (B / "重名演示.html").exists() else "index.html")
    chart = json.loads(figure.read_text(encoding="utf8").split('id="cases">', 1)[1].split("</script>", 1)[0])
    for a, b, row in zip(before, after, chart, strict=True):
        assert all(a[k] == row[k] for k in ("variant", "fmt", "models", "pair"))
        fields = ("refused", "listed", "unique", "files", "summary", "made", "byte_equal")
        assert row["before"] == {k: a[k] for k in fields}
        assert row["after"] == {k: b[k] for k in fields}
        assert all(a[k] == b[k] for k in ("variant", "fmt", "models", "pair"))
        labels = [
            "eval_" + "_".join([s, m, a["fmt"]]) + ".json"
            for s, m in zip(a["pair"], a["models"])
        ]
        combo.add((tuple(a["pair"]), a["fmt"], a["variant"]))
        if a["variant"] == "distinct":
            assert (
                labels[0] != labels[1]
                and a == b
                and a["byte_equal"]
                and a["files"] == a["summary"] == a["unique"] == 2
            )
        else:
            assert (
                labels[0] == labels[1]
                and not a["refused"]
                and a["listed"] == 2
                and a["unique"] == 1
            )
            if a["variant"] == "dry":
                assert not a["made"] and a["files"] == 0
            else:
                assert a["files"] == 1 and a["summary"] == 2
            assert b["refused"] and not b["made"] and b["listed"] == b["files"] == 0
    assert len(before) == 120 and combo == set(
        product(prefix, ["hf", "remote-endpoint"], ["write", "dry", "link", "distinct"])
    )
    cases = read("before")
    assert len(cases) == 16 and sum(r["kind"] == "collision" for r in cases) == 4
    for a, b in zip(cases, read("after"), strict=True):
        if a["kind"] == "collision":
            assert a["cli_exit"] == 0 and a["cli_listed"] == 2
            assert b["cli_exit"] == 2 and not b["dir_created"] and not b["contents"]
            if not a["dry_run"]:
                assert len(a["contents"]) == 1 and a["contents"][0][0] == "gsm8k_base"
        else:
            assert a == b
            if a["kind"] in ("models", "formats") and not a["dry_run"]:
                assert a["metadata_sources"] == a["shards"] and len(a["contents"]) == 2

    def result(x, passed, fail=0, skip=0):
        assert Counter(x["cases"].values()) == Counter(
            passed=passed, failed=fail, skipped=skip
        )
        assert x["exit"] == int(fail > 0)

    for n, passed, failed in [
        ("baseline-suite", 245, 0),
        ("red", 0, 4),
        ("regression", 249, 0),
        ("combined", 251, 0),
        ("paths-before", 4, 0),
        ("paths-after", 4, 0),
    ]:
        result(linux["runs"][n]["record"], passed, failed)
    for n, passed, failed, skipped in [
        ("baseline-suite", 230, 14, 1),
        ("regression", 234, 14, 1),
        ("red", 0, 4, 0),
        ("paths-original", 0, 4, 0),
        ("paths-portable", 15, 0, 0),
        ("win-client", 62, 0, 1),
        ("win-stubs", 17, 0, 0),
        ("win-paths", 15, 0, 0),
        ("peer29", 27, 0, 0),
        ("policy", 29, 0, 0),
        ("policy-paths", 29, 0, 0),
    ]:
        result(read(n), passed, failed, skipped)
    orig, after = read("baseline-suite")["cases"], read("regression")["cases"]
    assert all(after[k] == v for k, v in orig.items())
    assert set(after) - set(orig) == set(read("red")["cases"])
    assert set(read("paths-original")["cases"]) <= set(read("paths-portable")["cases"])
    c = read("composition")
    assert (
        c["pin"] == pin
        and c["both_orders"][0] == c["both_orders"][1]
        and len(c["both_orders"][0]) == 2
    )
    for tag in ["gates", "gates-paths"]:
        g = read(tag)
        assert (
            g["revision"] == pin
            and len(g["checks"]) == 6
            and all(z["exit"] == 0 for z in g["checks"].values())
        )
    types = read("type-comparison")
    assert types["base"] == pin and types["added"] == types["removed"] == 0
    assert len(set(z["sha256"] for z in types["configs"].values())) == 1
    assert all(z["exit"] == 1 and z["total"] == 2411 for z in types["configs"].values())
    print(
        "gbench OK 90 conflicts, 30 controls, 16 CLI, Linux 251, Windows 94+1 skip, unchanged broader failures"
    )


def submissions():
    live = get("submission/confirmed.json")
    flows = get("submission/actions-runs.json")["runs"]
    assert [r["number"] for r in live] == [217, 218]
    receipts = []
    for check, name, count, patch, stats in zip(
        live,
        ["merge", "windows"],
        [25, 15],
        ["merge-output-names", "windows-fixture-paths"],
        [(46, 1), (3, 3)],
        strict=True,
    ):
        local = get(f"submission/{name}.json")
        receipt = get(f"submission/{name}-receipt.json")
        receipts.append(receipt)
        n = receipt["number"]
        assert (
            receipt["url"]
            == check["url"]
            == f"https://github.com/google-deepmind/gbench/pull/{n}"
        )
        assert receipt["head"] == check["head"]
        assert receipt["author"] == "VelVet8418"
        assert (receipt["additions"], receipt["deletions"]) == stats
        assert (
            receipt["base"] == local["pin"] == get("gbench/linux-complete.json")["pin"]
        )
        assert local["files"] == receipt["files"]
        assert set(local["files"]) == set(check["blobs"])
        assert local["patch"] == sha((B / "patches" / (patch + ".patch")).read_bytes())
        assert check["body"] == receipt["original_body_sha256"]
        assert len(local["checks"]) == 7 and all(
            v["code"] == 0 for v in local["checks"].values()
        )
        for label, total in [("policy", 29), ("targeted", count)]:
            assert Counter(local["checks"][label]["cases"].values()) == {
                "passed": total
            }
        jobs = [x for x in flows if x["number"] == n]
        assert all(
            x["head_sha"] == check["head"] and x["event"] == "pull_request"
            for x in jobs
        )
        assert len({x["html_url"] for x in jobs}) == len(jobs) == 5
        assert all(x["conclusion"] == "action_required" for x in jobs)
    a, b = receipts
    assert a["created"] < b["created"] and a["head"] != b["head"]
    assert set(a["files"]).isdisjoint(b["files"]) and (
        len(a["files"]),
        len(b["files"]),
    ) == (2, 3)
    assert all(p.startswith("tests/") for p in b["files"])
    assert b["checked_open"]["217"] == a["head"]
    print(
        "PR records OK: #217 then #218, 5 disjoint files. 25 and 15 scoped tests. 5 workflows per PR awaiting approval at capture."
    )


def placement():
    info = get("fs-update/integration.json")
    assert info["repo"] == "deepseek-ai/3FS" and info["number"] == 539
    assert info["head"] == "484f321937d1bb0f50d278e30967e8fb473f1c4f"
    assert info["target"] == "20e7166e210ee281e4a9994f148545c1e6a21006"
    assert info["behind"] == len(set(info["new_on_target"])) == 2
    assert info["target"] in info["new_on_target"] and info["files_per_tree"] == 55
    assert len(info["changed_on_target"]) == 3 and len(info["changed_on_pr"]) == 2
    prefix = "deploy/data_placement/"
    assert not any(p.startswith(prefix) for p in info["changed_on_target"])
    assert all(p.startswith(prefix) for p in info["changed_on_pr"])
    trees = info["placement_trees"]
    assert trees["target"] == trees["base"] != trees["pr"] == trees["merge"]
    results = {}
    for key, size in [("windows", 90), ("linux", 91)]:
        record = get("fs-update/" + key + ".json")
        assert record["os"].lower() == key and record["original_outcomes_unchanged"]
        red, old, new = (record["runs"][k] for k in ["test_only", "target", "merge"])
        assert [r["exit"] for r in (red, old, new)] == [1, 0, 0]
        assert Counter(red["cases"].values()) == {"failed": 2}
        assert Counter(old["cases"].values()) == {"passed": size}
        assert not set(red["cases"]) & set(old["cases"])
        assert new["cases"] == {**old["cases"], **dict.fromkeys(red["cases"], "passed")}
        results[key] = set(new["cases"])
    assert results["windows"] < results["linux"]
    assert (
        (results["linux"] - results["windows"])
        .pop()
        .startswith("tests/test_blocksdesign_r.py::")
    )
    further = get("fs-update/additional-run.json")
    assert further["exit"] == 1 and further["passed"] == 89 and further["failed"] == 1
    assert further["aborted_in_output"] and further["source"] == "target"
    test = "tests/test_model.py::test_minimize_peer_traffic_gap[11-3-1]"
    assert test == further["case"] and test in results["windows"]
    for host, exits in [("windows", [0, 0, 0, 1]), ("linux", [0, 0, 0, 0])]:
        batch = get("fs-update/focus-" + host + ".json")
        assert batch["case"] == test and batch["max_timelimit"] == 30
        assert (
            batch["test_sha256"]
            == "1553986233562d4993a2a79fdcd3d7a410ab45395d896482f1b0d321699e042e"
        )
        assert [x["source"] for x in batch["trials"]] == [
            "target",
            "merge",
            "merge",
            "target",
        ]
        assert [x["exit"] for x in batch["trials"]] == exits
        assert [x["aborted_in_output"] for x in batch["trials"]] == list(
            map(bool, exits)
        )
    print(
        "3FS OK: two failures reproduced on both hosts. 90 -> 92 Windows, 91 -> 93 Linux. Same 55-file placement tree."
    )
    print(
        "Timing caveat: the Windows target also had a 89/90 run. The focused case passed 3/4 times on Windows and 4/4 on Linux."
    )


def agents():
    root = B / "replay" / "sdk-use"
    meta, trees = get("revisions.json", root), get("sources.json", root)
    linux = get("linux.json", root)
    assert linux["matches_windows"] and linux["node"] == "v22.14.0"
    assert linux["lock_sha256"] == sha((root / "package-lock.json").read_bytes())
    lock = get("package-lock.json", root)["packages"]
    assert linux["packages"] == len(lock) - 1
    assert all(
        v["integrity"].startswith("sha512-")
        and v["resolved"].startswith("https://registry.npmjs.org/")
        for k, v in lock.items()
        if k
    )
    assert (
        meta["author"] == "seratch"
        and meta["pr"] == "https://github.com/openai/openai-agents-js/pull/3154"
    )
    assert meta["revisions"] == {name: obj["rev"] for name, obj in trees.items()}
    assert meta["revisions"]["merged"] == "c446137fe4a5a2a6996633c31e66da627eb197f2"
    assert meta["parents"] == {"pr": "base", "merged": "main", "next": "merged"}
    for name, parent in meta["parents"].items():
        a, b = trees[name]["files"], trees[parent]["files"]
        assert a.keys() == b.keys() and len(a) == 266
        assert sum(a[p] != b[p] for p in a) == (2 if name == "next" else 4)
    paths = [
        "responses",
        "responses-stream",
        "chat",
        "chat-stream",
        "compact",
        "compact-failure",
    ]
    values = {"omitted": 158, "zero": 0, "sum": 158, "custom": 197, "absent": 0}
    diff = {}
    for version in ["npm", "base", "pr", "main", "merged", "next"]:
        filename = ("records" if version == "npm" else version + "-records") + ".json"
        assert sha((root / filename).read_bytes()) == linux["digests"][filename]
        record = get(filename, root)
        assert record["versions"] == {
            "agents-core": "0.25.0",
            "agents-openai": "0.25.0",
        }
        assert record["connections"] == 0
        if version != "npm":
            assert record["source"] == trees[version]["rev"] and record["files"] == 266
        rows = record["rows"]
        assert len(rows) == 30 and {(r["path"], r["kind"]) for r in rows} == set(
            product(paths, values)
        )
        misses = set()
        for r in rows:
            path, kind = r["path"], r["kind"]
            compact = path.startswith("compact")
            chat = path.startswith("chat")
            inputs, outputs = (0, 0) if kind == "absent" else (105, 53)
            expected = values[kind]
            assert r["comparison"] == [inputs, outputs, expected]
            assert r["failure"] == (path == "compact-failure")
            assert r["referenceTotal"] == expected + 10 * compact
            assert r["requests"] == 1 + compact
            assert r["calls"] == (
                ["responses.create", "responses.compact"]
                if compact
                else ["chat.completions.create"]
                if chat
                else ["responses.create"]
            )
            actual = r["aggregate"][2] - 10 * compact
            assert r["aggregate"][:2] == [inputs + 7 * compact, outputs + 3 * compact]
            if actual != expected:
                assert kind == "omitted" and actual == 0
                misses.add(path)
            counts = [inputs, outputs, actual]
            if chat:
                entries = [{"counts": counts}] if actual else []
            else:
                entries = (
                    [{"endpoint": "responses.create", "counts": [7, 3, 10]}]
                    if compact
                    else []
                )
                entries.append({"endpoint": r["calls"][-1], "counts": counts})
            assert entries == r["entries"], (version, path, kind)
        old = {"responses", "responses-stream", "compact", "compact-failure"}
        assert misses == (
            old | {"chat-stream"}
            if version == "npm"
            else old
            if version in ("base", "main")
            else set()
        )
        diff[version] = len(misses)
    assert len(linux["digests"]) == 6
    print(
        "Agents JS OK: 6 x 30 in-process cases on each host. Differences from the fallback reference:",
        diff,
    )


def labels():
    plan = get("label-study/plan.json")
    report = get("label-study/result.json")
    assert len(plan["rows"]) == 60 and len(plan["batches"]) == 40
    assert len({x["id"] for x in plan["batches"]}) == 40
    paired, totals = {}, {"raw": Counter(), "rendered": Counter()}
    for batch in plan["batches"]:
        key = sha((plan["system"] + "\n" + batch["prompt"]).encode())
        assert key == batch["id"], "Prompt does not match its archived SHA-256 digest"
        receipt = get("label-study/receipts/" + key + ".json")
        assert key == batch["id"] == receipt["id"] and receipt["status"] == 200
        arm = batch["arm"]
        c = totals[arm]
        c.update(
            requests=1,
            ok=1,
            tokens=receipt["tokens"],
            parsed=int(receipt["labels"] is not None),
        )
        votes = receipt["labels"] or "?" * 6
        assert len(votes) == 6 and set(votes) <= set("KFD?")
        for j, (line, vote) in enumerate(
            zip(batch["prompt"].splitlines(), votes, strict=True)
        ):
            row = plan["rows"][batch["start"] + j]
            item = json.loads(line)
            a, b = item["a"], item["b"]
            assert [a, b] == [row["left"], row["right"]][
                :: -1 if batch["reversed"] else 1
            ]
            left, right = ["eval_" + "_".join(arr) + ".json" for arr in (a, b)]
            if arm == "rendered":
                assert (left, right) == (item["fileA"], item["fileB"])
            else:
                assert set(item) == {"a", "b"}
            gold = "K" if a == b else "F" if left == right else "D"
            token = (row["id"], batch["reversed"])
            by = paired.setdefault(token, {"expected": gold})
            assert arm not in by and gold == by["expected"]
            by[arm] = vote
            c.update(
                correct=int(vote == gold),
                missing=int(vote == "?"),
                errors=int(vote not in (gold, "?")),
                conflicts_detected=int(vote == gold == "F"),
                false_conflicts=int(vote == "F" != gold),
            )
    assert {k: dict(v) for k, v in totals.items()} == report["arms"]
    assert len(paired) == len(report["rows"]) == 120
    assert {
        (r["id"], r["reversed"]): {k: r[k] for k in ["expected", "raw", "rendered"]}
        for r in report["rows"]
    } == paired
    counts = Counter()
    for by in paired.values():
        hits = tuple(by[k] == by["expected"] for k in ("raw", "rendered"))
        counts[
            "unparsed"
            if "?" in by.values()
            else {
                (True, True): "both_correct",
                (True, False): "raw_only",
                (False, True): "rendered_only",
                (False, False): "both_wrong",
            }[hits]
        ] += 1
    assert (
        dict(counts)
        == report["paired"]
        == dict(
            both_correct=47, raw_only=7, rendered_only=21, both_wrong=9, unparsed=36
        )
    )
    assert [(t["correct"], t["errors"], t["missing"]) for t in totals.values()] == [
        (63, 33, 24),
        (81, 27, 12),
    ]
    print(
        "GLM paired labels OK: 120 per arm, 84 jointly parsed. Raw-only correct 7, rendered-only correct 21."
    )


if __name__ == "__main__":
    gbench()
    submissions()
    placement()
    agents()
    labels()
