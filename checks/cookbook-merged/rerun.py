"""Read only pinned public files and run the merged test selection on each parent and merge."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha1, sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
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


def check(cond, label):
    if not cond:
        raise ValueError(label)


def run(kind, site, source, out):
    spec = json.loads((HERE / "inputs.json").read_bytes())[kind]
    all_files = {}

    def get(item):
        side, name, oid = item
        branch = spec[side]
        path = spec["prefix"] + name
        if source:
            data = (source / (kind + side) / path).read_bytes()
        else:
            url = f"https://raw.githubusercontent.com/openai/openai-cookbook/{branch['commit']}/{path}"
            data = download(url, 3000000)
        check(sha1(b"blob %d\0" % len(data) + data).hexdigest() == oid, path)
        return oid, data

    jobs = {
        oid: (side, name, oid)
        for side in ("before", "after")
        for name, oid in spec[side]["files"].items()
    }
    with ThreadPoolExecutor(max_workers=4) as pool:
        all_files.update(pool.map(get, jobs.values()))
    if kind == "du":
        corpus = spec["corpus"]
        if source:
            text = (source / corpus["name"]).read_bytes()
        else:
            text = download(corpus["url"], 3000000)
        check(sha256(text).hexdigest() == corpus["sha256"], "Unicode normalization corpus")
    results = {}
    for side in ("before", "after"):
        with TemporaryDirectory(prefix="merged-check-") as tmp:
            td = Path(tmp).resolve()
            work = td / "work"
            for name, oid in spec[side]["files"].items():
                if name == spec["test"]:
                    oid = spec["after"]["files"][name]
                dest = work / name
                check(work in dest.resolve().parents, name)
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(all_files[oid])
            script = "word_grid.py" if kind == "du" else "rtcase.py"
            for extra in (
                ["word_grid.py", "examples.json"] if kind == "du" else ["rtcase.py", "counter_grid.py"]
            ):
                (td / extra).write_bytes((HERE / extra).read_bytes())
            if kind == "du":
                (td / corpus["name"]).write_bytes(text)
            env = {
                k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "COMSPEC", "PATH") if k in os.environ
            }
            for var in (
                "HOME",
                "USERPROFILE",
                "LOCALAPPDATA",
                "APPDATA",
                "TEMP",
                "TMP",
                "TMPDIR",
                "XDG_CACHE_HOME",
            ):
                env[var] = str(td)
            env.update(OPENBLAS_NUM_THREADS="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", NO_COLOR="1")
            result = td / "results.json"
            call = subprocess.run(
                [sys.executable, "-I", "-B", "-S", "-X", "utf8", td / script, result, site],
                cwd=work,
                env=env,
                capture_output=True,
                timeout=1800,
            )
            if call.returncode:
                raise RuntimeError((call.stdout + call.stderr).decode("utf8", "replace")[-1650:])
            print(kind, side, call.stdout.decode("utf8", "replace").strip(), flush=True)
            results[side] = json.loads(result.read_bytes())
    if out:
        with out.open("x", encoding="utf8", newline="\n") as stream:
            stream.write(json.dumps(results, sort_keys=True, separators=(",", ":")) + "\n")
    else:
        check(results == json.loads((HERE / (kind + ".json")).read_bytes()), "observation mismatch")
        print("Reproduced", kind)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("kind", choices=["du", "rt"])
    p.add_argument("--site", type=Path, required=True)
    how = p.add_mutually_exclusive_group(required=True)
    how.add_argument("--fetch", action="store_true")
    how.add_argument("--sources", type=Path)
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    run(args.kind, args.site.resolve(), args.sources, args.out)
