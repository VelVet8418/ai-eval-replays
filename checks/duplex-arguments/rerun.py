"""Run the three matching variants against one pinned voice grading environment."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
from importlib import metadata
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import sleep
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
PIN = "eb363450c47cd6f2ec032613827e721aa5a88699117eb0257792545104b34a0e"


def check(valid, context):
    if not valid:
        raise ValueError(context)


def get(url, limit):
    for attempt in range(3):
        try:
            with urlopen(url, timeout=60) as response:
                check(response.status == 200 and response.geturl() == url, "unexpected source response")
                data = response.read(limit + 1)
            check(len(data) <= limit, "file size")
            return data
        except OSError:
            if attempt == 2:
                raise
            sleep(attempt + 1)


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--sources", type=Path, help="local live/ and proposal/ trees and NormalizationTest-15.0.0.txt")
    src.add_argument("--fetch", action="store_true", help="retrieve pinned files from GitHub and Unicode")
    parser.add_argument("--site", type=Path, help="a trusted package directory in place of site-packages")
    args = parser.parse_args()
    check(sys.version_info[:3] == (3, 12, 4), "use the recorded Python 3.12.4")
    raw = (HERE / "hosts.json").read_bytes()
    check(hashlib.sha256(raw).hexdigest() == PIN, "host manifest")
    hosts = json.loads(raw)
    for name, key in hosts["files"].items():
        check(hashlib.sha256((HERE / name).read_bytes()).hexdigest() == key, name)
    info = json.loads((HERE / "inputs.json").read_bytes())
    places = {"path": [str(args.site.resolve())]} if args.site else {}
    wheels = {d.name.lower().replace("_", "-"): d.version for d in metadata.distributions(**places)}
    for line in (HERE / "requirements.txt").read_text(encoding="utf8").splitlines():
        if ";" in line and sys.platform != "win32":
            continue
        name, version = line.split(" ;")[0].split("==")
        check(wheels.get(name) == version, "check the installed version of " + name)

    def read_file(entry):
        branch, name, oid = entry
        path = info["prefix"] + name
        if args.sources:
            data = (args.sources / branch / path).read_bytes()
        else:
            source = info["repos"][branch]
            sha = info["revisions"][branch]
            data = get(f"https://raw.githubusercontent.com/{source}/{sha}/{path}", 2500000)
        check(hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() == oid, name)
        return (branch, name), data

    jobs = [(arm, n, oid) for arm, items in info["files"].items() for n, oid in items.items()]
    with ThreadPoolExecutor(max_workers=4) as pool:
        sources = dict(pool.map(read_file, jobs))
    name = "NormalizationTest-15.0.0.txt"
    corpus = (args.sources / name).read_bytes() if args.sources else get(info["corpus"]["url"], 3000000)
    check(hashlib.sha256(corpus).hexdigest() == info["corpus"]["sha256"], name)
    print(f"Checked {len(sources)} Git blobs and the Unicode 15.0 normalization file.", flush=True)
    for variant in ("main", "proposal", "control"):
        with TemporaryDirectory(prefix="duplex-") as folder:
            tmp = Path(folder).resolve()
            work = tmp / "study"
            files = {key: value for (arm, key), value in sources.items() if arm == "live"}
            for key in info["files"]["proposal"]:
                if variant == "main" and key == "shared/grading/matching.py":
                    continue
                files[key] = sources["proposal", key]
            if variant == "control":
                key = "shared/grading/matching.py"
                origin = b'unicodedata.normalize("NFC", str(value).casefold())'
                control = b'unicodedata.normalize("NFC", unicodedata.normalize("NFD", str(value)).casefold())'
                check(files[key].count(origin) == 1, "NFD control")
                files[key] = files[key].replace(origin, control)
            for key, body in files.items():
                target = work / key
                check(work in target.resolve().parents, key)
                target.parent.mkdir(exist_ok=True, parents=True)
                target.write_bytes(body)
            for key in ("probe.py", "examples.json"):
                shutil.copyfile(HERE / key, tmp / key)
            (tmp / name).write_bytes(corpus)
            env = {k: os.environ[k] for k in ("PATH", "SystemRoot", "WINDIR", "COMSPEC", "PATHEXT") if k in os.environ}
            for k in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TMP", "TEMP", "TMPDIR", "XDG_CACHE_HOME"):
                env[k] = str(tmp)
            env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_ALLOW_PROTOCOL="file", NO_COLOR="1")
            result = tmp / "output.json"
            cmd = [sys.executable, "-I", "-B"] + (["-S"] if args.site else [])
            cmd.extend(["-X", "utf8", str(tmp / "probe.py"), str(result)])
            if args.site:
                cmd.append(str(args.site.resolve()))
            p = subprocess.run(cmd, cwd=work, env=env, capture_output=True, timeout=480)
            if p.returncode:
                raise RuntimeError((p.stdout + p.stderr).decode("utf8", "replace")[-1600:])
            got = result.read_bytes()
            check(got == (HERE / (variant + ".json")).read_bytes(), variant + " observations")
            check(set(hosts["observations"][variant].values()) == {hashlib.sha256(got).hexdigest()}, variant)
            print("Matched all recorded grades for " + variant + ".", flush=True)


if __name__ == "__main__":
    run()
