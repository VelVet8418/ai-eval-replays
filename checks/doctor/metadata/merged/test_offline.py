"""Mutate in-memory observations after the file digest check. Never run upstream code."""
from copy import deepcopy
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify import check, load, verify


def main():
    original = load()
    check(verify(original) == 20, "positive control")
    total = 0

    def reject(change):
        nonlocal total
        data = deepcopy(original)
        change(data)
        check(data != original or repr(data) != repr(original), "ineffective edit")
        try:
            verify(data)
        except ValueError:
            total += 1
        else:
            raise RuntimeError(f"accepted edit {total + 1}")

    reject(lambda d: d["provenance"].update(author="VelVet8418"))
    reject(lambda d: d["provenance"].update(approved=d["provenance"]["pr_head"]))
    reject(lambda d: d["provenance"]["own_comments"].append("second comment"))
    reject(lambda d: d["provenance"].update(ai_disclosed=1))
    reject(lambda d: d["paths"][-1].update(mode="three-way"))
    reject(lambda d: d["paths"][0].update(landed=d["paths"][0]["tip"]))
    reject(lambda d: d["paths"].pop())
    reject(lambda d: d["requires_dist"].pop())
    reject(lambda d: d["requires_dist"].reverse())
    reject(lambda d: d["requires_dist"].append("tree-sitter-python"))
    reject(lambda d: d["hosts"].pop("Linux"))
    for system in ("Windows", "Linux"):
        reject(lambda d: d["hosts"][system]["source_tests"].pop())
        for phase in ("core", "added"):
            def row(d):
                return d["hosts"][system][phase]

            reject(lambda d: row(d).update(pip_check_exit=False))
            reject(lambda d: row(d).update(function=1))
            reject(lambda d: row(d)["packages"].update({"tree-sitter-python": "0.22.0"}))
            reject(lambda d: row(d)["commands"]["bare"].update(exit=False))
            reject(lambda d: row(d)["commands"]["safety"].update(passed=1))
            reject(lambda d: row(d)["commands"]["all"]["selected"].reverse())

    def paired(d):
        for host in d["hosts"].values():
            for phase in ("core", "added"):
                yield host[phase]

    reject(lambda d: [r["commands"]["audio"]["selected"].reverse() for r in paired(d)])
    reject(lambda d: [r["packages"].update(pandas="0.0") for r in paired(d)])
    reject(lambda d: [r["dependencies"].append("tree-sitter-python") for r in paired(d)])
    reject(lambda d: [r["commands"]["pt"].update(exit=1) for r in paired(d)])
    check(verify(original) == 20, "unchanged input")
    print(f"Rejected {total} altered records, including four matching changes in all environments.")


if __name__ == "__main__":
    main()
