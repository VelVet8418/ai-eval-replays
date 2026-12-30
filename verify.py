"""Audit the recorded evidence with Python 3.11+ and Git. No API or network."""
from collections import Counter, defaultdict
from pathlib import Path
import csv, gzip, hashlib, json, re, subprocess, sys, tempfile

ROOT = Path(__file__).resolve().parent

def check(condition, description):
    if not condition:
        raise ValueError(description)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def data(name):
    return json.loads((ROOT / name).read_bytes())

def csvrows(name):
    with (ROOT / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))

def command(folder, script, *args):
    return subprocess.check_output([sys.executable, "-I", "-B", "-S", "-X", "utf8", script, *args],
                                   cwd=ROOT / folder, timeout=240).replace(b"\r\n", b"\n")

def placement():
    # The 3FS companion imports a sibling and runs without site packages.
    result = subprocess.check_output([sys.executable, "-E", "-s", "-B", "-S", "-X", "utf8",
                                      "verify.py"], cwd=ROOT / "3fs", timeout=60)
    s = data("3fs/summary.json")
    check(json.loads(result) == s, "3FS row audit")
    group = s["results"]["structural"]
    check([group[k]["exit_zero_no_matrix"] for k in ("base", "patched")] == [5, 0],
          "silent placement failures")
    check(all(group[k]["valid_matrix"] == 7 for k in ("base", "patched")), "matrix count")
    check(s["cli_runs"] == 32 and s["pairs"] == 16, "3FS pair count")
    print("3FS       16 pairs, 32 recorded invocations. Recomputed trace and matrix summaries.")

def decoder():
    rows = csvrows("gemini/cases.csv")
    check(len(rows) == len({r["case"] for r in rows}) == 34, "audio fixtures")
    valid = [r for r in rows if r["family"] == "valid"]
    bad = [r for r in rows if r["family"] == "damaged"]
    check(len(valid) == 28 and len(bad) == 6, "audio classes")
    for row in rows:
        failed = int(row["ffmpeg_exit"]) != 0
        check(int(row["candidate_exit"]) == int(failed) and int(row["candidate_finished"]) == int(not failed)
              and row["baseline_exit"] == "0" and row["baseline_finished"] == "1", row["case"])
        check(re.fullmatch("[0-9a-f]{64}", row["shared_pcm_sha256"]), "PCM digest")
    check(sum(int(r["pcm_bytes"]) for r in valid) == 124160, "valid PCM length")
    groups = defaultdict(set)
    for r in valid:
        check(int(r["duration_ms"]) * 32 == int(r["pcm_bytes"]) and r["ffmpeg_exit"] == "0", r["case"])
        groups[r["input_hz"], r["channels"], r["duration_ms"]].add(r["shared_pcm_sha256"])
    check(len(groups) == 24 and all(len(hashes) == 1 for hashes in groups.values()), "container controls")
    check(sorted(int(r["pcm_bytes"]) for r in bad if r["ffmpeg_exit"] == "0") == [0, 3680],
          "known damaged WAVs")
    print("Gemini    28 valid files, 124,160 PCM bytes. 4 of 6 damaged files signalled by decoder.")

def histograms():
    a, b = (data("gbench/" + os + ".json") for os in ("linux", "windows"))
    check(a["os"] == "Linux" and b["os"] == "Windows" and a["repeats"] == b["repeats"] == 2,
          "recorded environments")
    for key in ("revision", "rows_sha256", "unique_pairs", "seed", "groups"):
        check(a[key] == b[key], key)
    groups = {k: Counter({j: 0 for j in r}) for k, r in a["groups"].items()}
    seen = {}
    grid = defaultdict(set)
    digest = hashlib.sha256()
    with gzip.open(ROOT / "gbench/decisions.jsonl.gz", "rb") as stream:
        for raw in stream:
            digest.update(raw)
            _, mode, group, _, pair, old, new, channel, gap, bound, before, after = json.loads(raw)
            key = tuple(pair)
            if key not in seen:
                seen[key] = group, old, new
                g = groups[group]
                g["pairs"] += 1
                g["before_rejected"] += int(old is None)
                g["after_rejected"] += int(new is None)
            check(seen[key] == (group, old, new), "scrape identity")
            grid[key].add((channel, gap, bound))
            c = groups[group]
            c["decisions"] += 1
            c["source_changed"] += int(before[0] != after[0])
            c["server_to_client"] += int(before[0] == "server" and after[0] != "server")
            c["pass_to_fail"] += int(before[1] == "pass" and after[1] == "fail")
            c["fail_to_pass"] += int(before[1] == "fail" and after[1] == "pass")
            c["after_" + after[1]] += 1
            if group != "nonfinite":
                check(before == after, "control changed")
            if bound:
                check(before[1] == after[1] == "inconclusive", "client-bound verdict")
    check(digest.hexdigest() == a["rows_sha256"], "uncompressed row digest")
    check(len(seen) == a["unique_pairs"] == 1056 and all(len(v) == 18 for v in grid.values()), "grid")
    check(groups == a["groups"] and sum(v["decisions"] for v in groups.values()) == 19008,
          "paired decisions")
    p = data("gbench/jsonl-platforms.json")
    check(p["linux"]["patched"] == p["windows"]["patched"], "LF + CRLF controls")
    for system in ("linux", "windows"):
        for version in ("base", "patched"):
            for fixture in p[system][version]["fixtures"].values():
                check(sha(fixture["bytes"].encode()) == fixture["sha256"], "fixture hash")
    print("gbench    1,056 scrape pairs, 19,008 paired decisions and both matching run summaries.")

