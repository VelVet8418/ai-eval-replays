"""Rebuild DeepSpec's tree IDs and run the two PRs' five converter tests offline."""
from pathlib import Path
from collections import Counter
import hashlib
import importlib.util
import json
import math
import os
import re
import subprocess
import sys
import tempfile

D = Path(__file__).resolve().parent
CONVERTER = "eval_datasets/convert_eval_datasets_to_jsonl.py"
TESTS = ["tests/test_eval_dataset_limit.py", "tests/test_eval_dataset_output.py"]
LIMIT = ["test_limit_at_shard_boundary", "test_read_only_requested_rows"]
OUTPUT = ["test_retry_after_invalid_row", "test_source_failure_before_first_row"]
PRESERVE = "test_existing_output_is_untouched"
METHODS = LIMIT + [PRESERVE] + OUTPUT
KEYS = ["base", "100", "101", "100+101", "101+100"]
ON_WINDOWS = dict(zip(KEYS, ["base", "100", "101", "m100first", "m101first"]))
PINS = {
    "base": "005e03b81cec38b7da6399833d609ee89a2587f2",
    "100": "8515eddcdefc31f4dbdbd4cebd9a47266d029b4c",
    "101": "c033f0dd0c322166133e2ba84c1816fcb510a232",
}
MERGED = "89c5c3c966e0d2e7dc3f9cd1b96c9dafb10f2db3"
# These identify the recorded, local merge commits. A new replay will have its own commit IDs.
CAPTURED = {
    "100+101": ["1c29f0884668b13a242e0e954b419f1d9d430c20", "497659fc07dabe4f08ce76a3fb4cf661c55bc37f"],
    "101+100": ["aef52db4066785986ab2c8802ccae8b71080bf93", "2b7c4ba8c14e4c6cf6f876c2a4b8515d3a95b023"],
}
TREE = dict(zip(KEYS, [
    "1a2c86b72cf45e74e10947470fc03e2bc162cfd8",
    "0f30ef04ed4b2b99c2c12437f5b6e64e4e0ff883",
    "dbdc126d52acb8254c8e1f66185c9f52a3ce30d5", MERGED, MERGED,
]))
FILE_SHA = dict(zip(TESTS, [
    "50756ea8b6c562a32617fd391effe44214b8071aa47982da654955fa1c2719b7",
    "fb48d2d10ee170e168a3c5764270b39d29aa64d7b12e0f90e14fa83b74a5e286",
]))
SYSTEMS = {"3.11": "Python 3.11.14", "3.12": "Python 3.12.4",
           "3.13": "Python 3.13.11", "3.14": "Python 3.14.2"}
IMPORTS = ["deepspec." + n for n in ("data", "eval", "modeling", "trainer", "utils")]
MISSING = ["torch"] * 4 + ["numpy"]


def sha(content):
    return hashlib.sha256(content).hexdigest()


def equal(actual, expected):
    """JSON equality also checks that false, zero and 0.0 stay distinct."""
    assert json.dumps(actual, sort_keys=True, allow_nan=False) == json.dumps(
        expected, sort_keys=True, allow_nan=False), (actual, expected)


def data(name):
    return json.loads((D / (name + ".json")).read_bytes())


def expected(key):
    passed = {PRESERVE}
    if "100" in key:
        passed.update(LIMIT)
    if "101" in key:
        passed.update(OUTPUT)
    return {n: "ok" if n in passed else "FAIL" for n in METHODS}


def windows_cases(key):
    cases = {}
    for name, verdict in expected(key).items():
        label = "passed" if verdict == "ok" else "failed"
        row = dict(expected=label, actual=label, subtests=[])
        if name == LIMIT[1]:
            row["subtests"] = [dict(limit=lim, actual=label if lim == 1 else "passed")
                               for lim in (1, 2, 3, None)]
        if label == "failed":
            row["reason"] = "AssertionError"
        prefix = ("test_eval_dataset_limit.DatasetLimitTests." if name in LIMIT
                  else "test_eval_dataset_output.DatasetOutputTests.")
        cases[prefix + name] = row
    return cases


