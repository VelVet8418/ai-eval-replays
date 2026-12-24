"""Reject inconsistent records at the point where a scientific claim would change."""
from copy import deepcopy
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import docs
import verify


def exercise(fn, data, edits):
    fn(*data)
    for path, value in edits:
        changed = deepcopy(data)
        parent = changed
        for k in path[:-1]:
            parent = parent[k]
        if parent[path[-1]] == value:
            raise RuntimeError(f"no change at {path}")
        parent[path[-1]] = value
        try:
            fn(*changed)
        except ValueError:
            continue
        raise RuntimeError(f"unnoticed edit at {path}")
    return len(edits)


def main():
    a = exercise(verify.verify, verify.inputs(), [
        ((0, 2, "probes", "wrong_fallback", "passes"), False),
        ((0, 0, "probes", "original", "fixture"), []),
        ((0, 5, "parse"), True),
        ((1, "cases", "metadata_only", "original", "trace", 2), "project_stub"),
        ((1, "cases", "wheel", "original", "passed"), 16),
        ((1, "cases", "checkout_with_installed", "providers"), ["dist-info"]),
        ((1, "cases", "synthetic_without_pandas", "control", "target"), "failed"),
        ((2, 3, "controls", "test_wrong_fallback"), "failed"),
        ((2, 4, "controls", "test_isolated_wrong"), "passed"),
        ((2, 5, "declared"), 65),
        ((2, 5, "failed"), ["test_parse_project_metadata"]),
        ((3, "source_wheel_identical"), 377),
        ((3, "commit"), "other"),
    ])
    b = exercise(docs.compare, docs.load(), [
        ((6, "optional_import"), True),
        ((7, "pip_check_exit"), 1),
        ((6, "commands", 0, "selected", 10), "wrong"),
        ((7, "commands", 3, "selected", 110), "wrong"),
        ((6, "commands", 4, "exit"), 1),
        ((7, "metadata_sha256"), ""),
        ((0, 1, "job"), docs.load()[0][0]["job"]),
        ((0, 0, "log_sha256"), ""),
        ((2, 0, "audit", "imported_installed_package"), "false"),
        ((2, 0, "stderr_size"), None),
        ((5, 0, "matches_traced_names"), False),
        ((5, 1, "selected_count"), 5),
        ((0, 1, "lines", 2, "suite"), "audio"),
        ((0, 0, "sessions", 0, "counts", "failed"), 0),
        ((1, "cases", docs.HARNESS), "passed"),
        ((1, "matches", 0, 0), "28"),
        ((2, 2, "selected", 1), "different"),
        ((2, 3, "exit"), 1),
        ((2, 1, "audit", "events"), {"socket.connect": 1}),
        ((3, 0, "doctor_result"), ["FAIL"]),
        ((4, "cli", "safety", "trace", "bindings", 0, "loopback"), False),
        ((4, "cli", "audio", "traced_equal"), False),
        ((4, "cli", "pt", "plain", "n"), 19),
        ((4, "cli", "all", "trace", "calls"), {"gbench.cli._run": 1}),
    ])
    print(f"Rejected {a} dependency and {b} documentation edits.")


if __name__ == "__main__":
    main()
