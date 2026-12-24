"""Check the recorded merge, wheel observations and selections without site packages."""
from hashlib import sha256
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
RECORD = "f405e9ab6186051d487d8e949ff8d4c1099f0e067f89cf9bb6ff5c2c58f03925"
MERGE = "85b642efa53cd3504447aae082be29f79d72c954"
TREE = "1c15ec7ac507dea92fad50df108bb135662d6230"
SIZES = {"bare": 0, "safety": 20, "audio": 4, "pt": 18, "all": 111}
PLUS = "tree-sitter-python"
EXTRAS = ['mcp<3,>=2; extra == "dev"', 'datasketch<2,>=1.6; extra == "evals"',
          'spacy<4,>=3.8; extra == "evals"', 'mcp<3,>=2; extra == "mcp"']


def check(ok, label):
    if not ok:
        raise ValueError(label)


def zero(n):
    return type(n) is int and n == 0


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def read(name):
    return json.loads((HERE.parent / name).read_bytes())


def load():
    raw = (HERE / "results.json").read_bytes().replace(b"\r\n", b"\n")
    check(sha256(raw).hexdigest() == RECORD, "record digest")
    return json.loads(raw)


def provenance(data, old):
    p = data["provenance"]
    check(p["author"] == "Jass-pvt" and p["merged_by"] == "lucianommartins", "authorship")
    check(p["merge"] == MERGE and p["tree"] == TREE and p["files"] == 1144, "landed tree")
    check(p["approved"] == old["after"] and p["approved"] != p["pr_head"], "review revision")
    check(p["own_comments"] == [p["pr"] + "#issuecomment-8027025317"]
          and p["ai_disclosed"] is True, "reproduction credit")
    check(digest(p) == "f278cd170fd3d9f078ab43e106ace9c8432ad41626d1a2656228ab7688cd6452",
          "pinned source references")
    paths = {r["path"]: r for r in data["paths"]}
    check(len(paths) == len(data["paths"]) == 7, "path count")
    branch = {k for k, r in paths.items() if r["base"] != r["tip"]}
    landed = {k for k, r in paths.items() if r["parent"] != r["landed"]}
    check(branch == landed == set(paths) - {"pyproject.toml"}, "changed files")
    control = paths["pyproject.toml"]
    check(control["mode"] == "parent only" and control["base"] != control["parent"],
          "parent-only packaging change")
    frozen = read("isolation/inputs.json")
    for path, name in (("gbench/doctor.py", "doctor"), ("tests/test_doctor.py", "test")):
        r = paths[path]
        check(r["mode"] == "added" and r["base"] is None and r["parent"] is None
              and r["sha256"] == frozen[name] and r["tip"] == r["landed"], "fixed source")
    check(sum(r["mode"] == "three-way" for r in paths.values()) == 4, "three-way inputs")
    check(all(r["same_as_head"] is (r["tip"] == r["landed"]) for r in paths.values())
          and sum(paths[k]["same_as_head"] for k in branch) == 3, "head agreement")
    check(digest(data["paths"]) == "a1e7f34ab3fc1ee06ebcaa6d045e6c2db21583ebfe5f2ea497269bb99eda5576",
          "recorded blob IDs")


def verify(data):
    old = read("revision/results.json")
    provenance(data, old)
    check(data["build_tools"] == old["build_tools"], "build tools")
    requirements = data["requires_dist"]
    prior = old["requires_dist"]
    check(len(requirements) == 69 and len(prior) == 65
          and [s for s in requirements if s in prior] == prior
          and [s for s in requirements if s not in prior] == EXTRAS, "requirement delta")
    # These specific wheels have only unmarked core lines and extra-gated optional lines.
    core = [s for s in requirements if ";" not in s]
    check(len(core) == 10 and all('extra == "' in s for s in requirements if ";" in s),
          "core vs optional requirements")
    check(set(data["hosts"]) == {"Windows", "Linux"}, "host set")
    calls = 0
    for host, size in (("Windows", 43), ("Linux", 42)):
        current = data["hosts"][host]
        check(current["python"] == "3.12.4", "interpreter")
        tests = current["source_tests"]
        check(len(tests) == len(set(tests)) == 16 and
              digest(tests) == "678a49c468d5f0518454339c99f19c166aec8ebcf2c7b84ae9e34c84d5ce07eb",
              "source tests")
        reference = read("isolation/core-" + host.lower() + ".json")
        check(reference["revision"] == old["after"] and reference["system"] == host
              and reference["core"] == core, "earlier core list")
        selections = {r["command"]: r["selected"] for r in reference["commands"]}
        previous = old["hosts"][host]["after"]["only_core"]["distributions"]
        inventory = {re.sub(r"[-_.]+", "-", k.lower()): v for k, v in previous.items()}
        check(len(inventory) == len(previous) == size and PLUS not in inventory, "inventory")
        for key in ("core", "added"):
            phase = current[key]
            expected = inventory if key == "core" else {**inventory, PLUS: "0.21.0"}
            check(phase["packages"] == expected and phase["dependencies"] == core, "installed set")
            check(phase["function"] is True and zero(phase["pip_check_exit"]), "dependency checks")
            check(set(phase["commands"]) == set(SIZES), "command set")
            names = []
            for preset, count in SIZES.items():
                command = "gbench --doctor" + ("" if preset == "bare" else " --evals " + preset)
                result = phase["commands"][preset]
                check(zero(result["exit"]) and result["passed"] is True, "doctor outcome")
                group = result["selected"]
                check(len(set(group)) == len(group) == count and group == selections[command],
                      "ordered suite list")
                names.extend(group)
                calls += 1
            check(len(names) == 153 and len(set(names)) == 133, "selection overlap")
    check(calls == 20, "call count")
    return calls


if __name__ == "__main__":
    print(f"Merged doctor: {verify(load())}/20 CLI checks, 153 positions, 133 names, 16 source tests per host.")