def converter():
    expected = (ROOT / "deepspec/cases.csv").read_bytes()
    check(sha(expected) == "dd1eb07099680f100f057ea83c26b4247d87e13470b9ab1b871475b84edd5b52",
          "DeepSpec reference rows")
    check(command("deepspec", "replay.py") == expected, "DeepSpec four-way replay")
    print("DeepSpec  24 cases across 4 variants, replayed twice and matched all 96 rows.")

def more_studies():
    result = json.loads(command("gpt-oss", "study.py"))
    check(result == {"cases": 34, "false_zero": 6, "missing_score": 12, "unchanged": 16},
          "GPT-OSS table rows")
    print("GPT-OSS   34 report pairs. Checked scores against literal expected cells.")
    command("deepinfer", "verify.py")
    s = data("deepinfer/summary.json")
    check((s["pairs"], s["base_fp"], s["base_fn"], s["fixed"], s["regressed"]) ==
          (17600, 1098, 2, 1100, 0), "DeepInfer decisions")
    print("DeepInfer 32 strata, 17,600 decisions and 8 cutoff probes checked.")
    rows = csvrows("deepspec/read-ahead/results.csv")
    lookup = {(r["case"], r["version"]): r for r in rows}
    check(len(lookup) == len(rows) == 24, "read-ahead records")
    for v in ("base", "100", "101", "combined"):
        hit = lookup["invalid_last", v]
        stops = v in ("100", "combined")
        check(hit["status"] == "UnicodeDecodeError" and hit["lines"] == "0" and
              hit["boundary"] == hit["raw_bytes"] == "8192", "invalid byte in initial buffer")
        check((lookup["invalid_next", v]["status"] == "ok") == stops, "next buffer")
        check(int(lookup["sparse", v]["requests"]) == (1 if stops else 4), "sparse shards")
    check(sha((ROOT / "deepspec/read-ahead/results.csv").read_bytes()) ==
          "df332cd38ce2e4d636b632087286ae6956cb2223dfb58bd67269446272ccce10", "probe snapshot")
    print("DeepSpec  24 additional read-ahead records verified against the observed boundary.")
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "rebuild.html"
        subprocess.run([sys.executable, "-I", "-B", "-S", "-X", "utf8",
                        str(ROOT / "build.py"), str(ROOT), str(page)], check=True, timeout=40)
        check(page.read_bytes() == (ROOT / "index.html").read_bytes(), "explorer rebuild")
    print("Explorer  Rebuilt the bilingual page and matched every byte.")

def replication():
    records = data("replication.json")
    for slug, path in (("3fs", "3fs/results.csv"), ("kimi", "kimi/runs.csv"),
                       ("gpt-oss", "gpt-oss/rows.jsonl")):
        s = records[slug]
        check(sha((ROOT / path).read_bytes()) == s["windows_sha256"] == s["linux_sha256"], path)
    s = records["gemini"]
    batches = []
    for host, path in (("windows", "gemini/cases.csv"), ("linux", "gemini/linux.csv")):
        check(sha((ROOT / path).read_bytes()) == s[host + "_sha256"], path)
        batches.append(csvrows(path))
    check(len(batches[0]) == len(batches[1]) == s["matching_cli_and_pcm"] == 34, "audio coverage")
    changed = set()
    for win, linux in zip(*batches):
        w, l = int(win.pop("ffmpeg_exit")), int(linux.pop("ffmpeg_exit"))
        check(win == linux and bool(w) == bool(l), win["case"])
        if w != l:
            check((w, l) == (3199971767, 183), "decoder code pair")
            changed.add(win["case"])
    check(changed == {"empty.wav", "missing_header.wav", "missing_index.m4a"} and
          len(changed) == s["different_decoder_codes"], "decoder code differences")
    print("Platforms Matching records for 3FS, GPT-OSS, Kimi and all 34 audio outcomes.")
    check(len(csvrows("kimi/runs.csv")) == 35 and b"9 positive, 9 negative, 8 zero" in
          command("kimi", "verify.py"), "Kimi paired schedules")
    print("Kimi      26 replacement schedules and 9 additional checkpoint diagnostics.")
    checks = command("hardware", "test_check.py")
    for phrase in (b"33 invalid single runs held", b"18 inconsistent runs held",
                   b"4 mismatched pairs held", b"matching off-protocol seeds held",
                   b"3 formatted bucket keys accepted", b"3 neighboring keys held", b"altered file held"):
        check(phrase in checks, "synthetic hardware evidence checks")
    budgets = json.loads(command("hardware", "budget.py"))
    check(budgets["synthetic"] and not budgets["native"], "synthetic clock")
    for minutes, counts in [(15, [216, 73, 22, 52, 141]), (30, [144, 73, 20, 71, 196]),
                            (60, [72, 72, 20, 89, 251])]:
        plan = budgets["budgets"][str(minutes)]
        check(plan["rows"] == sum(counts) == 504 and plan["certified"] == sum(counts[2:])
              and plan["categories"] == dict(zip(("no_start", "no_pass", "wide", "sweep_upper",
                                                  "two_endpoints"), counts)), "certification budget")
    print("Hardware  Synthetic intake checks and 1,512 clock schedules. No GPU results.")

