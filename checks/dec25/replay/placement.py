"""Optional 3FS placement reproduction. Fetch explicitly or supply a local Git repository."""

from pathlib import Path
import argparse, hashlib, io, json, os, subprocess, sys, tempfile, zipfile

if not __debug__:
    raise SystemExit("Run without -O.")
records = Path(__file__).resolve().parents[1] / "evidence/fs-update"
expected = json.loads((records / "integration.json").read_bytes())


def git(*args):
    return subprocess.check_output(
        [
            "git",
            "-C",
            str(repo),
            "-c",
            "core.autocrlf=false",
            "-c",
            "core.abbrev=7",
            "-c",
            "diff.mnemonicPrefix=false",
            *args,
        ],
        env=git_env,
        timeout=600,
    )


def sha(b):
    return hashlib.sha256(b).hexdigest()


def rev(key):
    return git("rev-parse", key).decode().strip()


def stage():
    branch = expected["target"]
    head = expected["head"]
    base = rev(head + "^")
    assert branch == "20e7166e210ee281e4a9994f148545c1e6a21006"
    assert head == "484f321937d1bb0f50d278e30967e8fb473f1c4f"
    assert base == git("merge-base", branch, head).decode().strip()
    merged = git("merge-tree", "--write-tree", branch, head).decode().strip()
    scope = "deploy/data_placement"
    trees = {
        k: rev(c + ":" + scope)
        for k, c in dict(base=base, target=branch, pr=head, merge=merged).items()
    }
    assert trees["base"] == trees["target"] and trees["merge"] == trees["pr"]
    submitted = git("diff", "--binary", base, head, "--", scope)
    assert submitted == git("diff", "--binary", branch, merged, "--", scope)

    def diff(a, b):
        return git("diff", "--name-only", a, b).decode().splitlines()

    delta = diff(base, branch)
    changed = diff(base, head)
    assert (
        not set(changed) & set(delta)
        and diff(branch, merged) == changed
        and len(changed) == 2
    )
    ids = git("rev-list", base + ".." + branch).decode().splitlines()
    data = dict(
        repo="deepseek-ai/3FS",
        number=539,
        base=base,
        head=head,
        target=branch,
        combined_tree=merged,
        placement_trees=trees,
        behind=len(ids),
        new_on_target=ids,
        changed_on_target=delta,
        changed_on_pr=changed,
        git_diff_sha256=sha(submitted),
    )
    bundle = io.BytesIO()
    with zipfile.ZipFile(bundle, "w", compression=zipfile.ZIP_DEFLATED) as out:
        for label in ["target", "merge"]:
            tree = trees[label]
            index = {}
            for record in git("ls-tree", "-r", tree).decode().splitlines():
                meta, path = record.split("\t")
                mode, typ, oid = meta.split()
                assert typ == "blob" and mode in ("100644", "100755")
                index[path] = oid
            assert len(index) == 55
            with zipfile.ZipFile(
                io.BytesIO(git("archive", "--format=zip", tree))
            ) as ar:
                for path, h in index.items():
                    b = ar.read(path)
                    assert hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest() == h
                    out.writestr(label + "/" + path, b)
    data.update(files_per_tree=len(index))
    assert data == expected, "Git integration differs from the recorded trees or patch"
    return bundle.getvalue()


