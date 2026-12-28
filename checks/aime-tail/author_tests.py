"""Check the 12 cases supplied with PR 437 on each of the three local variants."""

from pathlib import Path
import hashlib
import json
import os
import sys
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from rerun import check, read_inputs, materialize, VARIANTS

LAUNCH = """
import os
from pathlib import Path
import sys
import json
sys.path.insert(0, os.getcwd())
if len(sys.argv)>1:
    sys.path.insert(1,sys.argv[1])
import pytest
class Journal:
    def __init__(self):
        self.verdicts = {}
    def pytest_runtest_logreport(self, report):
        if report.when == "call" or report.failed or report.skipped:
            self.verdicts[report.nodeid]=report.outcome
record=Journal()
status=pytest.main(["-q", "-p", "no:cacheprovider", "--disable-warnings", "--tb=short",
                    "tests/unit/test_aime_tail_numbers.py"], plugins=[record])
Path("run.json").write_text(json.dumps({"exit":int(status), "cases":record.verdicts,
                          "pytest":pytest.__version__, "python":sys.version.split()[0]}))
sys.exit(status)
"""


def run(sources, file, site):
    tree = read_inputs(sources)
    meta = json.loads((HERE / "tests.json").read_bytes())
    tests = (sources / "di437" / meta["path"]).read_bytes()
    check(hashlib.sha1(b"blob %d\0" % len(tests) + tests).hexdigest() == meta["blob"], "test blob")
    records = {}
    for kind in VARIANTS:
        with tempfile.TemporaryDirectory(prefix="tail-tests-") as tmp:
            wd = Path(tmp).resolve()
            materialize(tree, wd, kind)
            p = wd / meta["path"]
            p.parent.mkdir(parents=True)
            p.write_bytes(tests)
            env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "COMSPEC") if k in os.environ}
            for key in ("HOME", "USERPROFILE", "TMP", "TEMP", "TMPDIR"):
                env[key] = str(wd)
            env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
            cmd = [sys.executable, "-I", "-B", "-X", "utf8"]
            if site:
                cmd += ["-S"]
            cmd += ["-c", LAUNCH]
            if site:
                cmd.append(str(site))
            cp = subprocess.run(cmd, cwd=wd, env=env, capture_output=True, timeout=180)
            if not (wd / "run.json").exists():
                raise RuntimeError((cp.stdout + cp.stderr).decode("utf8", "replace")[-950:])
            rec = json.loads((wd / "run.json").read_bytes())
            check(rec["exit"] == cp.returncode == int(kind == "base"), kind)
            check(len(rec["cases"]) == 12, "incomplete collection")
            print(kind, rec["pytest"], sum(v == "passed" for v in rec["cases"].values()), "/ 12")
            records[kind] = rec
    file.write_text(
        json.dumps(records, sort_keys=True, separators=(",", ":")) + "\n", "utf8", newline="\n"
    )


if __name__ == "__main__":
    run(
        Path(sys.argv[1]).resolve(),
        Path(sys.argv[2]),
        Path(sys.argv[3]).resolve() if len(sys.argv) > 3 else None,
    )