def extensions():
    require = check
    paths = ["3fs/grid/linux.csv", "3fs/grid/windows.csv",
             "3fs/precheck/linux.csv", "3fs/precheck/windows.csv",
             "glmv/native-windows.json", "glmv/native-linux.json",
             "glmv/cases.csv", "gemini/review/session.json",
             "gemini/review/results.json", "gemini/review/watch-linux.json",
             "gbench/jsonl-linux.json", "anthropic/summary.csv", "anthropic/examples.csv"]
    pins = data("cross-checks.json")
    require(set(paths) == set(pins), "extended input set")
    for rel in paths:
        require(sha((ROOT / rel).read_bytes().replace(b"\r\n", b"\n")) == pins[rel], rel)
    grid = json.loads(command("3fs/grid", "audit.py"))
    require([grid[k] for k in ("cli_runs", "windows", "matrices", "different_edge_lists")] ==
            [416, 504, 288, 10], "3FS grid")
    for host, cbc in [("linux", [18, 9, 0]), ("windows", [9, 2, 16])]:
        for version in ("base", "patched"):
            for solver in ("cbc", "appsi_highs"):
                subset = [r for r in csvrows(f"3fs/grid/{host}.csv")
                          if r["solver"] == solver and r["version"] == version]
                counts = Counter("".join(r["trace"] for r in subset))
                require([counts[c] for c in "ITW"] == (cbc if solver == "cbc" else [27, 0, 0])
                        and counts["S"] == 36, (host, solver, version))
        subprocess.check_output([sys.executable, "-I", "-B", "-S", "-X", "utf8",
                                "verify.py", host + ".csv"], cwd=ROOT/"3fs/precheck", timeout=30)
        runs = csvrows(f"3fs/precheck/{host}.csv")
        pairs = [dict((r["variant"], r) for r in runs[i:i+2]) for i in range(0, len(runs), 2)]
        for variant, calls in (("base", 36), ("candidate", 12)):
            require(sum(sum(map(int, p[variant]["backend"].split())) for p in pairs) ==
                    calls, "precheck calls")
        require(len(pairs) == 20 and sum(bool(p["base"]["edges"]) for p in pairs) == 12 and
                all(p["base"]["edges"] == p["candidate"]["edges"] for p in pairs),
                "observed precheck matrices")
    e = json.loads(command("3fs/precheck", "enumerate.py"))
    require([e[k] for k in ("shapes", "designs", "windows", "rejections", "false_rejections",
                            "equality_feasible")] == [44, 120610, 660, 186, 0, 78], "enumeration")
    print("3FS       416 solver CLI records, 504 windows and 288 matrices. Independent precheck 36 to 12 calls per host.")
    runs = data("gemini/review/results.json")
    session = data("gemini/review/session.json")
    names = {"success", "missing_executable", "connect", "send", "receive", "close",
             "device", "decoder", "decoder_and_close"}
    require(set(session["before"]) == set(session["after"]) == names and
            session["passed"] and session["cases"] == 9, "session coverage")
    for k in names:
        require(session["before"][k] == {"status": int(k.startswith("decoder")),
                                         "explicit": k.startswith("decoder")} and
                session["after"][k] == {"status": int(k != "success"), "explicit": True}, k)
    for host, file in [("windows", "cases.csv"), ("linux", "linux.csv")]:
        record = runs[host]
        require(record["matrix_sha256"] == sha((ROOT / "gemini" / file).read_bytes()) and
                record["session_sha256"] == pins["gemini/review/session.json"] and
                record["audio_passes"] == 2 and len(record["patched"]) == 16 and
                all(r["passed"] for r in record["patched"]), "review platform observations")
    watch = data("gemini/review/watch-linux.json")
    for side, expected in (("base", 9), ("review", 0)):
        observed = [r for r in watch["by_case"] if r["revision"] == side]
        require(len({r["case"] for r in observed}) == 8 and sum(r["runs"] for r in observed) == 96
                and sum(r["warnings"] for r in observed) == expected, "child processes")
    require(watch["matching_results"] == watch["runs"] == 192, "child status and PCM")
    print("Gemini    9 exception and control scenarios, 16 focused checks per host, 192 instrumented launches.")
    results = data("gbench/jsonl-linux.json")["results"]
    require([results[k]["exit"] for k in ("base", "base_mutation", "head", "head_mutation")] ==
            [0, 0, 0, 1] and results["module"]["counts"] == {"passed": 98} and
            results["related"]["counts"] == {"passed": 337, "skipped": 1}, "Linux JSONL")
    print("gbench    Linux CRLF mutation rejected by the new test. 98 passed, 337 related passes, one skip.")
    itl = json.loads(command("gbench/itl", "verify.py"))
    require(itl["decisions"] == 19008 and itl["http_platforms"] == ["Linux", "Windows"]
            and (itl["pass_to_fail"], itl["fail_to_pass"]) == (192, 384)
            and itl["tests"]["candidate_passed"] == 216, "ITL controls")
    print("gbench    Rechecked 19,008 decisions and four HTTP controls on two systems.")
    g = csvrows("glmv/cases.csv")
    require(len(g) == 10, "GeoQuest case count")
    for host in ("windows", "linux"):
        native = data(f"glmv/native-{host}.json")
        require(native["pytest"] == dict(base="2 passed", tests_only="3 failed, 3 passed",
                candidate="6 passed"), "GeoQuest tests")
        for path, expected in native["sha256"].items():
            require(sha((ROOT/"glmv"/path).read_bytes()) == expected, "GLM-V code")
        for version, calls, scores in (("base", 0, [0]*6), ("candidate", 4, [1, .5, 0, .25, 0, 0])):
            obs = native[version]
            part = [r for r in g if r["version"] == ("base" if not calls else "probe")]
            require(len(part) == 5 and [float(r["batch"]) for r in part] == scores[:5] and
                    sum(int(r["batch_calls"]) for r in part) == obs["batch_calls"] == calls and
                    obs["batch"] == scores and obs["language_mix_pass"] == [1]*5+[0] and
                    obs["direct"] == (scores[:5] if calls else ["ValueError"]*4+[0]) and
                    obs["vqa_exact"] == [1, 1] and obs["repeat"] == [int(bool(calls))], "GeoQuest")
    print("GLM-V     4 eligible synthetic answers reached the local judge after the fix. Length and language controls held.")
    command("anthropic", "verify.py")
    totals = csvrows("anthropic/summary.csv")
    require(sum(int(r["vectors"]) for r in totals) == 1649 and
            [(r["opposite"], r["pairs"]) for r in totals if r["attempts_each"] == "3"] ==
            [("504", "32640")], "report units")
    print("Anthropic 1,649 count vectors. 504 of 32,640 three-attempt pairs rank in opposite directions.")
    require(b"Verified 7 groups and 21 pairs" in command("mle/sensitivity", "verify.py"),
            "missing-outcome sensitivity")
    print("MLE       7 group bounds and 21 pairwise sensitivity checks verified.")


