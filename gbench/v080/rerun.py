"""Check the pinned gbench ZIP. With --run, replay probes in disposable directories."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
audit = runpy.run_path(str(HERE / "verify.py"))
edges = runpy.run_path(str(HERE / "edges.py"))
reg = runpy.run_path(str(HERE / "regressions.py"))
require, canonical, read, equal = [audit[k] for k in ("require", "canonical", "read", "equal")]
BLOBS = "29726091b5e767c74fd21d0c2fdba8426676419f0596999816570c538bc923cb"


def extract(source, wd):
    objects = {}
    with zipfile.ZipFile(source) as z:
        require(sum(i.file_size for i in z.infolist()) < 45_000_000, "archive size")
        prefixes = {n.split("/")[0] for n in z.namelist()}
        prefix = next(iter(prefixes)) + "/" if len(prefixes) == 1 else ""
        for item in z.infolist():
            if item.is_dir():
                continue
            name = item.filename.removeprefix(prefix)
            dest = wd / name
            require(":" not in name and "\\" not in name and wd in dest.resolve().parents
                    and not set(name.split("/")) & {"", ".", ".."} and not dest.exists(), "filename")
            data = z.read(item)
            objects[name] = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
            dest.parent.mkdir(exist_ok=True, parents=True)
            dest.write_bytes(data)
    require(len(objects) == 1339 and hashlib.sha256(canonical(objects)).hexdigest() == BLOBS,
            "expected all 1339 source blobs from " + audit["REV"])


def child():
    def offline(event, args):
        if event in ("socket.connect", "socket.bind", "socket.getaddrinfo"):
            addr = args[0] if event == "socket.getaddrinfo" else args[1]
            host = addr[0] if isinstance(addr, tuple) else addr
            require(host in ("127.0.0.1", "::1", "localhost", b"127.0.0.1", b"localhost"), "local only")

    sys.addaudithook(offline)
    sys.path[:0] = [os.getcwd(), *json.loads(sys.argv[2])]
    import gbench
    require(Path(gbench.__file__).resolve() == Path.cwd() / "gbench/__init__.py", "import path")
    sys.argv = sys.argv[3:]
    if sys.argv[0] == "native":
        import pytest

        class Log:
            def __init__(self):
                self.rows = {}

            def pytest_runtest_logreport(self, report):
                if report.when == "call" or report.failed or report.skipped:
                    self.rows[report.nodeid] = report.outcome

        target = Path(sys.argv[1])
        capture = Log()
        code = pytest.main(["-q", "-p", "no:cacheprovider", "-p", "pytest_asyncio.plugin",
                            "-o", "asyncio_default_fixture_loop_scope=function", "--tb=short",
                            "tests/test_shard_native_suites.py"], plugins=[capture])
        require(code in (0,1) and int(code) == int("failed" in capture.rows.values()), "native exit")
        target.write_text(json.dumps(capture.rows), encoding="utf-8")
    else:
        runpy.run_path(sys.argv[0], run_name="__main__")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--run", action="store_true", help="execute the verified upstream sources")
    parser.add_argument("--site", type=Path, action="append", default=[], help="trusted package directory")
    parser.add_argument("--native-seed", type=Path, help="optional pinned MultiPL-E chat_completions.py")
    opts = parser.parse_args()
    if opts.native_seed and not opts.run:
        parser.error("--native-seed requires --run")
    audit["verify"]()
    edges["verify"]()
    jobs = reg["verify"](reg["read"]())
    git = shutil.which("git")
    require(git is not None, "Git is required")
    sites = [str(d.resolve()) for d in opts.site]
    with tempfile.TemporaryDirectory() as folder:
        td = Path(folder).resolve()
        wd = td / "src"
        wd.mkdir()
        extract(opts.archive, wd)
        print("All source objects match.", flush=True)
        env = {k:os.environ[k] for k in ("SYSTEMROOT","WINDIR","COMSPEC","PATH") if k in os.environ}
        for k in ("HOME","USERPROFILE","TMPDIR","TEMP","TMP","LOCALAPPDATA","APPDATA","HF_HOME","XDG_CACHE_HOME"):
            env[k] = str(td)
        env.update(HF_HUB_OFFLINE="1", HF_DATASETS_OFFLINE="1", GBENCH_SANDBOX="required",
                   GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_CEILING_DIRECTORIES=str(td),
                   OPENBLAS_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
        if opts.native_seed:
            raw = opts.native_seed.read_bytes()
            require(hashlib.sha256(raw).hexdigest() ==
                    "604b7afc237ae416e02c97166759b3a56667ad76bd214f6799fcd1d3cfbef29f", "seed input")
            cache = td / "seed/multipl_e"
            cache.mkdir(parents=True)
            (cache / "chat_completions-3025a531af74.py").write_bytes(raw)
            env.update(GBENCH_TEST_CACHE_SEED=str(td / "seed"), PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
        for study, patch in [("trace","missing-traces.patch"), ("edge","missing-traces.patch"),
                             ("sources","source-index.patch"), ("native","mount-paths.patch")]:
            args = [git, "-c", "core.autocrlf=false", "apply"]
            subprocess.run([*args, "--check", HERE/patch], cwd=wd, env=env, check=True)
            if not opts.run or (study == "native" and not opts.native_seed):
                print(patch, "applies")
                continue
            for when in ("before","after"):
                if when == "after":
                    subprocess.run([*args, HERE/patch], cwd=wd, env=env, check=True)
                key = when + "-" + study
                target = td / (key + ".json")
                subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", Path(__file__).resolve(),
                                "_child", json.dumps(sites),
                                "native" if study == "native" else HERE/(study + "_probe.py"), target],
                               cwd=wd, env=env, timeout=780, check=True)
                if study == "native":
                    host = "Windows" if os.name == "nt" else "Linux"
                    expected = jobs[host]["base-native" if when == "before" else "247-native"]
                else:
                    expected = edges["read"](key) if study == "edge" else read(key)
                equal(json.loads(target.read_bytes()), expected, key)
                print(key, "matched", flush=True)
            subprocess.run([*args, "--reverse", HERE/patch], cwd=wd, env=env, check=True)


if __name__ == "__main__":
    if sys.argv[1:2] == ["_child"]:
        child()
    else:
        main()