def compare(win, linux, hashes):
    equal([win["platform"], win["python"], win["git"]], ["Windows", "3.12.4", "git version 2.48.1.windows.1"])
    equal([linux["os"], linux["git"], linux["versions"]], ["Linux", "git version 2.34.1", SYSTEMS])
    equal(linux["work"]["workers"], 8)
    for field in ("cpu", "wall"):
        value = linux["work"][field]
        assert type(value) in (float, int) and math.isfinite(value) and value > 0
    equal(win["baseline"], PINS["base"])
    equal(win["heads"], {k: PINS[k] for k in ("100", "101")})
    assert set(win["rows"]) == set(ON_WINDOWS.values()) and set(linux["trees"]) == set(KEYS)
    for key in KEYS:
        w, l = win["rows"][ON_WINDOWS[key]], linux["trees"][key]
        parents = (["add63baaae789416604ad0f56ff6b0a4c5a1cd60", "57abb3f672ec7f89f35a6c09cef2715f057b2fde"]
                   if key == "base" else [PINS["base"]] if key in PINS else [PINS[p] for p in key.split("+")])
        added = [path for n, path in zip(("100", "101"), TESTS) if n in key]
        overlay = [path for path in TESTS if path not in added]
        paths = [CONVERTER] + added if added else []
        count = 92 + len(added)
        equal([l["tree"], l["parents"], l["count"], l["changed"], l["supplemented"], l["hashes"]],
              [TREE[key], parents, count, paths, overlay, hashes[key]])
        changed = [("M" if path == CONVERTER else "A") + "\t" + path for path in paths]
        equal([w["tree"], w["parents"], w["tracked_paths"], w["changes"], w["test_only_overlay"], w["sha256"]],
              [TREE[key], parents, count, changed, overlay, hashes[key]])
        if key in PINS:
            assert w["commit"] == l["commit"] == PINS[key]
        else:
            equal([w["commit"], l["commit"]], CAPTURED[key])
        nfail = list(expected(key).values()).count("FAIL")
        equal(w["cases"], windows_cases(key))
        equal([w["exit"], w["tests_run"], w["failed"], w["errors"], w["skipped"], w["events"]],
              [int(nfail > 0), 5, nfail, 0, 0, []])
        if key not in PINS:
            cmd = "python -B -S -X utf8 -m unittest discover"
            equal(w["discovery"], [
                dict(command=cmd, exit=1, reported=5, methods=[], import_errors=IMPORTS,
                     missing_modules=MISSING, summary="FAILED (errors=5)"),
                dict(command=cmd + " -s tests -v", exit=0, reported=5, methods=METHODS,
                     import_errors=[], missing_modules=[], summary="OK"),
            ])
    for records in (linux["trees"], win["rows"]):
        assert len({r["commit"] for r in records.values()}) == 5
    runs = linux["runs"]
    assert Counter((r["tree"], r["python"], r["command"]) for r in runs) == Counter(
        (key, py, cmd) for key in KEYS for py in SYSTEMS.values() for cmd in ("selected", "root"))
    for r in runs:
        key = r["tree"]
        root = r["command"] == "root"
        ok = not root and key not in PINS
        equal([r["exit"], r["ran"], r["nodes"], r["errors"], r["missing"], r["reported_ok"]],
              [int(not ok), 5, {} if root else expected(key), IMPORTS if root else [], MISSING if root else [], ok])
        assert type(r["seconds"]) in (float, int) and math.isfinite(r["seconds"]) and r["seconds"] > 0


def fixture_bytes():
    result = {}
    for path in TESTS:
        b = (D / (Path(path).name + ".txt")).read_bytes().replace(b"\r\n", b"\n")
        assert sha(b) == FILE_SHA[path], path
        result[path] = b
    return result