def new_studies():
    folder = "3fs/intersections"
    summary = data(folder + "/summary.json")
    check(summary["source"] == "484f321937d1bb0f50d278e30967e8fb473f1c4f", "intersection baseline")
    for host in ("windows", "linux"):
        name = host + ".csv"
        path = folder + "/" + name
        observed = summary[host]
        check(sha((ROOT/path).read_bytes().replace(b"\r\n", b"\n")) == observed["sha256"],
              "recorded intersection CSV")
        records = json.loads(command(folder, "verify.py", name))
        check(records == observed["records"], "recompute " + path)
        rows = csvrows(path)
        for arm, calls in [("base", 44), ("candidate", 20)]:
            group = [row for row in rows if row["variant"] == arm]
            check(len(group) == 32 and sum(len(r["windows"].split()) for r in group) == 44 and
                  sum(sum(map(int, r["backend"].split())) for r in group) == calls,
                  "intersection calls")
            final = Counter(r["terminal"] for r in group)
            stops = observed["stops"][arm]
            check(final["ok"] == 20 and dict(final) == stops["final"], "terminal outcomes")
            check(sum("timeout" in r["outcomes"].split() and r["terminal"] == "ok"
                      for r in group) == stops["timeout_then_success"], "recovery after timeout")
    check(json.loads(command(folder, "audit.py")) == summary["comparison"], "independent audit")
    command(folder, "rectangles.py", "--check")
    command(folder, "cli_test.py")
    result = json.loads(command(folder, "classify.py", "--check"))
    check(result["windows"] == 465 and result["evidence"] ==
          dict(layout=374, rectangle=72, gram=4, mod3=2, matching=1, cycles=12), "classification")
    check(result["checked"] == dict(layouts=374, group_slots=14637, disk_degrees=8168,
          peer_pairs=95490, open_without_layout=19), "witness counts")
    command(folder, "cross_rows.py")
    command(folder, "build_lab.py", "--check")
    print("3FS       128 model runs. Calls per host 44 to 20. Verified 374 layouts and 91 exclusions.")
    check(b"72 renders and 8 reaggregations" in command("gpt-oss", "cli_paths.py"), "CLI outcomes")
    check(b"4,608 synthetic result writes" in command("gpt-oss/integration", "verify.py"),
          "file ownership and labels")
    print("GPT-OSS   72 saved renders and 4,608 synthetic write outcomes checked separately.")


def assigned_placements():
    folder = "3fs/intersections/retries"
    result = json.loads(command(folder, "verify.py"))
    check(result["attempts"] == [374, 61, 30] and result["earlier_exclusions"] == 121, "retry windows")
    command(folder, "cli_test.py")
    print("3FS       465 placements, 121 earlier exclusions, 91 additional assignments checked.")
    scale = json.loads(command("3fs/scale", "verify.py"))
    check(scale["layouts"] == 12 and scale["product_hosts"] == ["linux", "windows"] and
          scale["groups"] == 10262 and scale["ordered_pairs"] == 192084, "five-member placements")
    command("3fs/scale", "test_catalog.py")
    print("3FS       12 scale cases, 10,262 groups, 5 product-model records and 440 small models per host.")
    bounds = json.loads(command("3fs/bounds", "verify.py"))
    check([bounds[arm]["affected"] for arm in ("base", "fixed")] == [91, 0], "stale model rows")
    traffic = json.loads(command("3fs/traffic", "verify.py"))
    check((traffic["pairs"], traffic["faster"], traffic["groups"]) == (356, 352, 60), "paired timings")
    reading = json.loads(command("3fs/traffic/reading", "verify.py", "--timings", "../timings.csv"))
    check(reading["calls"] == 48 and reading["by_statement"] == dict(both=23, detail_only=1),
          "timing reading exercise")
    combined = json.loads(command("3fs/compat", "verify.py"))
    check(combined == dict(orders=6, linux=102, windows=101, layouts=465, constraints=15435436),
          "combined checks")
    print("3FS       5,774 stale peer rows to zero. 356 timing pairs. Three changes in six orders checked.")
    labels = json.loads(command("3fs/compat/labels", "verify.py"))
    check(labels["distinct"] == 1800 and labels["layouts"] == 1860
          and labels["changed"] == [0, 9685, 9847, 6323] and labels["affected"] == [0, 465, 465, 435],
          "symmetry pins and supplied labels")
    command("3fs/compat/labels", "test_results.py")
    print("3FS       1,800 distinct labeled inputs. Recomputed 16 batch timings at four worker counts.")


