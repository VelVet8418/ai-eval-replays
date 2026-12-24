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
                          chart=550, systems=meta["platforms"]), sort_keys=True))


if __name__ == "__main__":
    verify()
