"""Alter one recorded fact at a time in a disposable copy."""
from pathlib import Path
import json
import shutil
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parent


def exercise():
    mutations = [
        ("evidence/gbench/matrix-after.json", (0, "refused"), False),
        ("evidence/gbench/matrix-before.json", (0, "unique"), 2),
        ("evidence/gbench/paths-original.json", ("exit",), 0),
        ("evidence/submission/windows-receipt.json", ("head",), "0" * 40),
        ("evidence/submission/merge.json", ("checks", "policy", "code"), 1),
        ("evidence/submission/actions-runs.json", ("runs", 0, "conclusion"), "success"),
        ("evidence/fs-update/integration.json", ("placement_trees", "merge"), "1" * 40),
        ("evidence/fs-update/focus-windows.json", ("trials", 3, "exit"), 0),
        ("replay/sdk-use/merged-records.json", ("rows", 0, "aggregate", 2), 0),
        ("replay/sdk-use/revisions.json", ("author",), "unattributed"),
        ("evidence/label-study/result.json", ("paired", "unparsed"), 0),
        ("evidence/label-study/plan.json", ("batches", 0, "prompt"), "edited"),
    ]
    with tempfile.TemporaryDirectory() as td:
        folder = Path(td) / "check"
        # Ignore user caches and any external sources restored after download.
        shutil.copytree(root, folder, ignore=shutil.ignore_patterns(
            "node_modules", "env", "*.zip", "*.pyc", "__pycache__", ".git", ".venv"))

        def invoke(reject=False):
            p = subprocess.run([sys.executable, "-I", "-B", "-S", "-X", "utf8", "verify.py"],
                               capture_output=True, cwd=folder, timeout=60)
            if reject:
                if p.returncode != 1 or b"AssertionError" not in p.stderr:
                    raise RuntimeError(("Unexpected response to modified input", file, p.returncode, p.stderr[-340:]))
            elif p.returncode:
                raise RuntimeError(p.stderr[-400:])

        invoke()
        for file, path, value in mutations:
            dest = folder / file
            original = dest.read_bytes()
            obj = current = json.loads(original)
            for part in path[:-1]:
                current = current[part]
            if current[path[-1]] == value:
                raise ValueError("Mutation must actually change a value")
            current[path[-1]] = value
            dest.write_text(json.dumps(obj), encoding="utf8")
            invoke(True)
            dest.write_bytes(original)
        patch = folder / "patches" / "merge-output-names.patch"
        original = patch.read_bytes()
        patch.write_bytes(original + b"\n")
        invoke(True)
        patch.write_bytes(original)
        invoke()
        print(f"{len(mutations) + 1} altered records rejected. Clean inputs passed before and after.")


if __name__ == "__main__":
    exercise()