def followups():
    # These checks only replay saved, public observations. API traffic is disabled by design.
    path = "mle/assembly/ranking"
    command(path, "verify.py")
    command(path, "embed.py")
    rank = data(path + "/result.json")
    hosts = [data(path + "/" + name + ".json") for name in ("windows", "linux")]
    digest = sha((ROOT / path / "result.json").read_bytes().replace(b"\r\n", b"\n"))
    check(digest == "76bac45fbeff7475024f9c86177c084b0524d069a078cb9acdcf59b6f2807b61"
          and all(x["expected_sha256"] == digest for x in hosts), "ranking target")
    check([x["platform"] for x in hosts] == ["win32", "linux"] and
          hosts[0]["summary"] == hosts[1]["summary"], "native ranking agreement")
    summary = hosts[0]["summary"]
    check((summary["matrices"], summary["grid_builds"], summary["report_builds"]) ==
          (531441, 2125764, 168), "builder counts")
    for i, cell in enumerate(summary["prefixes"], 1):
        part = rank["by_k"][str(i)]
        expected = [0, 0, 8 if i == 1 else 0]
        check([part["reports"][q]["outcomes"]["strict_flip"] for q in ("path", "shared", "independent")]
              == expected, "strict reversals")
        check(cell["k"] == i and cell["strict_flip"] == part["synthetic"]["outcomes"]["strict_flip"] and
              cell["eligible"] * (cell["eligible"] - 1) == part["synthetic"]["ordered_pairs"], "weighted pairs")
    check(len(summary["prefixes"]) == 3, "three values of k")
    print("Ranks     2,125,764 grid builds and 168 report builds per host. Eight independent-order reversals.")
    path += "/reading"
    labels = gzip.decompress((ROOT / path / "labels.json.gz").read_bytes())
    check(sha(labels) == "cfa9d19ec645f9b6e6b0c09cb8c77d15e3f8de122a8a97b6776e170bff0989c3", "ranking labels")
    runs = json.loads(command(path, "verify.py"))
    check(runs == data(path + "/result.json"), "recorded paired scores")
    for key, expected in [("256", (1, 64, 63, 0)), ("2304", (44, 61, 37, 20))]:
        r = runs[key]
        a, b = r["holdout"], r["chosen_vs_rows"]
        check(r["model_requests"] == 1152 and r["chosen"] == "prefixes" and
              (a["rows"]["both_sides"], a["prefixes"]["both_sides"], b["wins"], b["losses"]) == expected,
              "reading pairs at cap " + key)
    print("Reading   2,304 recorded completions. Four formats, two output limits and 108 held-out pairs.")
    a = command("checks/qlib/native", "verify.py")
    check(b"23390 checks" in a and b"10 -> 0 wrong labels" in a, "Qlib date and CSV counts")
    print("Qlib      23,390 decisions, 17,737 flags, 5,647 wrong dates to zero. 18 CSV cases.")
    a = command("checks/gpt-sampling", "verify.py")
    check(b"384 cases, 3400 fake calls" in a and b"96 cases, 9336 fake calls" in a, "sample budgets")
    print("GPT-OSS   384 isolated cases and 96 CLI routes. 12,736 simulated calls per host.")
    a = command("checks/deepinfer-window", "verify.py")
    check(b"3 upstream windows" in a and b"108 local ID controls" in a, "shared token intervals")
    print("DeepInfer Three metric windows and 108 local negative controls for caller receipts.")
    doctor = command("checks/doctor/metadata", "verify.py")
    check(b"installed 11, source 10, applicable without extras 10" in doctor, "doctor markers")
    wheel = command("checks/doctor/metadata", "verify_whole.py")
    check(wheel.count(b"uv pip check 0 -> 0, gbench --doctor 1 -> 0") == 2, "doctor CLI outcomes")
    revision = command("checks/doctor/metadata/revision", "verify.py")
    check(revision.count(b"core-only exit 1 -> 0, with control 0 -> 0") == 2 and
          revision.count(b"source tests 16/16, installed tests 15/16") == 2, "updated doctor")
    prior = data("checks/doctor/metadata/whole.json")
    newer = data("checks/doctor/metadata/revision/results.json")
    check(all(newer["hosts"][os_name]["before"] == prior[os_name] for os_name in ("Windows", "Linux")),
          "reused original doctor observations")
    print("Doctor    Two revisions per host. Core-only exit 1 to 0. Source tests 16/16 and installed tests 15/16.")
    isolation = "checks/doctor/metadata/isolation"
    check(b"6 layouts, 24 probes" in command(isolation, "verify.py"), "installed fixtures")
    check(b"153 ordered entries" in command(isolation, "docs.py"), "doctor suite names")
    check(b"13 dependency and 24 documentation edits" in command(isolation, "test_offline.py"),
          "doctor controls")
    check(b"Doctor tests 16/16. Rejected 7 edits." in command(isolation, "revision.py"),
          "doctor guide and scanner combinations")
    print("Doctor    Six layouts, 24 probes, 44 rejected edits and 153 ordered entries on two hosts.")
    merged = "checks/doctor/metadata/merged"
    check(command(merged, "verify.py") ==
          b"Merged doctor: 20/20 CLI checks, 153 positions, 133 names, 16 source tests per host.\n",
          "merged doctor results")
    check(command(merged, "test_offline.py") ==
          b"Rejected 41 altered records, including four matching changes in all environments.\n",
          "merged doctor controls")
    print("Doctor    Merged wheel passed 20 CLI checks. Verified 153 positions, 133 names and 16 source tests per host.")
    check(b"216, 235 and 236" in command("gbench/merged", "verify.py"), "merged gbench cases")
    check(b"Rejected 16 edits" in command("gbench/merged", "test_offline.py"), "gbench controls")
    print("gbench    Three merged PRs, eight CI jobs and 216, 235 and 236 passing cases per host.")
    stream = json.loads(command("gemini/receiver", "replay.py"))
    check(len(stream) == 12 and stream == data("gemini/receiver/results.json"), "receiver records")
    check([r["sent"] for r in stream if r["case"] == "receive_error"] ==
          [[1, 2, 3, 4], [1], [1, 2, 3, 4]], "receiver cancellation")
    print("Gemini    Four mock stream scenarios each for the base script, submitted script and notebook.")
    timers = json.loads(command("gbench/clock", "audit.py"))
    check([timers[key]["observed_below_3_2ms"] for key in ("Windows", "Linux")] == [896, 0], "timers")
    obs = gzip.decompress((ROOT / "gbench/clock/observations.json.gz").read_bytes())
    check(sha(obs) == "81271c92b7dc863bc4e0e77c3e0fcef29235e204cd325a194e0ab86ba3ac1ac2", "stub timings")
    check(b"84 timed tests, 25200 completed requests" in command("gbench/clock", "recheck.py"), "stub checks")
    print("gbench    84 timed tests, 25,200 loopback requests, 201,600 server waits and 24 paired cohorts.")
    combined = command("gbench/compat", "verify.py")
    check(b"48/48 and 50/50 on each host, 6 code orders, 1056 pairs, 19008 decisions" in combined,
          "gbench joint checks")
    print("gbench    48/48 and 50/50 integration tests per host. Six patch orders and three ITL comparisons.")


