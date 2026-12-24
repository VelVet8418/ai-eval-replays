"""CPU replay for anthropics/claude-agent-sdk-python #1691."""

import argparse
import ast
import hashlib
import json
import platform
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

FILES = {
    "a1ee244-session_summary.txt": "358027a03882b497c48c331332aff5a119ce113005dd0a3abfae93259aba18a9",
    "a1ee244-sessions.txt": "b985bf0363201ec8e0e0407351a42b6ae76cf3d1860358b0e830b5ce22c7d2ed",
    "b07a331-sessions.txt": "e988d8d9e2bc81865322cee90151ea3a0f458e4e2f932f4de6467b21c80e2b78",
}
CLOCK = 123000
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
ISO = "_iso_to_epoch_ms"
TAIL = "_mtime_from_jsonl_tail"


def load(folder, filename, names):
    raw = (folder / filename).read_bytes()
    if hashlib.sha256(raw).hexdigest() != FILES[filename]:
        raise ValueError(f"Source hash mismatch for {filename}")
    nodes = [node for node in ast.parse(raw).body
             if isinstance(node, ast.FunctionDef) and node.name in names]
    if [n.name for n in nodes] != names:
        raise ValueError("Unexpected source structure")
    scope = dict(datetime=datetime, json=json, Any=Any,
                 time=SimpleNamespace(time=lambda: CLOCK / 1000))
    exec(compile(ast.Module(nodes, []), filename, "exec"), scope)
    return scope


def paths(folder):
    old = load(folder, "a1ee244-session_summary.txt", [ISO])
    tail = load(folder, "a1ee244-sessions.txt", [TAIL])
    new = load(folder, "b07a331-sessions.txt", [ISO, TAIL])
    return [(old[ISO], tail[TAIL]), (new[ISO], new[TAIL])]


def call(fn, value):
    try:
        return fn(value)
    except (ValueError, OSError, OverflowError) as error:
        return type(error).__name__


def require(match):
    if not match:
        raise AssertionError("Unexpected timestamp behavior")


def replay(checks, text):
    record = json.dumps({"timestamp": text}) + "\n"
    return [[call(iso, text), call(tail, record)] for iso, tail in checks]


def native(checks):
    rows = {}
    for year in (1, 2, 1600, 1900, 1969, 1970, 2004, 2026, 2038, 3000, 3001, 3002, 9999):
        for ending in ("", "Z"):
            text = f"{year:04d}-01-01T00:00:00{ending}"
            old, new = replay(checks, text)
            if isinstance(old[0], str):
                require(old[0] == old[1] and new == [None, CLOCK] and not ending)
            else:
                require(old == new)
            if ending:
                expected = (datetime(year, 1, 1, tzinfo=timezone.utc) - EPOCH).days * 86400000
                require(new == [expected, expected])
            rows[text] = {"base": old, "pr": new}
    return {"system": platform.system(), "python": platform.python_version(),
            "rows": rows, "clock_ms": CLOCK}


def precision(checks):
    rows = {}
    for second in (-2, 0, 1, 2**30 - 1, 2**30, 1767225600, 2**31 - 1, 2**31):
        start = EPOCH + timedelta(seconds=second)
        actual = []
        for ms in range(1000):
            instant = start + timedelta(milliseconds=ms)
            expected = second * 1000 + ms
            for offset in (0, 330, -420):
                local = instant.astimezone(timezone(timedelta(minutes=offset)))
                text = local.isoformat(timespec="milliseconds").replace("+00:00", "Z")
                old, new = replay(checks, text)
                require(old == new and old[0] == old[1])
                if offset == 0:
                    require(abs(new[0] - expected) <= 1)
                    actual.append(new[0])
                else:
                    require(actual[-1] == new[0])
        rows[start.isoformat()] = {
            "off_by_one_ms": sum(x != second * 1000 + i for i, x in enumerate(actual)),
            "adjacent_ties": sum(x == y for x, y in zip(actual, actual[1:])),
            "first_four_ms": actual[:4],
        }
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    checks = paths(args.folder)
    data = {"native": native(checks), "precision": precision(checks)}
    if args.check:
        recorded = json.loads(Path(__file__).with_name("windows.json").read_bytes())
        require(data["precision"] == recorded["precision"])
    print(json.dumps(data, indent=2))


if __name__ == "__main__":
    main()
