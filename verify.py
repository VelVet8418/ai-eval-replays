"""Audit the recorded evidence with Python 3.10+ and Git. No API or network."""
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

def command(folder, script):
    return subprocess.check_output([sys.executable, "-I", "-B", "-S", "-X", "utf8", script],
                                   cwd=ROOT / folder, timeout=120).replace(b"\r\n", b"\n")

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
    check(b"33 invalid single runs held" in command("hardware", "test_check.py"),
          "synthetic hardware evidence checks")
    print("Hardware  Synthetic contract checks only. No GPU results.")

def main():
    for rel, row in data("patches.json").items():
        check(sha((ROOT / rel).read_bytes()) == row["sha256"], rel)
    placement()
    decoder()
    histograms()
    converter()
    more_studies()
    replication()
    summary = json.loads(command("mle", "verify.py"))
    check(summary == data("mle/summary.json") and summary["reports"] == 21, "MLE-Bench analysis")
    print("MLE       49 marginal statistics and 42 pair-by-coverage rows checked offline.")
    print("Recorded results agree. The 3FS solver, FFmpeg and gbench have separate full reruns.")

if __name__ == "__main__":
    main()
