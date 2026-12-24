"""Offline verification of a pinned, read-only gbench doctor dependency experiment."""
from contextlib import redirect_stdout
import hashlib
import importlib.metadata as metadata
import io
import json
from pathlib import Path
import runpy
import shutil
import sys
import tempfile
import tomllib

HERE = Path(__file__).resolve().parent
DOCTOR = "15479c764d0d7326f918507a7a41d5aa671194f3f92209c34a2d47d999b30e7b"
DECLARATIONS = "d7f9b6ca9ceefa0ef2b6d30c9c74f4309c90291c0c0553f9bb7283bbb854fee4"
TREE = "tree-sitter-python"
REAL = "2.14.4"
DETECTED, UNKNOWN, NA = "detected", "unknown", "not_applicable"
# Name, version, replacement declaration (None keeps the original), reference status, satisfies.
CASES = (
    ("missing", None, None, DETECTED, False),
    ("below", "1.10.9", None, DETECTED, False),
    ("lower", "2.0.0", None, DETECTED, True),
    ("available", REAL, None, DETECTED, True),
    ("upper", "3.0", None, DETECTED, False),
    ("unparseable", "unrated", None, UNKNOWN, None),
    ("excluded", "2.5", "pydantic>=2,!=2.5,<3", DETECTED, False),
    ("allowed", "2.6", "pydantic>=2,!=2.5,<3", DETECTED, True),
    ("active_missing", None, 'pydantic>=2; python_version >= "3.11"', DETECTED, False),
    ("inactive_missing", None, 'pydantic>=2; python_version < "3.11"', NA, None),
)


def check(ok, message):
    if not ok:
        raise ValueError(message)


def pinned(path, sha):
    b = path.read_bytes()
    check(hashlib.sha256(b).hexdigest() == sha, path.name)
    return b


def put_dist(root, name, version, requirements=()):
    folder = root / (name.replace("-", "_").lower() + "-" + version + ".dist-info")
    folder.mkdir()
    text = f"Metadata-Version: 2.4\nName: {name}\nVersion: {version}\n"
    text += "".join(f"Requires-Dist: {req}\n" for req in requirements)
    (folder / "METADATA").write_bytes((text + "\n").encode())


def reference(requirement, version, api):
    req = api.Requirement(requirement)
    if req.marker and not req.marker.evaluate(environment={"extra": ""}):
        return NA, None
    if version is None:
        return DETECTED, False
    try:
        return DETECTED, req.specifier.contains(api.Version(version))
    except api.InvalidVersion:
        return UNKNOWN, None


def run_case(root, doctor, mode, declarations, case, tree, live):
    label, version, replacement, status, satisfies = case
    rows = declarations[mode].copy()
    if replacement:
        rows[6] = replacement
    dep = rows[6]
    src = root / "pyproject.toml"
    if mode == "installed":
        if live and not replacement:
            # The installed metadata is read directly. A decoy makes a wrong fallback visible.
            site = live.site
        else:
            put_dist(root, "gbench", "0.7.1", rows)
            site = None
        src.write_bytes(b'[project]\ndependencies = ["unexpected-fallback"]\n')
    else:
        site = None
        if live and not replacement:
            src.write_bytes(live.project)
        else:
            src.write_bytes(("[project]\ndependencies = " + json.dumps(rows) + "\n").encode())

    expected = {}
    for req in declarations["source"]:
        name = req.split(">")[0]
        value = version if name == "pydantic" else "1.0"
        expected[name] = value
        if value is None:
            continue
        if live and name == "pydantic" and value == REAL:
            shutil.copytree(live.pydantic, root / live.pydantic.name)
        else:
            put_dist(root, name, value)
    if tree:
        put_dist(root, TREE, "0.21.0")
    if mode == "installed":
        expected[TREE] = "0.21.0" if tree else None

    old = sys.path[:]
    try:
        sys.path[:] = [str(root)] + ([str(site)] if site else []) + [
            p for p in old if "site-packages" not in p and "dist-packages" not in p and (Path(p) / "os.py").exists()
        ]
        found = doctor["_core_dependencies"]()
        if mode == "installed":
            check(metadata.requires("gbench") == rows, "installed declarations")
            check(found == rows[:10] + [rows[37]], "installed core selection")
        else:
            check(found == rows, "source selection")
        names = [doctor["_distribution_name"](req) for req in found]
        check(names == list(expected), "selected names")
        versions = {name: doctor["_version"](name) for name in names}
        check(versions == expected, "distribution versions")
        output = io.StringIO()
        with redirect_stdout(output):
            result = doctor["_check_core_dependencies"]()
    finally:
        sys.path[:] = old

    lines = [f"[ OK ] {k} {v}" if v else f"[FAIL] {k} is not installed." for k, v in expected.items()]
    check(output.getvalue().splitlines() == lines and result is all(expected.values()), "printed output or status")
    if live:
        check(reference(dep, version, live) == (status, satisfies), label)
    return dict(case=label, path=mode, fixture="original" if not replacement else "synthetic",
                declared=dep, version=version, reference=status, satisfies=satisfies,
                doctor_return=result, pydantic_line=lines[6], selected=len(found),
                optional_present=tree, optional_line=lines[-1] if mode == "installed" else None)


def collect(live=None):
    raw = pinned(HERE / "doctor.base", DOCTOR)
    declarations = json.loads(pinned(HERE / "declarations.json", DECLARATIONS))
    check(len(declarations["installed"]) == 65 and len(declarations["source"]) == 10, "requirements")
    check(declarations["installed"][37].startswith(TREE + "=="), "marker index")
    if live:
        check(live.doctor == raw, "installed module")
        check(tomllib.loads(live.project.decode())["project"]["dependencies"] == declarations["source"], "source")
        for i, req in enumerate(declarations["installed"]):
            check(reference(req, None, live)[0] == (DETECTED if i < 10 else NA), f"marker {i}")
    observations = []
    for mode in ("installed", "source"):
        # The optional control keeps the version matrix independent of marker selection.
        for case, tree in [(c, True) for c in CASES] + [(CASES[3], False)]:
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                script = root / "gbench" / "doctor.py"
                script.parent.mkdir()
                script.write_bytes(raw)
                functions = runpy.run_path(str(script))
                observations.append(run_case(root, functions, mode, declarations, case, tree, live))
    return observations


def main():
    data = json.loads((HERE / "results.json").read_bytes())
    local = collect()
    check(set(data) == {"Windows", "Linux"}, "platforms")
    for host in data:
        expected = dict(system=host, python="3.12.4", packaging="26.4", observations=local)
        check(json.dumps(data[host], sort_keys=True) == json.dumps(expected, sort_keys=True),
              f"records for {host}")
    print("OK: 2 platforms x (10 cases x 2 paths + 2 optional-dependency controls)")
    print("Selected dependencies: installed 11, source 10, applicable without extras 10")


if __name__ == "__main__":
    main()
