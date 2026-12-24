"""Compare a locally installed gbench metadata snapshot against source declarations."""
import json
from pathlib import Path
import platform
import runpy
import shutil
import sys
import tempfile
from types import SimpleNamespace


def main():
    installed, project, deps = map(lambda x: Path(x).resolve(), sys.argv[1:])
    sys.path.insert(0, str(deps))
    import packaging
    from packaging.requirements import Requirement
    from packaging.version import InvalidVersion, Version

    script = Path(__file__).with_name("verify.py")
    verifier = runpy.run_path(str(script))
    with tempfile.TemporaryDirectory() as temp:
        isolated = Path(temp)
        dist = installed / "gbench-0.7.1.dist-info"
        shutil.copytree(dist, isolated / dist.name)
        config = SimpleNamespace(
            site=isolated, project=project.read_bytes(), doctor=(installed / "gbench/doctor.py").read_bytes(),
            pydantic=deps / "pydantic-2.14.4.dist-info", Requirement=Requirement,
            InvalidVersion=InvalidVersion, Version=Version,
        )
        observations = verifier["collect"](config)
    print(json.dumps(dict(system=platform.system(), python=platform.python_version(),
                          packaging=packaging.__version__, observations=observations), sort_keys=True))


if __name__ == "__main__":
    main()
