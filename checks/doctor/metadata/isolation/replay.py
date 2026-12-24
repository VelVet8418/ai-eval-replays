"""Exercise the original dependency selection with two independent filesystem inputs."""
from contextlib import redirect_stdout
from hashlib import sha256
from importlib import metadata
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType
from unittest.mock import patch
import json
import sys

HERE = Path(__file__).resolve().parent
DOCTOR = "6230191cad4d21ab37b54f1c2657d653f5257d33f47c2c6e3acd1022e07beb59"
TEST = "5d1201daaebb02b901a48544245c0248537a0f5e55440b385df2a98a20393ac0"
REVISION = "c6740f09968238a8fd6b0b0f3042463a9e4f8e7e"
CORE = "pandas pyarrow numpy huggingface-hub datasets requests pydantic Pillow aiohttp tqdm".split()
PARSE = "test_parse_project_metadata"
TARGET = "test_missing_core_dependency_fails"
KINDS = ("none", "metadata", "without_pandas")


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def read_inputs():
    base = (HERE.parent / "doctor.base").read_bytes().replace(b"\r\n", b"\n")
    # The one upstream change from 52a0e43 to c6740f0. Original license in ../GBENCH-LICENSE.
    old = rb'";\s*extra\s*=="'
    new = rb'";[^;]*\bextra\s*=="'
    require(base.count(old) == 1, "upstream pattern")
    code = base.replace(old, new)
    require(sha256(code).hexdigest() == DOCTOR, "upstream source")
    raw = (HERE.parent / "revision/results.json").read_bytes().replace(b"\r\n", b"\n")
    require(sha256(raw).hexdigest() ==
            "002f44f7b846f543d796335618fef0619910365b913e199c7d44dc873258bed4",
            "wheel records")
    report = json.loads(raw)
    require(report["after"] == REVISION, "revision")
    return code, report


def check_fixture(doctor, target, requested):
    # Recreate the assertion that 'pandas' is reported missing. The other
    # distributions may also be reported missing without failing that assertion.
    calls = []
    versions = []

    def fallback():
        calls.append("project")
        return {"dependencies": [requested]}

    def distribution(name):
        require(name == "gbench", "distribution name")
        calls.append("distribution")
        return [requested]

    owner, field, func = ((doctor, "_project_metadata", fallback) if target == "project"
                          else (metadata, "requires", distribution))
    out = StringIO()
    with patch.object(owner, field, func), patch.object(doctor, "_version", versions.append):
        with redirect_stdout(out):
            ok = doctor._check_core_dependencies()
    require(ok is False, "expected missing packages")
    return dict(fixture=calls, versions=versions, passes="pandas is not installed" in out.getvalue())


def run_case(code, requirements, project, installed):
    require(installed in KINDS, "layout")
    with TemporaryDirectory(prefix="doctor replay ") as folder:
        root = Path(folder)
        path = root / "gbench" / "doctor.py"
        path.parent.mkdir()
        path.write_bytes(code)
        if project:
            (root / "pyproject.toml").write_text(
                '[project]\nname="gbench"\nversion="0.7.1"\n', encoding="utf8")
        if installed != "none":
            rows = list(requirements)
            if installed == "without_pandas":
                rows.remove("pandas")
            info = root / "gbench-0.7.1.dist-info"
            info.mkdir()
            data = "Metadata-Version: 2.1\nName: gbench\nVersion: 0.7.1\n"
            data += "".join("Requires-Dist: " + r + "\n" for r in rows)
            (info / "METADATA").write_text(data + "\n", encoding="utf8")
        doctor = ModuleType("doctor")
        doctor.__file__ = str(path)
        exec(compile(code, str(path), "exec"), doctor.__dict__)
        # Keep the interpreter's standard library available for lazy imports.
        # Refuse an ambient gbench install before adding the controlled fixture.
        require(not list(metadata.distributions(name="gbench")), "use Python -I -S for the replay")
        with patch.object(sys, "path", [folder, *sys.path]):
            require(len(list(metadata.distributions(name="gbench"))) == int(installed != "none"),
                    "distribution count")
            source = doctor._project_metadata()
            parse = source.get("name") == "gbench" and bool(source.get("version"))
            observed = {key: check_fixture(doctor, target, item)
                        for key, target, item in (
                            ("original", "project", "pandas"),
                            ("wrong_fallback", "project", "sentinel-only"),
                            ("isolated", "distribution", "pandas"),
                            ("isolated_wrong", "distribution", "sentinel-only"))}
        return dict(project=project, installed=installed, parse=parse, probes=observed)


def replay():
    code, source = read_inputs()
    return [run_case(code, source["requires_dist"], project, mode)
            for mode in KINDS for project in (True, False)]


if __name__ == "__main__":
    for row in replay():
        print(row["installed"], "pyproject", row["project"], "project test", row["parse"],
              "pandas assertion", [v["passes"] for v in row["probes"].values()])