def main():
    if sys.version_info < (3, 11):
        raise SystemExit("Python 3.11+ required. Try py -3.12 on Windows or python3.12 on Linux.")
    if not __debug__:
        raise SystemExit("Enable assertions. Remove -O or -OO.")
    manifest = data("patches.json")
    check(len(manifest) == 27, "patch count")
    for rel, row in manifest.items():
        if not rel.startswith(("gbench/v080/", "gbench/signals/")):
            continue
        patch = (ROOT / rel).read_text(encoding="utf8")
        paths = re.findall(r"^diff --git a/(\S+) b/\1$", patch, re.MULTILINE)
        blobs = re.findall(r"^index ([0-9a-f]+)\.\.", patch, re.MULTILINE)
        check(paths and paths == row["paths"] == [x["path"] for x in row["before"]], rel)
        check(len(blobs) == len(paths) and all(
            x["blob"].startswith(prefix) and x["length"] > 0
            for x, prefix in zip(row["before"], blobs)
        ), rel + " input blobs")
    for rel, row in manifest.items():
        check(sha((ROOT / rel).read_bytes()) == row["sha256"], rel)
    placement()
    decoder()
    histograms()
    converter()
    merged = json.loads(command("deepspec/merge-orders", "verify.py", "../inputs"))
    check(len(merged["merges"]) == 2 and len(merged["replay"]) == 5 and
          {v["sha256"] for v in merged["merges"].values()} ==
          {"8945db7396864eabad1d4fee738a9f50c052d0e5c83b5d94c1c5bcc3b5351872"} and
          all(merged["replay"][k]["same_path_retries_ok"] == 7 for k in merged["merges"]),
          "DeepSpec integration")
    print("DeepSpec  Two converter merge orders and seven writer faults per variant checked.")
    check(command("deepspec/combined", "verify.py") ==
          b"Rebuilt five tree IDs. Converter tests passed 1, 3, 3, 5, 5 out of five. Both merges agree.\n",
          "DeepSpec recorded trees and five original tests")
    check(command("deepspec/combined", "test_offline.py") ==
          b"Rejected 23 edits to method, branch and discovery records.\n",
          "DeepSpec method, tree and discovery controls")
    print("DeepSpec  Five tree IDs rebuilt. Original converter tests passed 1, 3, 3, 5 and 5 of 5.")
    check(command("deepspec/parquet", "verify.py") ==
          b"Checked 501 LBPP conversions per host and 2,592 timed conversions across two rounds.\n",
          "DeepSpec LBPP outcomes and paired timings")
    check(command("deepspec/parquet", "test_offline.py") ==
          b"Rejected 37 altered Parquet records, including three matching errors on both hosts.\n",
          "DeepSpec Parquet measurement controls")
    print("DeepSpec  Parquet readers agreed on 167 limits per host. Rechecked 2,592 timed conversions.")
    ep = json.loads(command("checks/deepep", "test_counts.py"))
    check(ep["pairs"] == 131840 and ep["grid_total"] ==
          dict(pairs=131072, old_wrong=60464, new_wrong=0, old_remote_over=30720,
               old_read_over=29552, old_read_under=12480) and ep["digest"] ==
          "1986df97d60b651dad823277e280e950ee0342ca46f867b3888c7409a958b38b",
          "DeepEP logical counts")
    print("DeepEP    Reconstructed 131,072 routing comparisons and 768 unmasked controls.")
    orders = json.loads(command("checks/deepep/orders", "replay.py"))
    counts = orders["counts"]
    check(orders["sha256"] == "dac59c20e69a87312f714945d0629585457513ff77535c8f6a5dab10aeee20c1"
          and [counts[k] for k in ("ordered", "base_under", "base_over", "cancelled", "head_equal")]
          == [24576, 18720, 1320, 2952, 24576], "DeepEP order sensitivity")
    print("DeepEP    Verified 24,576 permutations and 2,952 cancellations against row multiplicities.")
    more_studies()
    replication()
    extensions()
    new_studies()
    assigned_placements()
    summary = json.loads(command("mle", "verify.py"))
    check(summary == data("mle/summary.json") and summary["reports"] == 21, "MLE-Bench analysis")
    print("MLE       49 marginal statistics and 42 pair-by-coverage rows checked offline.")
    assembly = json.loads(command("mle/assembly", "verify.py"))
    check(assembly["matrices"] == 531441 and assembly["histograms"] == 49, "Seed assembly")
    prompts = json.loads(command("mle/assembly/reading", "verify.py"))
    check(prompts["correct"] == 142 and prompts["prompts"] == 144, "Reading exercise")
    print("MLE       531,441 synthetic matrices, 49 histograms and 144 prompt records checked.")
    extra = json.loads(command("checks", "verify.py"))
    check(extra == dict(abcd=576, chart=550, chart_revision=849, clock_controls_per_system=26, deepinfer_grid=49152,
                        onnx=600, plateau=448, punctuation_pairs=14400, streams=256, audio=252,
                        doctor_cases=36, kimi_fullwidth_fixed=12960, tile_grid=2688,
                        tile_sessions=66, requests=288, qlib_dates=284, recovery_prefixes=144,
                        systems=["Windows", "Linux"]),
          "Independent CPU replays")
    print("Checks    Eight initial replays, 252 audio traces, 36 doctor scenarios and 144 stream prefixes.")
    print("Checks    12,960 Kimi fixes, 288 answers, 284 corrected dates, 2,688 timings and 66 sessions per host.")
    print("GLM-V     Checked three chart revisions on 849 cases, including 540 restored fallbacks.")
    plateau = "checks/plateau/revision"
    check(command(plateau, "verify.py").strip() ==
          b"Optax on both CPUs: 446/448 original, 14/14 focused, 1162/1344 threshold probes.",
          "revised Optax scheduler")
    check(b"17 mutation cases rejected. Both generators agree on 1,344 coordinates."
          in command(plateau, "test_offline.py"), "Optax negative controls")
    print("Optax     16 regressions resolved on the 448 original rows. Rechecked 1,344 threshold probes.")
    followups()
    shell = command("3fs/shell", "verify.py")
    check(b"9 shell outcomes, 3 preserved matrices" in shell, "placement shell control flow")
    print("3FS       Nine Bash outcomes including three preserved matrices after timeouts.")
    tests = command("checks", "test_rerun.py")
    check(b"8 offline helper checks passed." in tests and b"2 sources (1 downloaded)" in tests,
          "Source helper cache controls")
    bounds = command("checks/parsers/rounding", "verify.py")
    check(b"144662 unique geometry inputs, 278 policy differences and 16 core changes" in bounds,
          "DeepInfer initial bounds")
    print("DeepInfer 144,662 distinct inputs, 278 layouts changed by the choice of bounds.")
    revision = command("checks/abcd/revision", "verify.py")
    check(b"576 pairs, 287 matched replies and 8 pytest runs." in revision, "GPT-OSS revision")
    print("GPT-OSS   Author revision on 576 pairs, 287 parsed replies and 8 recorded pytest runs.")
    sdk = "checks/timestamps/sdk"
    check(b"8 Windows fallbacks, 185/185 and 188/188 suite passes, targeted 1/3 -> 3/3."
          in command(sdk, "verify.py"), "Native SDK records")
    check(b"14 edited records and 3 invalid commands rejected offline."
          in command(sdk, "test_offline.py"), "SDK negative controls")
    print("Claude    Four source trees on two hosts. The three timestamp cases went from 1/3 to 3/3.")
    wording = "checks/abcd/revision/wording"
    check(command(wording, "verify.py", "--cross-check").strip() ==
          b"Both scorers match results.json. 384 replies, 55 matched pairs, 89 Answer switches.",
          "Independent wording counts")
    record = data(wording + "/results.json")
    check([record["arms"][name]["changed"] for name in ("standard", "open", "option", "answer")]
          == [0, 0, 0, 89] and record["paired"]["n"] == 55 and record["recorded_attempts"] == 385,
          "Word choice and matched responses")
    command(wording, "build.py", "--check")
    print("GPT-OSS   384 new responses. Zero switches for 192 unprescribed layouts, 55 matched pairs.")
    folder = "mle/assembly/ranking/reading/confirmation"
    fresh = json.loads(command(folder, "verify.py"))
    audit = json.loads(command(folder, "oracle.py"))
    check(fresh == data(folder + "/result.json") and fresh["attempts"] == 683
          and fresh["requests"] == 648 and fresh["retry_status"] == {"0": 35}
          and fresh["primary"]["wins"] == 55 and fresh["primary"]["losses"] == 11
          and [audit[k]["both_sides"] for k in ("rows", "prefixes", "bits")] == [25, 69, 76]
          and sum(fresh["consumed"].values()) == 278143, "Confirmation")
    command(folder, "build.py", "--check")
    print("Reading   648 new responses, two scorers, 25/69/76 fully correct pairs and the interactive view.")
    december = command("checks/dec25", "verify.py")
    check(all(line in december for line in (b"gbench OK", b"3FS OK", b"Agents JS OK", b"GLM paired labels OK")), "25 December records")
    check(b"altered records rejected" in command("checks/dec25", "test_offline.py"), "25 December controls")
    print("Dec 25    Two gbench PRs, 3FS integration, Agents JS and paired label checks passed.")
    for directory, marker, edits in [
        ("gbench/accepted", b"276 distinct passes per host", b"45 altered records"),
        ("gbench/v080", b"1536 shifted scores", b"76 edited observations"),
        ("checks/parser-replays", b"168 distinct changed response", b"620 altered parser"),
        ("checks/realtime-counts", b"768 mismatches", b"96 altered CSV/summary"),
        ("checks/trace-reading", b"cap 256 out of 36 each (36, 36, 36)", b"33 altered reading"),
        ("checks/parser-replays/inspect", b"58 lost credit, 86 unchanged", b"710 altered Inspect"),
        ("mle/assembly/multiseed", b"19 complete positions", b"407 altered multi-seed"),
        ("checks/duplex-arguments", b"36 of 128 constructed rows", b"2162 altered voice"),
        ("gbench/signals", b"7 signal tests x 10 orders", b"172 altered gbench signal"),
        ("checks/aime-tail", b"7992 boundary cases", b"112 altered DeepInfer"),
        ("checks/uw-order", b"1728 order pairs", b"134 altered MLE-Bench"),
        ("checks/cookbook-merged", b"512 additional discrepancies", b"2518 altered Cookbook"),
        ("checks/xquad-hi", b"1190 Hindi references", b"345 altered XQuAD"),
        ("checks/drop-spans", b"60 multi-span choices", b"302 altered LightEval"),
    ]:
        record = command(directory, "verify.py")
        controls = command(directory, "test_offline.py")
        check(marker in record, directory + " results")
        check(edits in controls, directory + " negative controls")
        if directory == "checks/drop-spans":
            check(b"9536 first choices" in record and b"144 recorded responses" in record,
                  "DROP references and synthetic title lists")
            check(b"664 altered validation records" in controls and b"1104 altered title records" in controls,
                  "DROP validation and title controls")
    folder = "checks/aime-tail/revision"
    check(b"Draft credits 432 to 0" in command(folder, "check.py"), "draft recheck")
    check(b"238 86 altered" in command(folder, "test_offline.py"), "revision controls")
    check(b"1728 displayed texts" in command(folder, "build.py", "--check"), "revision view")
    print("DeepInfer 432 draft credits removed in the revision. The 1296 other cases agree.")
    folder = "checks/ort-output"
    check(b"144 exact matches and 60 shape" in command(folder, "verify.py"), "ORT host outcomes")
    check(b"1020 altered convolution" in command(folder, "test_records.py"), "ORT controls")
    check(b"204 displayed cases" in command(folder, "build.py", "--check"), "ORT view")
    print("ORT       Compared 204 outputs with direct sums on a fixed 1D grid.")
    folder = "checks/energy"
    check(b"280 crossed yaw fits, 51 shading pairs per build, 231 heat pump runs" in command(folder, "verify.py"),
          "energy measurements")
    print("Energy    Checked paired wind fits, hourly shading and heat pump availability.")
    check(b"PASS | 5 heat pump studies" in command("checks/energy/heat-pumps", "verify.py"),
          "heat pump study controls")
    print("Heat pump    Verified five studies and matched shared sources and controls.")
    folder = "checks/same-score"
    check(b"150 model CLI runs, 1308 generations" in command(folder, "verify.py"), "CPU receipts")
    check(b"Rejected 883 individually modified" in command(folder, "test_records.py"), "CPU controls")
    check(b"Offline replay" in command(folder, "build.py", "--check"), "CPU page")
    print("Same score   150 model runs, 54 fixed-reply runs, 144 direct checks and 883 negative controls.")
    folder = "checks/same-forty"
    check(b"2,330 paired settings" in command(folder, "verify.py"), "paired comparisons")
    check(b"9300 altered observations and 23" in command(folder, "test_records.py"), "paired controls")
    check(b"Offline replay" in command(folder, "build.py", "--check"), "paired page")
    print("Same 40   Paired scores, 2,330 settings and 9,323 negative controls.")
    folder = "checks/boundary-notes"
    check(b"1425 selectable states" in command(folder, "verify.py"), "six recorded experiments")
    check(b"1429 altered records" in command(folder, "test_records.py"), "boundary controls")
    check(b"matches a clean rebuild" in command(folder, "build.py", "--check"), "boundary page")
    print("Boundary  Six experiments, 1425 selectable states and 1429 negative controls.")
    folder = "3fs/fsync"
    check(b"0/24 then 24/24" in command(folder, "verify.py"), "3FS peer acknowledgement")
    check(b"1008 altered fsync" in command(folder, "test_offline.py"), "3FS first controls")
    check(b"1020 altered rebuild" in command(folder, "test_repeat.py"), "3FS repeat controls")
    check(b"288 displayed observations" in command(folder, "build.py", "--check"), "3FS repeat and view")
    print("3FS       Peer replied inside 0 of 24 then 24 of 24 simulated waits in each build series.")
    for name in ["aime-tail", "uw-order", "xquad-hi", "drop-spans"]:
        command("checks/" + name, "build.py", "--check")
    print("Dec 28    Signal tests, DeepInfer, MLE-Bench, Cookbook, Hindi punctuation and DROP.")
    print("Titles    144 stored replies. 24 matching pairs when joined, zero as JSON arrays.")
    command("gbench/v080", "build.py", "--check")
    command("mle/assembly/multiseed", "build.py", "--check")
    command("checks/duplex-arguments", "build.py", "--check")
    print("Voice     16,310 Unicode pairs and 128 single-turn tasks per version, including 36 changed outcomes.")
    print("Extra     Five MLE-Bench files, 19 complete rounds and 144 saved Inspect grades per version.")
    check(b"219 follow-up controls rejected" in command("gbench/v080", "test_followup.py"), "follow-up controls")
    print("Dec 27    Five accepted changes in gbench v0.8.0, merges, source indexes, CSV counts, reading and parsers.")
    print("Recorded results agree. The 3FS solver, FFmpeg and gbench have separate full reruns.")

if __name__ == "__main__":
    main()
