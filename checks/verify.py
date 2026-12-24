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
        require(host["native"]["system"] == system and len(rows) == 26, "native clock")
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
    print(json.dumps(dict(onnx=600, deepinfer_grid=49152, punctuation_pairs=14400,
                          chart=550, systems=meta["platforms"], **additional()), sort_keys=True))


if __name__ == "__main__":
    verify()
