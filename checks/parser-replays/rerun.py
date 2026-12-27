"""Re-run pinned parser implementations. Only --fetch retrieves source files."""
import argparse
from hashlib import sha1
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from urllib.request import urlopen


HERE = Path(__file__).resolve().parent
audit = runpy.run_path(str(HERE / "verify.py"))
audit["verify"]()
inputs = runpy.run_path(str(HERE / "prepare.py"))
manifest = inputs["MANIFEST"]
expected = audit["records"]()
check = audit["check"]


def download(folder, study):
    for version in ["base","head"] + (["line"] if study == "hle" else []):
        source = manifest[study][version]
        for name, pin in source["files"].items():
            url = "https://raw.githubusercontent.com/{}/{}/{}".format(source["source"], source["sha"], name)
            dest = folder / source["folder"] / name
            check(folder in dest.resolve().parents and not dest.exists(), "scratch location")
            with urlopen(url, timeout=50) as reply:
                check(reply.status == 200 and reply.geturl() == url, "source URL")
                raw = reply.read(600001)
            check(len(raw) <= 600000 and sha1(b"blob %d\0" % len(raw) + raw).hexdigest() == pin, name)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--sources", type=Path, help="directory arranged as in sources.json")
    source.add_argument("--fetch", action="store_true", help="fetch only the selected source files into a temporary tree")
    parser.add_argument("--study", choices=list(inputs["JOBS"]), help="default is all three studies")
    parser.add_argument("--site", type=Path, action="append", default=[], help="trusted directory of installed packages")
    opts = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        scratch = Path(temp).resolve()
        storage = opts.sources.resolve() if opts.sources else scratch / "sources"
        env = {k:os.environ[k] for k in ("PATH","SystemRoot","WINDIR","COMSPEC") if k in os.environ}
        for name in ("HOME", "USERPROFILE", "TMP", "TEMP", "TMPDIR", "XDG_CACHE_HOME", "APPDATA", "LOCALAPPDATA"):
            env[name] = str(scratch)
        sites = [p.resolve() for p in opts.site]
        for study, versions in inputs["JOBS"].items():
            if opts.study and opts.study != study:
                continue
            if opts.fetch:
                download(storage, study)
            for version in versions:
                label = study + "-" + version
                wd = scratch / label
                for name, data in inputs["assembly"](storage, study, version).items():
                    target = wd / name
                    check(wd in target.resolve().parents, "assembly path")
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(data)
                output = scratch / (label + ".json")
                cmd = [sys.executable,"-I","-B"] + (["-S"] if sites or study == "ocr" else [])
                subprocess.run([*cmd,"-X","utf8",HERE/"probe.py",study,output,*sites],
                               check=True, cwd=wd, env=env, timeout=240)
                audit["equal"](json.loads(output.read_bytes()), expected[label], label)
                print("Matched", label, flush=True)


if __name__ == "__main__":
    run()
