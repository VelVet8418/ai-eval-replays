"""Audit the recorded evidence with Python 3.10+ and Git. No API or network."""
from collections import Counter, defaultdict
from pathlib import Path
import csv, gzip, hashlib, json, re, subprocess, sys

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

def main():
    for rel, row in data("patches.json").items():
        check(sha((ROOT / rel).read_bytes()) == row["sha256"], rel)
    placement()
    decoder()
    histograms()
    converter()
    summary = json.loads(command("mle", "verify.py"))
    check(summary == data("mle/summary.json") and summary["reports"] == 21, "MLE-Bench analysis")
    print("MLE       49 marginal statistics and 42 pair-by-coverage rows checked offline.")
    print("Recorded results agree. The 3FS solver, FFmpeg and gbench have separate full reruns.")

if __name__ == "__main__":
    main()
