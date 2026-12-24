"""Compare the earlier CI failure to the unmodified doc tests and installed CLI on both hosts."""
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from replay import DOCTOR, REVISION, require

RUN = "https://github.com/google-deepmind/gbench/actions/runs/51553296440/job/"
JOBS = {
    "pytest (3.11)": ("159522158566",
                      "5c66c8da64b9d674a7c80795ff95f6e9cc63474f9f228292ffd3cea38b1ceb3e"),
    "pytest (3.12)": ("159522158549",
                      "5803cc96a9f38ded0b57ea1b00132760406ba535570954ac90a0d8a35dd1d2ea"),
}
SUITES = {"safety": 20, "audio": 4, "pt": 18, "all": 111}
NODE = "test_every_documented_eval_command_passes_max_output_tokens"
HARNESS = "tests/test_shard_harness_suites.py::" + NODE
AGENTIC = "tests/test_shard_agentic_suites.py::" + NODE


def load():
    return [json.loads((HERE / name).read_bytes()) for name in
            ("jobs.json", "pytest-windows.json", "cli-windows.json", "bind-windows.json", "docs-linux.json",
             "plain-windows.json", "core-windows.json", "core-linux.json")]


def same(actual, expected):
    """Preserve the distinction between false, zero and null in JSON records."""
    return json.dumps(actual, sort_keys=True) == json.dumps(expected, sort_keys=True)


