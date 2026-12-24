"""One fresh interpreter per SDK version and exercise. Launched by replay.py."""
import hashlib
from importlib import metadata
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify import AWARE, BAD, LOCAL, NOW, SECOND, TREES, check, inputs  # noqa: E402


def native():
    from claude_agent_sdk._internal import sessions as sessions
    from claude_agent_sdk._internal.session_summary import fold_session_summary

    key = {"project_key": "fake", "session_id": "11111111-1111-4111-8111-111111111111"}

    def user(ts):
        return {"type": "user", "timestamp": ts, "message": {"role": "user", "content": "hello"}}

    def capture(fn):
        try:
            return fn()
        except (OSError, ValueError, OverflowError) as exc:
            return type(exc).__name__

    def lite(text):
        info = sessions._parse_session_info_from_lite(key["session_id"], sessions._jsonl_to_lite(text, 1))
        return info.created_at

    def fold(entries, prev=None):
        return fold_session_summary(prev, key, entries)

    rows = {}
    second = user(SECOND)
    with patch.object(sessions, "time", SimpleNamespace(time=lambda: NOW / 1000)):
        for ts in LOCAL + AWARE + BAD:
            first = [user(ts)]
            pair = first + [second]
            one = sessions._entries_to_jsonl(first)
            two = sessions._entries_to_jsonl(pair)
            rows[ts] = [
                capture(lambda: lite(one)),
                capture(lambda: sessions._mtime_from_jsonl_tail(one)),
                capture(lambda: fold(first)["data"].get("created_at")),
                capture(lambda: lite(two)),
                capture(lambda: fold(pair)["data"].get("created_at")),
                capture(lambda: fold([second], fold(first))["data"].get("created_at")),
                capture(lambda: sessions._mtime_from_jsonl_tail(two)),
            ]
    return rows


def upstream(tree, mode):
    from collections import Counter
    import pytest

    events = []

    class Reporter:
        def pytest_runtest_logreport(self, report):
            if report.when == "call" or report.outcome != "passed":
                events.append((report.nodeid, report.outcome))

    args = ["-p", "no:cacheprovider", "-p", "anyio.pytest_plugin", "--tb=short", "-q"]
    if mode == "new":
        args += ["head/tests/test_session_summary.py", "-k",
                 "timestamp_outside_platform_range or jsonl_tail_preserves_epoch_zero"]
    else:
        args += [tree + "/tests/test_session_summary.py", tree + "/tests/test_sessions.py"]
    code = pytest.main(args, plugins=[Reporter()])
    return {
        "dependencies": {k: metadata.version(k) for k in ("pytest", "anyio", "trio", "mcp")},
        "code": int(code),
        "counts": dict(Counter(status for _, status in events)),
        "failures": [node for node, status in events if status != "passed"],
    }


def main():
    import os

    root, tree, mode = sys.argv[1:]
    check(tree in TREES and mode in ("native", "new", "suite"), "Unknown exercise")
    root = Path(root).resolve()
    report = Path.cwd() / "record.json"
    check(report.parent == root / "runs" / tree / mode, "Use replay.py")
    os.chdir(root)
    manifest = inputs()
    for key in {tree, "head"}:
        for name, sha in manifest["files"][key].items():
            check(hashlib.sha256((root / key / name).read_bytes()).hexdigest() == sha, f"Changed file {name}")
    src = root / tree / "src"
    sys.path.insert(0, str(src))
    import claude_agent_sdk

    check(src in Path(claude_agent_sdk.__file__).resolve().parents, "Wrong SDK import")
    data = native() if mode == "native" else upstream(tree, mode)
    with report.open("x", encoding="utf8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
