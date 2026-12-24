"""Compare the offline model of both assertions with two independent native pytest runs."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from replay import CORE, DOCTOR, KINDS, PARSE, REVISION, TARGET, TEST, read_inputs, replay, require


def verify(rows, linux, windows, inputs, source):
    require(linux["revision"] == inputs["commit"] == REVISION, "source revision")
    require(linux["original"] == inputs["test"] == TEST, "upstream test")
    require(linux["doctor"] == inputs["doctor"] == DOCTOR, "doctor source")
    require(linux["system"] == "Linux" and linux["python"] == "3.12.4", "Linux host")
    win_build = source["hosts"]["Windows"]["after"]["build"]
    lin_build = source["hosts"]["Linux"]["after"]["build"]
    require(inputs["metadata"] == win_build["metadata_sha256"] and
            inputs["wheel"] == win_build["sha256"] and inputs["requires"] == 65, "Windows wheel")
    require(inputs["wheel_members"] == inputs["source_files"] ==
            inputs["source_wheel_identical"] == 378, "Windows source package")
    require(len(rows) == len(windows) == 6, "six layouts")
    index = {(r["project"], r["installed"]): r for r in rows}
    expected = {(p, k) for p in (True, False) for k in KINDS}
    require(set(index) == {(w["pyproject"], w["metadata"]) for w in windows} == expected,
            "unique layouts")
    for (project, kind), row in index.items():
        require(row["parse"] is project, "project file")
        deps = CORE[1:] if kind == "without_pandas" else CORE
        for name, target, value in (
                ("original", "project", "pandas"), ("wrong_fallback", "project", "sentinel-only"),
                ("isolated", "distribution", "pandas"), ("isolated_wrong", "distribution", "sentinel-only")):
            use = kind == "none" or target == "distribution"
            calls = [target] if use else []
            versions = [value] if use else deps
            require(row["probes"][name] ==
                    dict(fixture=calls, versions=versions, passes="pandas" in versions), name)
    for w in windows:
        key = w["pyproject"], w["metadata"]
        row = index[key]
        mode = w["metadata"]
        require(w["location"] == ("source" if key[0] else "wheel"), "Windows project")
        require((w["python"], w["pytest"]) == ("3.12.4", "8.4.2"), "Windows tools")
        require(w["declared"] == dict(none=None, metadata=65, without_pandas=64)[mode],
                "distribution declaration count")
        selected = CORE[1:] if mode == "without_pandas" else CORE if key[0] or mode != "none" else []
        require([s.split("<")[0].split(">")[0] for s in w["selected"]] == selected, "core names")
        probes = row["probes"]
        fail = ([] if row["parse"] else [PARSE]) + ([] if probes["original"]["passes"] else [TARGET])
        require(w["passed"] == 16 - len(fail) and w["failed"] == fail, "Windows failures")
        controls = {"test_" + k: "passed" if v["passes"] else "failed"
                    for k, v in probes.items() if k != "original"}
        require(w["controls"] == controls, "Windows controls")
        errors = {k: "KeyError" if k == PARSE else "AssertionError" for k in fail}
        errors.update({k: "AssertionError" for k, v in controls.items() if v == "failed"})
        require(w["errors"] == errors, "Windows errors")
    cases = {"wheel": (False, "metadata"), "checkout_with_installed": (True, "metadata"),
             "neither": (False, "none"), "project_only": (True, "none"),
             "both": (True, "metadata"), "metadata_only": (False, "metadata"),
             "synthetic_without_pandas": (False, "without_pandas")}
    require(set(cases) == set(linux["cases"]), "Linux layouts")
    for name, (project, mode) in cases.items():
        recorded = linux["cases"][name]
        row = index[project, mode]
        probe = row["probes"]["original"]
        require(recorded["pytest"] == "8.4.2" and recorded["project"] is project, "Linux project")
        require(recorded["metadata"] is (mode != "none"), "Linux installed state")
        providers = [] if mode == "none" else ["dist-info"]
        if name == "checkout_with_installed":
            providers.insert(0, "egg-info")
        require(recorded["providers"] == providers, "dependency sources")
        digest = {"none": None, "metadata": lin_build["metadata_sha256"],
                  "without_pandas": "9520d182af66910236c7f7cb7e50b29a4366988a91917ef3883bc0a5a102331d"}
        require(recorded["metadata_sha256"] == digest[mode], "Linux METADATA")
        trace = ["core", "requires:gbench"] + (["project_stub"] if probe["fixture"] else [])
        trace += ["version:" + x for x in probe["versions"]]
        fail = ([] if row["parse"] else [PARSE]) + ([] if probe["passes"] else [TARGET])
        require(recorded["original"] ==
                dict(rc=int(bool(fail)), passed=16-len(fail), failed=fail,
                     target="passed" if probe["passes"] else "failed",
                     trace=trace, parse_keyerror=not project), "Linux observed calls")
        require(recorded["control"] == dict(rc=0, passed=1, failed=[], target="passed",
                trace=["core", "requires_stub:gbench", "version:pandas"], parse_keyerror=False),
                "Linux focused control")


def inputs():
    return [replay(), *(json.loads((HERE / p).read_bytes())
                        for p in ("linux.json", "windows.json", "inputs.json")), read_inputs()[1]]


if __name__ == "__main__":
    verify(*inputs())
    print("6 layouts, 24 probes. Matched 6 Windows and 7 Linux runs. Two independent assertions.")
