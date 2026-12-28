"""Build minimal pinned source trees and grade all 24 x 24 order pairs."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
import platform
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent


def download(url, limit):
    """Retry a transient transport failure. The caller checks pinned bytes separately."""
    from http.client import IncompleteRead
    from time import sleep
    from urllib.error import HTTPError

    for attempt in range(4):
        try:
            with urlopen(url, timeout=65) as response:
                return response.read(limit)
        except HTTPError as exc:
            if attempt == 3 or exc.code not in {408, 429, 500, 502, 503, 504}:
                raise
        except (OSError, IncompleteRead):
            if attempt == 3:
                raise
        sleep(2**attempt)
    raise RuntimeError("unreachable")


def run(args):
    sources = json.loads((HERE / "sources.json").read_bytes())

    def fetch(job):
        side, name = job
        spec = sources[side]
        if args.sources:
            data = (args.sources / spec["folder"] / name).read_bytes()
        else:
            url = f"https://raw.githubusercontent.com/{spec['repo']}/{spec['commit']}/{name}"
            data = download(url, 1500000)
        if hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() != spec["files"][name]:
            raise ValueError(name)
        return (side, name), data

    with ThreadPoolExecutor(max_workers=3) as pool:
        raw = dict(pool.map(fetch, [(s, n) for s in sources for n in sources[s]["files"]]))
    results = {}
    for side in ("base", "proposal"):
        with tempfile.TemporaryDirectory(prefix="order-") as tmp:
            td = Path(tmp).resolve()
            wd = td / "work"
            selected = {
                name: data for (s, name), data in raw.items() if s == "base" or name.startswith("tests/")
            }
            if side == "proposal":
                selected.update({name: data for (s, name), data in raw.items() if s == "proposal"})
            for n, b in selected.items():
                dest = wd / n
                if wd not in dest.resolve().parents:
                    raise ValueError(n)
                dest.parent.mkdir(exist_ok=True, parents=True)
                dest.write_bytes(b)
            env = {
                k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "PATH", "COMSPEC") if k in os.environ
            }
            for var in (
                "TEMP",
                "TMP",
                "TMPDIR",
                "HOME",
                "USERPROFILE",
                "APPDATA",
                "LOCALAPPDATA",
                "XDG_CACHE_HOME",
            ):
                env[var] = str(td)
            env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", TQDM_DISABLE="1", NO_COLOR="1")
            p = td / "data.json"
            cmd = [
                sys.executable,
                "-I",
                "-B",
                "-S",
                "-X",
                "utf8",
                HERE / ("frames.py" if args.frames else "probe.py"),
                p,
                args.site.resolve(),
            ]
            result = subprocess.run(cmd, cwd=wd, env=env, timeout=2400)
            result.check_returncode()
            results[side] = json.loads(p.read_bytes())
    name = "frames" if args.frames else "observations"
    if platform.system() == "Linux":
        name += "-Linux"
    if args.out:
        with args.out.open("x", encoding="utf8", newline="\n") as f:
            f.write(json.dumps(results, sort_keys=True, separators=(",", ":")) + "\n")
    elif results != json.loads((HERE / (name + ".json")).read_bytes()):
        raise ValueError("different observations")
    else:
        print("Matched", name + ".json")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--fetch", action="store_true")
    source.add_argument("--sources", type=Path)
    p.add_argument("--frames", action="store_true", help="check input column mutations separately")
    p.add_argument("--site", type=Path, required=True)
    p.add_argument("--out", type=Path)
    run(p.parse_args())
