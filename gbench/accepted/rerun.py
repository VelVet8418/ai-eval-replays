"""Verify pinned upstream ZIPs. Add --run to execute their selected tests in temporary copies."""
import argparse
import hashlib
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
audit = runpy.run_path(str(HERE / "verify.py"))
check, read, digest = (audit[k] for k in ("check", "read", "digest"))


def inspect(archive, doc):
    paths = {}
    check(sum(info.file_size for info in archive.infolist()) < 200_000_000, "unexpected archive size")
    for item in archive.infolist():
        if item.is_dir():
            continue
        prefix, sep, name = item.filename.partition("/")
        check(sep and prefix.startswith("gbench-") and ":" not in name and "\\" not in name
              and all(part not in {"", ".", ".."} for part in name.split("/")), "archive path")
        check(name not in paths, "duplicate file")
        data = archive.read(item)
        paths[name] = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
    matches = [name for name, rev in doc["revisions"].items()
               if len(paths) == rev["file_count"] and digest(paths) == rev["path_blob_sha256"]]
    check(len(matches) == 1, "source files do not match a recorded revision")
    rev = matches[0]
    prefix = "gbench-" + doc["revisions"][rev]["commit"] + "/"
    check(all(i.filename.startswith(prefix) for i in archive.infolist()), "source prefix")
    for number, pr in doc["merges"].items():
        key = {"before" + number: "parent", "merge" + number: "merge", "main": "later"}.get(rev)
        if key:
            check(all(paths[name] == blobs[key] for name, blobs in pr["files"].items()), "PR file IDs")
    print(rev, len(paths), "source blobs verified", flush=True)
    return rev, prefix, paths


def child():
    import json
    sites = json.loads(sys.argv[2])
    sys.path[:0] = [os.getcwd(), *sites]

    def local(event, args):
        if event in ("socket.connect", "socket.bind", "socket.getaddrinfo"):
            addr = args[0] if event == "socket.getaddrinfo" else args[1]
            host = addr[0] if isinstance(addr, tuple) else addr
            check(host in ("localhost", "127.0.0.1", "::1", b"localhost", b"127.0.0.1"), "local only")

    sys.addaudithook(local)
    import gbench
    check(Path(gbench.__file__).resolve() == Path.cwd() / "gbench/__init__.py", "gbench import")
    sys.argv = sys.argv[3:]
    if sys.argv[0] != "pytest":
        runpy.run_path(sys.argv[0], run_name="__main__")
        return
    import pytest
    cases = {}

    class Report:
        def pytest_runtest_logreport(self, report):
            if report.when == "call" or report.failed or report.skipped:
                check(report.nodeid not in cases, "duplicate pytest report")
                cases[report.nodeid] = report.outcome

    status = pytest.main(["-q", "-rs", "-p", "no:cacheprovider", "-p", "pytest_asyncio.plugin",
                          "-o", "asyncio_default_fixture_loop_scope=function", "--tb=short",
                          "--disable-warnings", *sys.argv[2:]], plugins=[Report()])
    Path(sys.argv[1]).write_text(json.dumps(cases), encoding="utf-8")
    raise SystemExit(status)


def execute(doc, rev, tree, sites):
    import json
    tmp = tree.parent
    env = {k: v for k, v in os.environ.items() if k.upper() in
           ("PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "LANG", "PATHEXT")}
    for k in ("USERPROFILE", "HOME", "LOCALAPPDATA", "APPDATA", "TMPDIR", "TEMP", "TMP",
              "XDG_CACHE_HOME", "HF_HOME"):
        env[k] = str(tmp)
    env.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", HF_HUB_OFFLINE="1", HF_DATASETS_OFFLINE="1",
               GBENCH_SANDBOX="required", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
               GIT_ALLOW_PROTOCOL="file", OPENBLAS_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
    host = {"win32": "Windows", "linux": "Linux"}.get(sys.platform)
    check(host, "recorded hosts are Windows and Linux")
    for section in ("synthetic", "pytest"):
        for key, expected in doc[section][host].items():
            if not key.startswith(rev + "-"):
                continue
            result = tmp / (key + ".json")
            if section == "pytest":
                args = ["pytest", result, *expected["selection"]]
            else:
                driver = key.split("-")[1] + ".py"
                args = [audit["DEC25"] / "replay" / "gbench" / driver, result]
            code = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", Path(__file__).resolve(),
                                   "--child", json.dumps(sites), *args], cwd=tree, timeout=900, env=env).returncode
            check(code == expected.get("exit", 0), "unexpected exit in " + key)
            record = read(result)
            if section == "pytest":
                check(record == expected["cases"], "different pytest outcomes in " + key)
            else:
                check(digest(record) == expected["canonical_sha256"], "different observations in " + key)
            print(key, len(record), "observations match", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path, nargs="+", help="local GitHub source ZIP files")
    parser.add_argument("--run", action="store_true", help="execute the selected upstream tests and probes")
    parser.add_argument("--site", type=Path, action="append", default=[],
                        help="optional trusted directory of extra installed Python packages")
    opts = parser.parse_args()
    check(__debug__, "assertions required")
    doc = read(HERE / "evidence.json")
    audit["verify"](doc, audit["reference"]())
    check(all(p.is_dir() for p in opts.site), "missing package directory")
    sites = [str(p.resolve()) for p in opts.site]
    for source in opts.archives:
        with zipfile.ZipFile(source) as archive:
            rev, prefix, paths = inspect(archive, doc)
            if not opts.run:
                continue
            with tempfile.TemporaryDirectory() as td:
                tree = Path(td).resolve() / "source"
                for name in paths:
                    target = tree / name
                    check(tree in target.resolve().parents, "path outside temporary tree")
                    target.parent.mkdir(parents=True, exist_ok=True)
                    item = archive.getinfo(prefix + name)
                    with target.open("xb") as out:
                        out.write(archive.read(item))
                    if item.external_attr >> 16 & 0o111:
                        target.chmod(0o755)
                execute(doc, rev, tree, sites)


if __name__ == "__main__":
    child() if sys.argv[1:2] == ["--child"] else main()
