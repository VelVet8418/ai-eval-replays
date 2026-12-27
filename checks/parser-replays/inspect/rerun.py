"""Replay both pinned OCRBench versions using a local checkout pair or public raw files."""
import argparse
from hashlib import sha1
import importlib.metadata as md
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from urllib.request import urlopen


HERE = Path(__file__).resolve().parent


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--fetch", action="store_true", help="download only the pinned public Python files and metadata")
    source.add_argument("--sources", type=Path, help="directory containing base/ and head/ source trees")
    parser.add_argument("--site", type=Path, help="installed dependencies from this directory's requirements.txt")
    options = parser.parse_args()
    checker = runpy.run_path(str(HERE / "verify.py"))
    expected = checker["records"]()
    checker["verify"](expected)
    check = checker["check"]
    pins = json.loads((HERE.parent / "sources.json").read_bytes())["ocr"]
    common = json.loads((HERE / "inputs.json").read_bytes())
    packages = {}
    for line in (HERE / "requirements.txt").read_text(encoding="utf8").splitlines():
        if ";" in line and sys.platform != "win32":
            continue
        name, version = line.split(" ;")[0].split("==")
        packages[name] = version
    search = {"path": [str(options.site.resolve())]} if options.site else {}
    installed = {d.name.lower().replace("_", "-"): d.version for d in md.distributions(**search)}
    for name, version in packages.items():
        check(installed.get(name) == version, f"install {name}=={version} from requirements.txt")
    cache = {}

    def read(side, filename, oid):
        if oid in cache:
            return cache[oid]
        if options.sources:
            raw = (options.sources / side / filename).read_bytes()
        else:
            pin = pins[side]
            url = f"https://raw.githubusercontent.com/{pin['source']}/{pin['sha']}/{filename}"
            with urlopen(url, timeout=60) as resp:
                check(resp.status == 200 and resp.geturl() == url, "raw source URL")
                raw = resp.read(600001)
        check(len(raw) <= 600000 and sha1(b"blob %d\0" % len(raw) + raw).hexdigest() == oid, filename)
        cache[oid] = raw
        return raw

    read("base", "uv.lock", common["lock"])
    shared = {n: read("base", n, oid) for n, oid in common["common"].items()}
    shared.update({n: read("head", n, oid) for n, oid in common["test"].items()})
    shared["design.py"] = (HERE.parent / "design.py").read_bytes()
    env = {k: os.environ[k] for k in ("PATH", "SystemRoot", "WINDIR", "COMSPEC", "PATHEXT") if k in os.environ}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_ALLOW_PROTOCOL="file", NO_COLOR="1")
    for arm in ("base", "head"):
        with tempfile.TemporaryDirectory() as entry:
            root = Path(entry).resolve()
            work = root / "study"
            for k in ("HOME", "USERPROFILE", "LOCALAPPDATA", "APPDATA", "TMP", "TEMP", "TMPDIR",
                      "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "GIT_CEILING_DIRECTORIES"):
                env[k] = str(root)
            files = {**shared, **{n: read(arm, n, oid) for n, oid in pins[arm]["files"].items()}}
            for n, raw in files.items():
                path = work / n
                check(work in path.resolve().parents, n)
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_bytes(raw)
            dest = root / "result.json"
            args = [sys.executable, "-I", "-B"] + (["-S"] if options.site else [])
            args += ["-X", "utf8", str(HERE / "probe.py"), str(dest)]
            if options.site:
                args.append(str(options.site.resolve()))
            cp = subprocess.run(args, env=env, cwd=work, timeout=600, capture_output=True)
            if cp.returncode:
                raise RuntimeError((cp.stdout + cp.stderr).decode("utf8", "replace")[-2200:])
            checker["equal"](json.loads(dest.read_bytes()), expected[arm], "runner output " + arm)
            print(f"Matched {arm}, including the author's test outcomes and all logged grades.", flush=True)


if __name__ == "__main__":
    run()