def reconstruct(tmp, base, sources, tests):
    """Use Git's own tree writer with the untouched blobs supplied by ID only."""
    assert len(base) == 92 and CONVERTER in base and not set(TESTS).intersection(base)
    assert all(re.fullmatch(r"[-./A-Za-z0-9_]+", p) and not p.startswith("/") and
               all(x not in ("", ".", "..", ".git") for x in p.split("/")) and
               re.fullmatch("[0-9a-f]{40}", oid) for p, oid in base.items())
    temp = tmp / "objects"
    temp.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_CEILING_DIRECTORIES=str(tmp))

    def git(*args, content=b""):
        return subprocess.check_output(["git", *args], cwd=temp, env=env, input=content,
                                       stderr=subprocess.PIPE, timeout=30).decode().strip()

    git("init", "-q", "--template=")
    assert len(git("hash-object", "--stdin")) == 40
    test_ids = {p: git("hash-object", "--stdin", content=b) for p, b in tests.items()}
    hashes = {}
    for key in KEYS:
        files = dict(base)
        oid = git("hash-object", "--stdin", content=sources[key])
        if key == "base":
            assert oid == base[CONVERTER]
        files[CONVERTER] = oid
        for n, name in zip(("100", "101"), TESTS):
            if n in key:
                files[name] = test_ids[name]
        index = "".join("100644 " + files[k] + "\t" + k + "\n" for k in sorted(files))
        git("read-tree", "--empty")
        git("update-index", "--index-info", content=index.encode())
        assert git("write-tree", "--missing-ok") == TREE[key], key
        hashes[key] = {CONVERTER: sha(sources[key]), **FILE_SHA}
    return hashes


# Separate processes avoid a cached converter or TestCase from a previous tree.
RUN = """
import json, sys, unittest
from pathlib import Path
root = Path.cwd()
sys.path.insert(0, str(root))
suite = unittest.defaultTestLoader.discover(str(root / "tests"))
from eval_datasets import convert_eval_datasets_to_jsonl as converter
assert Path(converter.__file__).resolve() == root / "eval_datasets/convert_eval_datasets_to_jsonl.py"
class Outcomes(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.nodes = {}
        self.limits = []
    def startTest(self, test):
        super().startTest(test)
        assert test.id() not in self.nodes
        self.nodes[test.id()] = "pending"
    def addSuccess(self, test):
        super().addSuccess(test)
        self.nodes[test.id()] = "passed"
    def addFailure(self, test, err):
        super().addFailure(test, err)
        assert issubclass(err[0], AssertionError)
        self.nodes[test.id()] = "failed"
    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        assert test.id().endswith(".test_read_only_requested_rows")
        self.limits.append(dict(limit=subtest.params["limit"], actual="passed" if err is None else "failed"))
        if err is not None:
            assert issubclass(err[0], AssertionError)
            self.nodes[test.id()] = "failed"
r = suite.run(Outcomes())
assert r.testsRun == 5 and not (r.errors or r.skipped or r.expectedFailures or r.unexpectedSuccesses)
print(json.dumps([r.nodes, r.limits]))
"""


def study():
    spec = importlib.util.spec_from_file_location("converter_orders", D.parent / "merge-orders" / "verify.py")
    orders = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(orders)
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder).resolve()
        rebuilt, _ = orders.build(tmp, D.parent / "inputs")
        sources = {key: rebuilt[key.replace("+", "_then_")] for key in KEYS}
        tests = fixture_bytes()
        hashes = reconstruct(tmp, data("base"), sources, tests)
        compare(data("windows"), data("linux"), hashes)
        scores = []
        for key in KEYS:
            directory = tmp / ("run " + key)
            for path, content in {CONVERTER: sources[key], **tests}.items():
                dest = directory / path
                dest.parent.mkdir(exist_ok=True, parents=True)
                dest.write_bytes(content)
            out = subprocess.check_output([sys.executable, "-I", "-B", "-S", "-X", "utf8", "-c", RUN],
                                          cwd=directory, timeout=30)
            observed, limits = json.loads(out)
            reference = windows_cases(key)
            equal(observed, {name: r["actual"] for name, r in reference.items()})
            equal(limits, next(row["subtests"] for row in reference.values() if row["subtests"]))
            scores.append(list(observed.values()).count("passed"))
        equal(scores, [1, 3, 3, 5, 5])
        return hashes


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions. Remove -O and -OO.")
    study()
    print("Rebuilt five tree IDs. Converter tests passed 1, 3, 3, 5, 5 out of five. Both merges agree.")
