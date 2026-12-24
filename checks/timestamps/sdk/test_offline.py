"""Negative controls for the #1691 replay, with no network or SDK dependency."""
from contextlib import redirect_stderr
import io
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import replay  # noqa: E402
import verify  # noqa: E402


def reject(name, fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError(f"Accepted {name}")


def altered(file, path, value):
    data = verify.read(file)
    node = data
    for part in path[:-1]:
        node = node[part]
    node[path[-1]] = value
    read = verify.read
    with patch.object(verify, "read", lambda name: data if name == file else read(name)):
        verify.verify()


def main():
    sdk = "src/claude_agent_sdk/_internal/sessions.py"
    controls = [
        ("sources.json", ["commits", "main"], "0" * 40),
        ("sources.json", ["files", "combined", sdk], "0" * 64),
        ("sources.json", ["changes", 2, "additions"], 33),
        ("sources.json", ["changes", 0, "sha"], "0" * 40),
        ("results.json", ["clock_ms"], 0),
        ("results.json", ["columns", 6], "lite1"),
        ("results.json", ["hosts", "Linux", "records", "head", "suite", "counts", "passed"], 187),
        ("results.json", ["hosts", "Windows", "records", "base", "new", "code"], 0),
        ("results.json", ["hosts", "Linux", "records", "main", "new", "failures", 0], "wrong"),
    ]
    for file, key, value in controls:
        reject(str(key), lambda: altered(file, key, value))
    # Change both paired trees, so a simple base/main or head/overlay equality check would miss it.
    pairs = [
        ("head", "combined", "1970-01-01T00:00:00Z", 1, 123000),
        ("head", "combined", "1970-01-01T00:00:00", 0, "OSError"),
        ("base", "main", "bad-date", 3, 1704067200000),
        ("head", "combined", "bad-date", 5, None),
        ("base", "main", "1970-01-01T00:00:00", 6, 0),
    ]
    for first, second, value, column, replacement in pairs:
        records = verify.read("results.json")["hosts"]["Windows"]["records"]
        for tree in (first, second):
            records[tree]["rows"][value][column] = replacement
        reject(f"{first} column {column}", lambda: verify.validate(records))
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        marker = root / "observed.json"
        marker.write_bytes(b"keep")
        bad = root / "base" / "LICENSE"
        bad.parent.mkdir()
        bad.write_bytes(b"changed")
        # A complete tree of deliberately wrong files should fail before an SDK is imported.
        for name in verify.inputs()["files"]["base"]:
            p = root / "base" / name
            p.parent.mkdir(parents=True, exist_ok=True)
            if not p.exists():
                p.write_bytes(b"changed")
        for args, phrase in [
            ([str(root), "--fetch"], "already exists"),
            ([str(root / "new"), "--inputs", folder], "SHA-256 mismatch"),
            ([str(root / "no-source")], "required"),
        ]:
            errors = io.StringIO()
            with patch.object(sys, "argv", ["replay.py", *args]), redirect_stderr(errors), \
                    patch.object(replay.urllib.request, "urlopen", side_effect=AssertionError("Network used")):
                try:
                    replay.main()
                except SystemExit as exc:
                    verify.check(exc.code == 2 and phrase in errors.getvalue(), "Unexpected refusal")
                else:
                    raise AssertionError("Invalid invocation succeeded")
        verify.check(marker.read_bytes() == b"keep" and bad.read_bytes() == b"changed", "Existing data changed")
    print(f"SDK #1691: {len(controls) + len(pairs)} edited records and 3 invalid commands rejected offline.")


if __name__ == "__main__":
    main()
