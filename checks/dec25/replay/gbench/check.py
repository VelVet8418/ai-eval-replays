"""Replay the CLI and the complete registry matrix on a disposable source tree."""

from pathlib import Path
import os, sys, tempfile, subprocess, json, hashlib

here = Path(__file__).resolve().parent
base = here.parents[1]
sys.path.insert(0, str(here.parent))
from patchwork import apply, prepare, git

if not __debug__:
    raise SystemExit("Assertions are required.")
launch = """
import sys,runpy,os
from pathlib import Path
def offline(event,args):
    if event in ('socket.connect','socket.getaddrinfo','socket.bind'):
        host=args[0] if event=='socket.getaddrinfo' else args[1][0]
        if host not in ('localhost','127.0.0.1','::1'):raise RuntimeError('offline replay only')
sys.addaudithook(offline)
sys.path.insert(0,os.getcwd())
import gbench
assert Path(gbench.__file__).resolve()==Path.cwd()/'gbench/__init__.py'
sys.argv=sys.argv[1:]
if sys.argv[0]=='pytest':
    import pytest,json
    class Recorder:
        values={}
        def pytest_runtest_logreport(self,report):
            if report.when=='call' or report.failed or report.skipped:self.values[report.nodeid]=report.outcome
    reporter=Recorder()
    code=pytest.main(['-p','no:cacheprovider','-p','pytest_asyncio.plugin','-o','asyncio_default_fixture_loop_scope=function','-q','--disable-warnings','--tb=short',*sys.argv[2:]],plugins=[reporter])
    Path(sys.argv[1]).write_text(json.dumps(reporter.values),encoding='utf-8')
    raise SystemExit(code)
else:runpy.run_path(sys.argv[0],run_name='__main__')
"""
with tempfile.TemporaryDirectory() as td:
    tmp = Path(td)
    tree = tmp / "repo"
    prepare(tree, "gbench-all")
    env = {
        k: v
        for k, v in os.environ.items()
        if k.upper()
        in ("PATH", "WINDIR", "SYSTEMROOT", "COMSPEC", "LANG", "VIRTUAL_ENV")
    }
    for k in (
        "HOME",
        "USERPROFILE",
        "TEMP",
        "TMP",
        "TMPDIR",
        "HF_HOME",
        "APPDATA",
        "LOCALAPPDATA",
        "XDG_CACHE_HOME",
    ):
        env[k] = td
    env.update(
        HF_HUB_OFFLINE="1",
        HF_DATASETS_OFFLINE="1",
        GBENCH_SANDBOX="required",
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONUTF8="1",
        OPENBLAS_NUM_THREADS="1",
        GIT_ALLOW_PROTOCOL="file",
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
    )
    env.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONNOUSERSITE="1")

    def validate(label, where):
        record = json.loads(
            (base / "evidence/submission" / (label + ".json")).read_bytes()
        )
        actual = {
            p: hashlib.sha256((where / p).read_bytes()).hexdigest()
            for p in record["files"]
        }
        assert record["files"] == actual
        if "--tests" not in sys.argv:
            return
        wanted = record["checks"]["targeted"]["cases"]
        target = tmp / (label + "-out.json")
        selection = (
            ["tests/test_run_directories_merge_and_license_headers.py"]
            if label == "merge"
            else json.loads(
                (base / "evidence/gbench/paths-portable.json").read_bytes()
            )["selection"]
        )
        cmd = [
            sys.executable,
            "-I",
            "-B",
            "-X",
            "utf8",
            "-c",
            launch,
            "pytest",
            str(target),
            *selection,
        ]
        result = subprocess.run(
            cmd, cwd=where, env=env, timeout=720, capture_output=True
        )
        if result.returncode:
            raise RuntimeError(
                (result.stdout + result.stderr).decode("utf8", "replace")[-1400:]
            )
        assert json.loads(target.read_bytes()) == wanted
        print(label, len(wanted), "targeted results match", flush=True)

    for state in ("before", "after"):
        if state == "after":
            apply(tree, base / "patches/merge-output-names.patch")
            validate("merge", tree)
        for script, prefix in [("probe", ""), ("matrix", "matrix-")]:
            name = prefix + state + ".json"
            output = tmp / name
            p = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    "-X",
                    "utf8",
                    "-c",
                    launch,
                    str(here / (script + ".py")),
                    str(output),
                ],
                cwd=tree,
                env=env,
                timeout=600,
                check=True,
            )
            expected = json.loads((base / "evidence/gbench" / name).read_bytes())
            assert json.loads(output.read_bytes()) == expected, name
            print(name, len(expected), "matches", flush=True)
    separate = tmp / "paths"
    prepare(separate, "gbench-all")
    apply(separate, base / "patches/windows-fixture-paths.patch")
    validate("windows", separate)
    apply(tree, base / "patches/windows-fixture-paths.patch")
    print(
        "All replay records match. Both submitted file sets match separately and both patches apply together."
    )
