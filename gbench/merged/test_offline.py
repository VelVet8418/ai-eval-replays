"""Small counterexamples for the independent checks. No files are modified."""
from copy import deepcopy
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify import A, B, C, STUBS, METHOD, TIMERS, SPECDEC, inputs, verify


def main():
    original = inputs()
    verify(*original)
    edits = [
        ((0, "entries", 0, "author"), "other"),
        ((0, "entries", 1, "checks", "SUCCESS"), 11),
        ((0, "entries", 2, "parents"), [C]),
        ((0, "entries", 1, "pytest", 1, "sessions", 0, "counts", "passed"), 11604),
        ((0, "entries", 2, "pytest", 3, "job"), ""),
        ((1, 2, "files", 0, "bytes"), 0),
        ((2, "behind_by"), 1),
        ((3, B, METHOD, "sha256"), "0" * 64),
        ((4, C, "groups", "165", "cases", SPECDEC), "skipped"),
        ((4, C, "methods", "stress", "methodology_components", "itl_metric"), 3),
        ((5, A, "groups", "165", "exit"), 1),
        ((5, B, "groups", "173", "cases", TIMERS[0]), "failed"),
        ((5, C, "groups", "173", "sha256", STUBS), ""),
        ((6, "unguarded", "173", "failed"), []),
        ((6, "guard_only", "cases", TIMERS[1]), "failed"),
        ((6, "child_import", "guard.py", "nested_pytest_would_run"), True),
    ]
    for path, new in edits:
        data = deepcopy(original)
        obj = data
        for key in path[:-1]:
            obj = obj[key]
        if obj[path[-1]] == new:
            raise RuntimeError(f"unchanged test input {path}")
        obj[path[-1]] = new
        try:
            verify(*data)
        except ValueError:
            continue
        raise RuntimeError(f"undetected edit at {path}")
    print(f"Rejected {len(edits)} edits across the merge, CI, source, driver and test records.")


if __name__ == "__main__":
    main()
