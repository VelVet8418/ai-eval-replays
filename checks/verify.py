"""Verify the published paired evidence. No dependency installation or network."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE / name).read_bytes())


def require(ok, label):
    if not ok:
        raise ValueError(label)


def additional():
    from datetime import datetime, timezone
    proof = read("independent.json")
    plate = read("plateau/windows.json")
    stream = read("stream/windows.json")
    answers = read("abcd/results.json")
    windows, linux = (read("timestamps/" + system + ".json") for system in ("windows", "linux"))
    for key, item in (("plateau_rows", plate["rows"]), ("stream_rows", stream["rows"]),
                      ("abcd_results", answers), ("timestamp_precision", windows["precision"])):
        require(hashlib.sha256(json.dumps(item, sort_keys=True).encode()).hexdigest()
                == proof[key], key)
    for folder in ("plateau", "stream"):
        subprocess.run([sys.executable, "-I", "-B", "-S", "-X", "utf8", "verify.py"],
                       cwd=HERE / folder, check=True, stdout=subprocess.PIPE, timeout=45)
    require(proof["plateau_linux"] == dict(plate["env"], os="Linux"), "plateau versions")
    require(plate["summary"]["all"] == dict(n=448, base=292, head=430, control=446,
                                            promoted=448), "plateau matrix")
    require(sum(r["expected"] == r["base"] != r["head"] for r in plate["rows"]) == 16,
            "positive metric regressions")
    require(windows["precision"] == linux["precision"] and
            sum(v["off_by_one_ms"] for v in linux["precision"].values()) == 504,
            "precision controls")
    for system, host, errors in (("Windows", windows, 8), ("Linux", linux, 0)):
        rows = host["native"]["rows"]
        years = (1, 2, 1600, 1900, 1969, 1970, 2004, 2026, 2038, 3000, 3001, 3002, 9999)
        stamps = {f"{year:04d}-01-01T00:00:00{zone}" for year in years for zone in ("", "Z")}
        require(host["native"]["system"] == system and set(rows) == stamps, "native clock")
        digest = hashlib.sha256(json.dumps(host["native"], sort_keys=True).encode()).hexdigest()
        require(digest == proof["timestamp_" + system.lower()], "recorded local conversions")
        epoch = rows["1970-01-01T00:00:00"]
        expected = (dict(base=["OSError"] * 2, pr=[None, 123000]) if system == "Windows"
                    else dict(base=[-28800000] * 2, pr=[-28800000] * 2))
        require(epoch == expected, "recorded local 1970 midnight")
        changed = 0
        for stamp, case in rows.items():
            if stamp.endswith("Z"):
                days = (datetime.fromisoformat(stamp[:-1] + "+00:00") -
                        datetime(1970, 1, 1, tzinfo=timezone.utc)).days
                require(case["base"] == case["pr"] == [days * 86400000] * 2, "UTC control")
            elif case["base"] != case["pr"]:
                require(case["base"] == ["OSError"] * 2 and
                        case["pr"] == [None, 123000], "local fallback")
                changed += 1
        require(changed == errors, "native fallback count")
    for name, total, passed in (("base", 576, 9), ("pr319", 144, 26),
                                ("pr329", 576, 19), ("local_control", 576, 26)):
        stats = answers[name]
        require(stats["upstream_assertions_matching"] == passed, "literal assertions")
        for key in ("terminal", "no_mark", "plain", "alone", "pairs"):
            require(sum(r[key] for r in stats["matrix"].values()) ==
                    (total if key == "terminal" else 576), "letter controls")
    return dict(plateau=448, abcd=576, streams=256, clock_controls_per_system=26)


def followups():
    proof = read("independent.json")
    audio = read("audio/windows.json")
    kimi = read("kimi-fix/windows.json")
    for key, value in (("audio", audio["rows"]), ("kimi_followup", kimi)):
        digest = hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()
        require(digest == proof[key + "_results"], key + " Linux match")
    require(proof["audio_linux"] == dict(audio["env"], os="Linux"), "audio versions")
    require(proof["kimi_followup_linux"] == dict(os="Linux", python="Python 3.12.4",
                                                numpy="2.5.5"), "Kimi versions")
    require(len(audio["rows"]) == 252, "audio traces")
    for name, expected in (("main", 84), ("head", 252), ("reference", 252)):
        require(sum(r[name]["queue_matches"] for r in audio["rows"]) == expected, name)
    for rev, passed, extra, new in (("64679df", 1440, 288, 0), ("4d80de0", 14400, 2880, 7)):
        groups = kimi[rev]["counts"]
        for key, n, correct in (("fullwidth", 14400, passed), ("ascii", 14400, 14400),
                                ("paired_equal", 14400, passed), ("bare", 720, 720),
                                ("upstream_existing", 18, 18), ("upstream_new", 7, new)):
            require(groups[key] == dict(n=n, correct=correct), key)
        for key in ("full_parentheses", "full_letter_ascii_period", "full_letter_full_period",
                    "ideographic_comma", "ideographic_period"):
            require(groups[key] == dict(n=2880, correct=extra), key)
        for key in ("lower", "word", "word_ascii", "outside_choices"):
            require(groups["negative_" + key] == dict(n=720, correct=720), key)
    raw = (HERE / "doctor" / "expected.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == proof["doctor_outcomes"], "doctor records")
    for folder, file in (("audio", "verify.py"), ("doctor", "run.py")):
        subprocess.run([sys.executable, "-I", "-B", "-S", "-X", "utf8", file],
                       cwd=HERE / folder, check=True, stdout=subprocess.PIPE, timeout=45)
    for label, path in (("tile", "tile/windows.json"), ("tile_sessions", "tile/sessions.json"),
                        ("answer_tuples", "answers/parses.json")):
        digest = hashlib.sha256(json.dumps(read(path), sort_keys=True).encode()).hexdigest()
        require(digest == proof[label + "_sha256"], label + " Linux match")
    require(hashlib.sha256((HERE / "qlib/expected.json").read_bytes()).hexdigest()
            == proof["qlib_sha256"], "Qlib Linux match")
    require(proof["qlib_linux"] == dict(os="Linux", python="Python 3.12.4",
                                       numpy="2.2.6", pandas="2.3.3"), "Qlib versions")

    def run(folder, file="verify.py"):
        return subprocess.check_output([sys.executable, "-I", "-B", "-S", "-X", "utf8", file],
                                       cwd=HERE / folder, timeout=45)

    tile = json.loads(run("tile"))
    require(tile == dict(grid=2688, disagreements=582, sessions=66, warning_vs_summary=[8, 0]),
            "threshold controls")
    answers = json.loads(run("answers"))
    require([answers[k] for k in ("requests", "valid", "correct", "all_fields", "tokens")]
            == [288, 287, 286, 284, 40430], "answer formats")
    require(b"All 936 flags and peak magnitudes retained. 284 dates corrected." in run("qlib"),
            "peak dates")
    require(b"144 prefix records." in run("stream", "recovery.py"), "prefix recovery")
    return dict(audio=252, doctor_cases=36, kimi_fullwidth_fixed=12960, tile_grid=tile["grid"],
                tile_sessions=tile["sessions"], requests=answers["requests"], qlib_dates=284,
                recovery_prefixes=144)


def verify():
    meta = read("platforms.json")
    require(meta["platforms"] == ["Windows", "Linux"], "missing platform")
    ort = read("gathernd/windows.json")
    values = dict(gathernd_rows=ort["rows"], chart=read("parsers/chart/result.json"),
                  deep_resize=read("parsers/deep_resize.json"),
                  kimi_punctuation=read("parsers/kimi_punctuation.json"))
    for key, data in values.items():
        digest = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
        require(meta["matched_sha256"][key] == digest, "platform digest " + key)
    require(dict(ort["report"], os="Linux") == meta["onnx_linux"], "runtime versions")
    subprocess.run([sys.executable, "-I", "-B", "-S", "-X", "utf8", "verify.py"],
                   cwd=HERE / "gathernd", check=True, stdout=subprocess.PIPE, timeout=45)
    deep = values["deep_resize"]
    for group, size, old, new in (("grid", 49152, 1379, 12), ("root", 566, 19, 16),
                                  ("neighbors", 2262, 15, 0)):
        tests = [r[group] for r in deep["tests"].values()]
        require([sum(t[f] for t in tests) for f in ("n", "base_differs", "head_differs",
                                                   "introduced")] == [size, old, new, 0], group)
    r = next(r for r in deep["examples"] if r["width"] == 3042)
    require(38 * (38 * r["width"] + r["height"]) == (r["cap"] - 2) * r["height"] and
            r["head"] == [207, 74, 3887] and r["integer_reference"] == [212, 75, 4068], "bound")
    kimi = values["kimi_punctuation"]
    for rev, correct in (("2839935", 1440), ("64679df", 14400)):
        v, = [o for n, o in kimi["outputs"].items() if n.startswith(rev)]
        s = v["by_condition"]
        require(s["bare"] == dict(correct=720, n=720), "bare")
        require(s["ascii"] == dict(correct=correct, n=14400), "ASCII")
        require(s["fullwidth"] == dict(correct=1440, n=14400), "fullwidth")
        require(v["paired"]["ascii_only"] == correct - 1440 and v["paired"]["both"] == 1440,
                "paired punctuation")
    for name, score in (("base", "fallback"), ("pr", "1.0")):
        items = values["chart"][name]
        require(sum(sum(r.values()) for r in items.values()) == 550, "chart sample count")
        for position in ("leading", "trailing", "doubled"):
            for side in ("prediction", "reference"):
                require(items[position + "_" + side] == {score: 90}, "chart strings")
    revised = read("parsers/chart/revision/result.json")
    stamp = "42350e872fb7e515753cdf4f6f660d1bf203a1cee4d9585234c901de26bd0ea5"
    require(revised["ordered_sha256"] == stamp and revised["unique_inputs"] == 842,
            "chart revision observations")
    require(revised["groups"]["original_540"]["revised"] ==
            dict(full=0, zero=0, fallback=540), "malformed separators")
    report = subprocess.check_output([sys.executable, "-I", "-B", "-S", "-X", "utf8", "verify.py"],
                                     cwd=HERE / "parsers/chart/revision", timeout=45)
    require(report.decode().strip() == f"Offline oracle 849 cases, 842 unique inputs, {stamp}",
            "chart revision oracle")
    print(json.dumps(dict(onnx=600, deepinfer_grid=49152, punctuation_pairs=14400,
                          chart=550, chart_revision=849, systems=meta["platforms"], **additional(), **followups()),
                     sort_keys=True))


if __name__ == "__main__":
    verify()