def compare(jobs, win, plain, blocked, linux, direct, windows_core, linux_core):
    require(win["rev"] == REVISION and linux["system"] == "Linux", "source revision")
    require(win["sha256"] == linux["sha256"] and len(win["sha256"]) == 5, "source file match")
    require(win["sha256"]["gbench/doctor.py"] == DOCTOR and
            win["sha256"]["docs/smoke.md"] ==
            "3308f882587af9c9c00c553f687b9a6f1bac89f1d687bd7710a9304031a91422", "CLI and documentation")
    require(win["pytest"] == linux["pytest"] == "8.4.2" and
            win["python"] == linux["python"] == "3.12.4", "native tools")
    require(win["exit"] == linux["pytest_exit"] == 1 and not win["errors"], "test process")
    require(len(win["cases"]) == len(linux["tests"]) == 15 and
            linux["tests"]["harness"] == "failed", "case count")
    expected = {HARNESS: "failed"}
    for name, result in linux["tests"].items():
        if name == "harness":
            continue
        require(name.startswith("[") and name.endswith("]") and result == "passed", "agentic cases")
        expected[AGENTIC + name] = result
    require(win["cases"] == expected, "individual cases")
    matches = [[str(i), "gbench --doctor --evals " + s] for i, s in enumerate(SUITES, 27)]
    require(win["matches"] == matches, "Windows locations")
    require(linux["failures"] == ["docs/smoke.md:" + n + ": " + c for n, c in matches],
            "Linux locations")
    require(len(jobs) == 2 and {job["name"] for job in jobs} ==
            {"pytest (3.11)", "pytest (3.12)"}, "upstream jobs")
    for job in jobs:
        job_id, digest = JOBS[job["name"]]
        require(job["job"] == RUN + job_id and job["log_sha256"] == digest, "CI log reference")
        require(job["pr"] == 145 and job["head"] == REVISION and job["state"] == "FAILURE"
                and job["test"] == HARNESS and job["file"] == "docs/smoke.md", "upstream node")
        require(job["lines"] == [dict(line=i, suite=s) for i, s in enumerate(SUITES, 27)],
                "upstream lines")
        session, = job["sessions"]
        require([session["counts"][k] for k in ["failed", "passed", "skipped", "xfailed"]] ==
                [1, 11619, 123, 2], "upstream outcome")
    require(linux["tree_sitter_python"] is None, "Linux core install")
    require(list(SUITES) == [r["suite"] for r in plain] == [r["suite"] for r in blocked]
            and set(linux["cli"]) == set(SUITES), "suite selection")
    require(same(direct, [dict(suite=name, exit=0, pass_result=True, selected_count=count,
                               matches_traced_names=True, results_dir_created=False, stderr_bytes=0)
                          for name, count in SUITES.items()]), "untraced Windows results")
    entry = {"gbench.cli.main": 1, "gbench.doctor.run_doctor": 1, "gbench.doctor._resolve_suites": 1}
    expanded = dict(entry, **{"gbench.doctor._check_core_dependencies": 1,
                              "gbench.cli._expand_selected_suites": 1})
    for i, (w, control) in enumerate(zip(plain, blocked), 27):
        key = w["suite"]
        selected = w["selected"]
        require(len(selected) == len(set(selected)) == SUITES[key] and
                selected == control["selected"], "Windows suite list")
        for row in (w, control):
            require(same(row["exit"], 0) and row["doctor_result"] == ["PASS"] and
                    row["results_dir_created"] is False and same(row["stderr_size"], 0), "Windows outcome")
            require(row["audit"]["imported_installed_package"] is True and
                    same(row["audit"]["calls"], expanded),
                    "Windows calls")
        events = {"bind.origin.urllib3.util.connection._has_ipv6": 1, "bind.local_ephemeral": 1}
        if key in ("safety", "audio"):
            events["subprocess.Popen"] = 1
        require(w["audit"]["events"] == events, "Windows events")
        require(control["audit"]["events"] == {"socket.bind": 1}, "Windows blocked bind")
        l = linux["cli"][key]
        require(l["line"] == i and l["traced_equal"] is True and same(l["plain"],
                dict(exit=0, doctor=True, pass_result=True, issues=False, fail_count=0,
                     tree_missing=False, n=len(selected), first=selected[:3], stderr=False)),
                "Linux outcome and first three names")
        require(same(l["trace"], dict(calls=entry, events={"socket.__new__": 1, "socket.bind": 1},
                bindings=[dict(origin="urllib3.util.connection", function="_has_ipv6",
                               loopback=True, ephemeral=True)])), "Linux events")

    previous = json.loads((HERE.parent / "revision/results.json").read_bytes())
    expected_commands = [dict(command="gbench --doctor --evals " + row["suite"],
                              exit=0, doctor="PASS", stderr_bytes=0, results_dir_created=False,
                              selected=row["selected"], count=len(row["selected"]),
                              matches_previous_windows=True) for row in plain]
    expected_commands.append(dict(command="gbench --doctor", exit=0, doctor="PASS", stderr_bytes=0,
                                  results_dir_created=False, selected=[], count=0,
                                  matches_previous_windows=None))
    for host, total, record in (("Windows", 43, windows_core), ("Linux", 42, linux_core)):
        ref = previous["hosts"][host]["after"]
        require(record["system"] == host and record["revision"] == previous["after"] == REVISION
                and record["python"] == "3.12.4", "core environment")
        require(record["wheel_sha256"] == ref["build"]["sha256"] and
                record["metadata_sha256"] == ref["build"]["metadata_sha256"] and
                record["source_sha256"] == {k: win["sha256"][k] for k in
                                            ("gbench/doctor.py", "gbench/cli.py")}, "wheel identity")
        require(record["installed"] == ref["only_core"]["distributions"] and
                len(record["installed"]) == total and "tree-sitter-python" not in record["installed"]
                and record["optional_import"] is False and same(record["pip_check_exit"], 0),
                "core distributions")
        require(record["declared"] == len(previous["requires_dist"]) == 65 and
                record["core"] == previous["requires_dist"][:10], "core declarations")
        require(same(record["commands"], expected_commands), "all five core-only commands")


if __name__ == "__main__":
    compare(*load())
    print("All five core-only commands agree on both hosts, including 153 ordered entries.")
    print("Two CI jobs and two hosts flagged lines 27-30. All four diagnostics exited 0 on each host.")
