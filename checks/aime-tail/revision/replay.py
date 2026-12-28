"""Run two pinned revisions of the DeepInfer rule judge on identical fixed inputs."""

import argparse
import hashlib
import json
import os
from itertools import product
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
if not (STUDY / "cases.py").is_file():
    STUDY = STUDY / "src/checks/aime-tail"
sys.path.insert(0, str(STUDY))
from cases import controls, groups
from rerun import BENCH, check, download, materialize, run_cli
from author_tests import LAUNCH
from window import design, fingerprint, reduce_results

TEST = "tests/unit/test_aime_tail_numbers.py"
ARMS = ("first", "revised")
SCENARIOS = ("final", "correction", "boxed", "hidden")


def examples():
    """Each quartet shares a grouped integer. Vary which answer has priority."""
    result = {name: [] for name in SCENARIOS}
    for i, ((draft, suffix), sep, sign, middle, stop, prefix) in enumerate(
        product(
            [(42, 29), (7, 98), (100, 0), (809, 999)],
            [",", "{,}", r"\,"],
            ["", "-", "+"],
            [False, True],
            ["", ".", " is my final value."],
            ["", "<think>discard 8</think>"],
        )
    ):
        token = sign + "1" + (sep + "000" if middle else "") + sep + f"{suffix:03d}"
        start = f"My draft was {draft} but my final answer is "
        final = prefix + start + token + stop
        values = {
            "final": (draft, final),
            "correction": (suffix, final + f" I correct it to {suffix:03d}"),
            "boxed": (draft, prefix + rf"\boxed{{{draft}}} out of " + token + stop),
            "hidden": (draft, prefix + "<think>" + start + "</think>" + token + stop),
        }
        for name, (gold, text) in values.items():
            result[name].append((f"{name}-{i:03d}", str(gold), text))
    return result


def data(folder):
    pins = json.loads((HERE / "inputs.json").read_bytes())
    common = json.loads((STUDY / "inputs.json").read_bytes())
    check(pins["parent"] == common["proposal"]["commit"], "parent")
    check(pins["repo"] == common["proposal"]["repo"], "source repository")
    old = common["proposal"]
    for path, pin in common["base"]["files"].items():
        if path != BENCH:
            check(pins["files"][path] == pin, path)

    def fetch(repo, commit, folder_name, name, expected):
        if folder:
            raw = (folder / folder_name / name).read_bytes()
        else:
            raw = download(
                f"https://raw.githubusercontent.com/{repo}/{commit}/{name}", 1_000_000
            )
        check(hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest() == expected, name)
        return raw

    both = {}
    for path, oid in pins["files"].items():
        directory = "di437r" if path in {BENCH, TEST} else "di"
        both[path] = fetch(pins["repo"], pins["sha"], directory, path, oid)
    old_bench = fetch(
        old["repo"], old["commit"], old["local"], BENCH, old["files"][BENCH]
    )
    return {"first": both | {BENCH: old_bench}, "revised": both}


def author_tests(work, site):
    env = {
        k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "COMSPEC") if k in os.environ
    }
    for k in ("HOME", "TMP", "TMPDIR", "TEMP", "USERPROFILE"):
        env[k] = str(work)
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    cmd = [sys.executable, "-I", "-B", "-S", "-X", "utf8", "-c", LAUNCH, str(site)]
    cp = subprocess.run(cmd, cwd=work, env=env, capture_output=True, timeout=120)
    if not (work / "run.json").exists():
        raise RuntimeError((cp.stdout + cp.stderr).decode("utf8", "replace")[-650:])
    rec = json.loads((work / "run.json").read_bytes())
    check(rec["exit"] == cp.returncode and len(rec["cases"]) == 18, "new tests")
    return rec


def record(source, site=None):
    results, tests = {}, {}
    previous = json.loads((STUDY / "observed.json").read_bytes())
    boundaries = json.loads((STUDY / "window.json").read_bytes())
    for arm in ARMS:
        with TemporaryDirectory(prefix="score-followup-") as temp:
            wd = Path(temp).resolve()
            materialize({("base", k): v for k, v in source[arm].items()}, wd, "base")
            if site:
                t = author_tests(wd, site)
                tests[arm] = t
                print(
                    arm,
                    "author tests",
                    sum(x == "passed" for x in t["cases"].values()),
                    "/18",
                    flush=True,
                )
            paired = {}
            for name, rows in [*groups(), ("controls", controls())]:
                result = run_cli(wd, name, rows)
                paired[name] = {
                    "inputs": fingerprint(rows),
                    "outcomes": fingerprint(result["grades"]),
                    "metrics": result["metrics"],
                    "rows": len(rows),
                    "first": result["grades"][0],
                }
                if arm == "first":
                    check(result == previous["proposal"][name], "first " + name)
                print(arm, name, len(rows), result["metrics"], flush=True)
            window = list(design())
            reduced = reduce_results(window, run_cli(wd, "window", window)["grades"])
            if arm == "first":
                check(reduced == boundaries["versions"]["proposal"], "first boundary")
            cross = {}
            for name, rows in examples().items():
                result = run_cli(wd, name, rows)
                cross[name] = {
                    "inputs": fingerprint(rows),
                    "outcomes": fingerprint(result["grades"]),
                    "correct": sum(r[2] for r in result["grades"]),
                    "rows": len(rows),
                    "first": result["grades"][0],
                    "metrics": result["metrics"],
                }
                print(arm, name, cross[name]["correct"], "/", len(rows), flush=True)
            results[arm] = dict(paired=paired, boundary=reduced, cross=cross)
    return results, tests


def save(out, data):
    with out.open("x", encoding="utf8", newline="\n") as f:
        f.write(json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--sources", type=Path)
    g.add_argument("--fetch", action="store_true")
    p.add_argument("--site", type=Path, help="optional isolated pytest installation")
    p.add_argument("--out", type=Path)
    p.add_argument("--test-out", type=Path)
    args = p.parse_args()
    if args.test_out and not args.site:
        p.error("--test-out requires --site")
    got, tests = record(data(args.sources), args.site.resolve() if args.site else None)
    if args.out:
        save(args.out, got)
    else:
        check(got == json.loads((HERE / "outcomes.json").read_bytes()), "stored run")
    if args.test_out:
        save(args.test_out, tests)
    elif tests:
        reference = json.loads((HERE / "hosts.json").read_bytes())
        for arm in ARMS:
            check(
                tests[arm]["cases"] == reference["Windows"]["tests"][arm]["cases"],
                "test results",
            )