def run_checks(payload, py, env, rootdir, local):
    import os, sys, io, tempfile, shutil, subprocess, json, re, zipfile, platform, hashlib, time
    from pathlib import Path

    env.update(
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
        PYTHONDONTWRITEBYTECODE="1",
        OMP_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        NUMEXPR_NUM_THREADS="1",
        PYTHONNOUSERSITE="1",
        PYTHONUTF8="1",
    )
    cmd = [str(py)] + ["-s", "-B", "-X", "utf8"]
    info = "import sys,pytest,pyomo,highspy;print(sys.version.split()[0],pytest.__version__,pyomo.__version__,highspy.Highs().version())"
    versions = (
        subprocess.check_output(cmd + ["-c", info], env=env, cwd=rootdir)
        .decode()
        .strip()
        .split()
    )
    report = dict(
        os=platform.system(),
        versions=dict(zip(["python", "pytest", "pyomo", "highspy"], versions)),
        runs={},
    )
    with tempfile.TemporaryDirectory(dir=rootdir, prefix="f539-") as td:
        t = Path(td).resolve()
        for k in [
            "HOME",
            "USERPROFILE",
            "TEMP",
            "TMP",
            "TMPDIR",
            "XDG_CACHE_HOME",
            "MPLCONFIGDIR",
        ]:
            env[k] = str(t)
        with zipfile.ZipFile(io.BytesIO(payload)) as z:
            for name in z.namelist():
                assert (
                    name.split("/")[0] in ["target", "merge"]
                    and ".." not in Path(name).parts
                    and ":" not in name
                )
            z.extractall(t)
        test = "tests/test_placement.py"

        def trials(tag, source, args):
            code = """import json,sys,pytest
from pathlib import Path
out=sys.argv[1]
class Outcomes:
    def __init__(self):self.cases={}
    def pytest_runtest_logreport(self,report):
        if report.when=='call' or report.failed or report.skipped:self.cases[report.nodeid]=report.outcome
record=Outcomes()
rc=pytest.main(['-p','no:cacheprovider','-q','--disable-warnings','--tb=short',*sys.argv[2:]],plugins=[record])
Path(out).write_text(json.dumps(record.cases,sort_keys=True),encoding='utf-8')
raise SystemExit(rc)"""
            start = time.monotonic()
            out = t / (tag + ".json")
            p = subprocess.run(
                cmd + ["-c", code, str(out), *args],
                env=env,
                cwd=t / source,
                capture_output=True,
                timeout=2400,
            )
            cases = json.loads(out.read_bytes()) if out.is_file() else {}
            report["runs"][tag] = dict(
                exit=p.returncode,
                elapsed_s=round(time.monotonic() - start, 3),
                cases=cases,
            )
            if not cases or p.returncode != int(tag == "test_only"):
                report["runs"][tag]["diagnostic"] = (
                    (p.stdout + p.stderr)
                    .decode("utf8", "replace")
                    .replace(str(t), "<tmp>")[-1800:]
                )

        shutil.copytree(t / "target", t / "test_only")
        shutil.copyfile(t / "merge" / test, t / "test_only" / test)
        trials(
            "test_only",
            "test_only",
            [test, "-k", "test_sequential_relaxation_raises_last_failure"],
        )
        for src in ["target", "merge"]:
            trials(
                src,
                src,
                ["tests"]
                + (["--ignore=tests/test_blocksdesign_r.py"] if local else []),
            )
    return report


