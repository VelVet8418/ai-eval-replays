"""Audit the saved full-install observations without installing or executing gbench."""
import hashlib
import json
from pathlib import Path
import re

BASE = Path(__file__).resolve().parent
TREE = "tree-sitter-python"
FAIL = "[FAIL] tree-sitter-python is not installed."


def check(ok, label):
    if not ok:
        raise ValueError(label)


def load(name, sha):
    content = (BASE / name).read_bytes()
    check(hashlib.sha256(content).hexdigest() == sha, name)
    return json.loads(content)


def main():
    raw = load("whole.json", "fd194dea6fdf29b41f74a47f3d9712c595d53030ddffd90e7bd828d0270b2f42")
    declarations = load("declarations.json", "d7f9b6ca9ceefa0ef2b6d30c9c74f4309c90291c0c0553f9bb7283bbb854fee4")
    rows = declarations["installed"]
    selected = [s for s in rows if not re.search(r";\s*extra\s*==", s)]
    optional = [s for s in selected if 'extra == "evals"' in s]
    check(len(rows) == 65 and len(selected) == 11 and len(optional) == 1, "marker counts")
    check(optional[0].startswith(TREE + "==0.21.0; (") and optional[0].endswith(' and extra == "evals"'),
          "conditional extra")
    names = [re.match(r"[a-zA-Z0-9_.-]+", s)[0] for s in selected]
    check(names[:-1] == [s.split(">")[0] for s in declarations["source"]], "ten core declarations")
    check(set(raw) == {"Windows", "Linux"}, "hosts")
    for host, count in (("Windows", 43), ("Linux", 42)):
        record = raw[host]
        wheel = record["build"]
        check(wheel["wheel"] == "gbench-0.7.1-py3-none-any.whl" and wheel["files"] == 385, "wheel")
        a, b = record["only_core"], record["plus_optional"]
        check(len(a["distributions"]) == count and TREE not in a["distributions"], "core inventory")
        check(b["distributions"] == {**a["distributions"], TREE: "0.21.0"}, "one package change")
        for observed, present in ((a, False), (b, True)):
            installed = {re.sub(r"[-_.]+", "-", k.lower()): v for k, v in observed["distributions"].items()}
            lines = [f"[ OK ] {name} {installed[name.lower()]}" for name in names[:-1]]
            lines.append(f"[ OK ] {TREE} 0.21.0" if present else FAIL)
            check(observed["output"] == lines and observed["function"] is present, "function return and output")
            check(observed["declared_count"] == len(rows) and observed["selected_count"] == len(selected), "counts")
            check(observed["pip_check_exit"] == 0 and observed["cli_exit"] == int(not present), "exit status")
            check(observed["cli_failures"] == ([] if present else [FAIL]), "failure diagnostics")
            check(observed["cli_result"] == ["Doctor result: " + ("PASS" if present else "ISSUES FOUND")], "result")
        print(f"{host}: {count} -> {count + 1} distributions, uv pip check 0 -> 0, gbench --doctor 1 -> 0")


if __name__ == "__main__":
    main()
