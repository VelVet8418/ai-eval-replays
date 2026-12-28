"""Check a pinned source ZIP and optionally exercise the seven patched tests."""

import argparse
from hashlib import sha1
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from verify import check, digest, load, signal_checks

SOURCE = "cd2ea654bf9bae89a4251207a3d66a171bb27a2031a6d8a8ed7672b239faff54"


def extract(source, wd):
    files = {}
    with zipfile.ZipFile(source) as z:
        check(sum(x.file_size for x in z.infolist()) < 45_000_000, "ZIP too large")
        roots = {n.split("/")[0] for n in z.namelist()}
        prefix = next(iter(roots)) + "/" if len(roots) == 1 else ""
        for entry in z.infolist():
            if entry.is_dir():
                continue
            name = entry.filename.removeprefix(prefix)
            dest = wd / name
            check(
                wd in dest.resolve().parents
                and ":" not in name
                and "\\" not in name
                and not set(name.split("/")) & {"", ".", ".."}
                and not dest.exists(),
                "unexpected path",
            )
            raw = z.read(entry)
            files[name] = sha1(b"blob %d\0" % len(raw) + raw).hexdigest()
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
    check(len(files) == 1342 and digest(files) == SOURCE, "wrong source ZIP")
    print("Verified 1342 source files.", flush=True)


def child():
    # Run on the patched tree only. The seven original cases end pytest on Windows.
    def offline(event, args):
        if event in ("socket.connect", "socket.bind", "socket.getaddrinfo"):
            host = args[0] if event == "socket.getaddrinfo" else args[1][0]
            if host not in ("localhost", "127.0.0.1", "::1", b"localhost", b"127.0.0.1"):
                raise RuntimeError("Local test only")

    sys.addaudithook(offline)
    work = Path.cwd()
    target = Path(sys.argv[2])
    sys.path[:0] = [str(work), *json.loads(sys.argv[3])]
    if os.name == "nt":
        dlls = [
            os.add_dll_directory(p)
            for p in sys.path
            if p.endswith("pywin32_system32") and Path(p).is_dir()
        ]
    import pytest
    import gbench

    check(Path(gbench.__file__).resolve() == work / "gbench/__init__.py", "import path")

    class Report:
        def __init__(self):
            self.passed = []

        def pytest_runtest_logreport(self, report):
            if report.when == "call" and report.passed:
                self.passed.append(report.nodeid)

    report = Report()
    ids = sys.argv[4:]
    code = pytest.main(
        [
            "-q",
            "-p",
            "no:cacheprovider",
            "-p",
            "pytest_asyncio.plugin",
            "-o",
            "asyncio_default_fixture_loop_scope=function",
            "--tb=short",
            *ids,
        ],
        plugins=[report],
    )
    check(int(code) == 0 and report.passed == ids, "seven targeted tests in the requested order")
    target.write_text(json.dumps(report.passed), encoding="utf8")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    p.add_argument("--run", action="store_true", help="execute patched test cases")
    p.add_argument("--rounds", type=int, choices=range(1, 11), default=10)
    p.add_argument("--site", type=Path, action="append", default=[])
    opts = p.parse_args()
    info = load("results.json")
    signal_checks(info)
    git = shutil.which("git")
    check(git, "Git is required")
    sites = [str(d.resolve()) for d in opts.site]
    with tempfile.TemporaryDirectory(prefix="gbench-signals-") as temp:
        td = Path(temp).resolve()
        wd = td / "tree"
        wd.mkdir()
        extract(opts.archive, wd)
        env = {
            k: os.environ[k]
            for k in ("PATH", "SYSTEMROOT", "COMSPEC", "WINDIR", "PATHEXT")
            if k in os.environ
        }
        for k in (
            "HOME",
            "TMP",
            "TEMP",
            "TMPDIR",
            "APPDATA",
            "LOCALAPPDATA",
            "USERPROFILE",
            "XDG_CACHE_HOME",
        ):
            env[k] = str(td)
        env.update(
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_CEILING_DIRECTORIES=str(td),
            PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
            PYTHONDONTWRITEBYTECODE="1",
            PYTHONUTF8="1",
            HF_HUB_OFFLINE="1",
            HF_DATASETS_OFFLINE="1",
            OPENBLAS_NUM_THREADS="1",
            GBENCH_SANDBOX="required",
            PYTHONPATH=os.pathsep.join([str(wd), *sites]),
        )
        args = [git, "-c", "core.autocrlf=false", "apply"]
        patch = HERE / "sigterm-handling.patch"
        subprocess.run([*args, "--check", patch], cwd=wd, env=env, check=True)
        print("The test patch applies.", flush=True)
        if not opts.run:
            return
        subprocess.run([*args, patch], cwd=wd, env=env, check=True)
        order = info["hosts"]["Windows"]["rounds"]
        for index, row in enumerate(order[: opts.rounds]):
            names = [info["targets"][i] for i, _ in row]
            log = td / f"observed-{index}.json"
            cmd = [sys.executable, "-I", "-B"] + (["-S"] if sys.flags.no_site else [])
            subprocess.run(
                [*cmd, "-X", "utf8", Path(__file__).resolve(), "_child", log, json.dumps(sites), *names],
                env=env,
                cwd=wd,
                timeout=600,
                check=True,
            )
            check(json.loads(log.read_bytes()) == names, "test record")
            print("Round", index + 1, "passed.", flush=True)


if __name__ == "__main__":
    if sys.argv[1:2] == ["_child"]:
        child()
    else:
        main()
