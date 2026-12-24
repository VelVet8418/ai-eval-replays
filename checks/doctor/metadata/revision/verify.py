"""Recompute the recorded two-revision, two-host gbench doctor comparison offline."""
from pathlib import Path
from hashlib import sha256
import json
import re

EXPECTED = "002f44f7b846f543d796335618fef0619910365b913e199c7d44dc873258bed4"
TREE = "tree-sitter-python"
FAIL = "[FAIL] tree-sitter-python is not installed."


def check(ok, message):
    if not ok:
        raise ValueError(message)


def main():
    data = Path(__file__).with_name("results.json").read_bytes().replace(b"\r\n", b"\n")
    check(sha256(data).hexdigest() == EXPECTED, "record checksum")
    report = json.loads(data)
    requirements = report["requires_dist"]
    check(len(requirements) == 65, "declarations")
    # For this wheel only, the 10 core entries have no marker. Every other
    # entry has an extra constraint, either alone or following a platform test.
    core = [line for line in requirements if ";" not in line]
    extras = [line.partition(";")[2].strip() for line in requirements if ";" in line]
    check(len(core) == 10 and len(extras) == 55, "wheel partition")
    check(all('extra == "' in line for line in extras), "extra constraint")
    special = [line for line in requirements if ";" in line
               and not line.partition(";")[2].strip().startswith('extra == "')]
    check(len(special) == 1 and special[0].startswith(TREE + "==0.21.0; (")
          and special[0].endswith(' and extra == "evals"'), "conditional extra")
    check(set(report["hosts"]) == {"Windows", "Linux"}, "platforms")
    for host, size in (("Windows", 43), ("Linux", 42)):
        pair = report["hosts"][host]
        old, new = pair["before"], pair["after"]
        check(old["build"]["metadata_sha256"] == new["build"]["metadata_sha256"], "metadata")
        check(old["build"]["sha256"] != new["build"]["sha256"], "wheel change")
        inventory = old["only_core"]["distributions"]
        check(len(inventory) == size and TREE not in inventory, "base inventory")
        for prior, snapshot in ((True, old), (False, new)):
            check(snapshot["system"] == host and snapshot["python"] == "3.12.4", "runtime")
            check(snapshot["build"]["files"] == 385, "file count")
            selected = core + special if prior else core
            for key, optional in (("only_core", False), ("plus_optional", True)):
                row = snapshot[key]
                expected = {**inventory, TREE: "0.21.0"} if optional else inventory
                check(row["distributions"] == expected, "controlled dependency set")
                check(row["declared_count"] == len(requirements)
                      and row["selected_count"] == len(selected), "selection count")
                packages = {re.sub(r"[-_.]+", "-", k.lower()): v for k, v in expected.items()}
                output = []
                for line in selected:
                    name = re.match(r"[\w.-]+", line)[0]
                    version = packages.get(re.sub(r"[-_.]+", "-", name.lower()))
                    output.append(f"[ OK ] {name} {version}" if version else FAIL)
                failed = [line for line in output if line.startswith("[FAIL]")]
                check(row["output"] == output and row["function"] is (not failed), "function")
                check(row["pip_check_exit"] == 0 and row["cli_exit"] == int(bool(failed)), "exit")
                check(row["cli_failures"] == failed and row["cli_result"] ==
                      ["Doctor result: " + ("ISSUES FOUND" if failed else "PASS")], "CLI")
        check(pair["test"]["wheel_exit"] == 1 and pair["test"]["failed"] == "test_parse_project_metadata"
              and "1 failed, 15 passed" in pair["test"]["wheel_summary"], "wheel layout")
        check(pair["test"]["code"] == 0 and pair["test"]["summary"].startswith("16 passed"),
              "test module")
        print(f"{host}: {size} -> {size+1} distributions, core-only exit 1 -> 0, "
              "with control 0 -> 0, source tests 16/16, installed tests 15/16")


if __name__ == "__main__":
    main()