def focused(payload, py, env, work):
    import io, json, os, platform, tempfile, zipfile, subprocess, time, re, hashlib
    from pathlib import Path

    if platform.system() == "Linux":
        if hasattr(os, "sched_setaffinity"):
            os.sched_setaffinity(0, sorted(os.sched_getaffinity(0))[:2])
        os.nice(15)
    env.update(
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
        PYTHONDONTWRITEBYTECODE="1",
        OMP_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        NUMEXPR_NUM_THREADS="1",
        PYTHONNOUSERSITE="1",
        PYTHONUTF8="1",
    )
    node = "tests/test_model.py::test_minimize_peer_traffic_gap[11-3-1]"
    report = dict(
        os=platform.system(),
        case=node,
        max_timelimit=30,
        hosts_order=["target", "merge", "merge", "target"],
        trials=[],
    )
    with tempfile.TemporaryDirectory(dir=work, prefix="gap539-") as td:
        root = Path(td).resolve()
        for k in [
            "HOME",
            "USERPROFILE",
            "TEMP",
            "TMP",
            "TMPDIR",
            "XDG_CACHE_HOME",
            "MPLCONFIGDIR",
        ]:
            env[k] = str(root)
        with zipfile.ZipFile(io.BytesIO(payload)) as z:
            for name in z.namelist():
                assert (
                    name.split("/")[0] in ("target", "merge")
                    and ".." not in Path(name).parts
                    and ":" not in name
                )
            a = z.read("target/tests/test_model.py")
            assert a == z.read("merge/tests/test_model.py")
            assert b"max_timelimit=30" in a
            report["test_sha256"] = hashlib.sha256(a).hexdigest()
            for i, side in enumerate(report["hosts_order"]):
                dst = root / str(i)
                z.extractall(dst, [n for n in z.namelist() if n.startswith(side + "/")])
                start = time.monotonic()
                p = subprocess.run(
                    [
                        str(py),
                        "-s",
                        "-B",
                        "-X",
                        "utf8",
                        "-m",
                        "pytest",
                        "-q",
                        "-p",
                        "no:cacheprovider",
                        "--tb=short",
                        "--disable-warnings",
                        node,
                    ],
                    env=env,
                    capture_output=True,
                    cwd=dst / side,
                    timeout=660,
                )
                text = (p.stdout + p.stderr).decode("utf8", errors="replace")
                assert p.returncode in (0, 1)
                assert (p.returncode == 0 and "1 passed" in text) or (
                    p.returncode == 1 and "1 failed" in text and node in text
                )
                report["trials"].append(
                    dict(
                        index=i + 1,
                        source=side,
                        exit=p.returncode,
                        elapsed_s=round(time.monotonic() - start, 3),
                        aborted_in_output="an 'aborted' status" in text,
                    )
                )
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    choice = ap.add_mutually_exclusive_group(required=True)
    choice.add_argument(
        "--repo", type=Path, help="Existing checkout with the pinned objects"
    )
    choice.add_argument(
        "--fetch",
        action="store_true",
        help="Fetch the two public commits into a temporary repository",
    )
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument(
        "--focus",
        action="store_true",
        help="Re-run the time-limited 11-node test four times and show actual outcomes",
    )
    mode.add_argument(
        "--tests",
        action="store_true",
        help="Run the upstream placement tests with the current Python",
    )
    ap.add_argument(
        "--deps", type=Path, help="Optional local directory of Python dependencies"
    )
    args = ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="placement-") as td:
        root = Path(td).resolve()
        clean = {
            k: v
            for k, v in os.environ.items()
            if k.upper()
            in (
                "PATH",
                "SYSTEMROOT",
                "WINDIR",
                "TEMP",
                "TMP",
                "SYSTEMDRIVE",
                "COMSPEC",
                "PATHEXT",
                "LANG",
            )
        }
        git_env = dict(
            clean,
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_TERMINAL_PROMPT="0",
            GIT_ALLOW_PROTOCOL="https" if args.fetch else "file",
            GIT_NO_LAZY_FETCH="0" if args.fetch else "1",
            HOME=td,
            USERPROFILE=td,
        )
        if args.fetch:
            repo = root / "repo"
            repo.mkdir()
            git("init", "--quiet")
            git("remote", "add", "source", "https://github.com/deepseek-ai/3FS.git")
            git(
                "fetch",
                "--quiet",
                "--filter=blob:none",
                "--depth=4",
                "--no-tags",
                "source",
                expected["target"],
                expected["head"],
            )
        else:
            repo = args.repo.resolve(strict=True)
            original = Path(
                git("rev-parse", "--path-format=absolute", "--git-path", "objects")
                .decode()
                .strip()
            ).resolve(strict=True)
            objects = root / "objects"
            objects.mkdir()
            git_env.update(
                GIT_OBJECT_DIRECTORY=str(objects),
                GIT_ALTERNATE_OBJECT_DIRECTORIES=str(original),
            )
        payload = stage()
        print(
            "Git integration matches. Both placement trees contain 55 verified files.",
            flush=True,
        )
        if args.deps:
            clean["PYTHONPATH"] = str(args.deps.resolve(strict=True))
        if args.focus:
            print(json.dumps(focused(payload, sys.executable, clean, root), indent=2))
        if args.tests:
            rec = run_checks(
                payload, sys.executable, clean, root, sys.platform == "win32"
            )
            prior = json.loads((records / (rec["os"].lower() + ".json")).read_bytes())
            for label, run in rec["runs"].items():
                assert (
                    run["exit"] == prior["runs"][label]["exit"]
                    and run["cases"] == prior["runs"][label]["cases"]
                ), (label, run.get("diagnostic", "")[-500:])
                print(label, len(run["cases"]), "test outcomes match")
