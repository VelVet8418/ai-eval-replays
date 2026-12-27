"""Run an already installed copy of the pinned dependencies against local source files."""
import argparse
from hashlib import sha1
import json
from pathlib import Path
import runpy
import sys
import tempfile


HERE = Path(__file__).resolve().parent
v = runpy.run_path(str(HERE / "verify.py"))
v["verify"]()
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("version", choices=["head","proposal"])
parser.add_argument("root", type=Path, help="path to examples/evals/realtime_evals")
parser.add_argument("--site", type=Path, help="trusted dependency directory")
args = parser.parse_args()
root = args.root.resolve()
pins = v["load"]("snapshot.json")["blobs"][args.version]
files = ("shared/result_types.py", "shared/scripts/validate_eval_output.py")
with tempfile.TemporaryDirectory() as tmp:
    td = Path(tmp)
    for name in files:
        data = (root/name).read_bytes()
        v["check"](sha1(b"blob %d\0" % len(data) + data).hexdigest() == pins[name], name)
        (td/name).parent.mkdir(exist_ok=True, parents=True)
        (td/name).write_bytes(data)

    def local(event, _):
        if event in ("socket.connect","socket.getaddrinfo","socket.bind"):
            raise RuntimeError("offline replay")

    sys.addaudithook(local)
    if args.site:
        sys.path.insert(0, str(args.site.resolve()))
    sys.path.insert(0, str(td))
    import pandas
    from shared.scripts import validate_eval_output as subject
    v["check"](pandas.__version__ == "3.1.2" and Path(subject.__file__).resolve() == td/files[1],
               "pandas 3.1.2 and pinned validator required")
    target = td / "output.json"
    sys.argv = ["probe.py",str(target)]
    runpy.run_path(str(HERE / "probe.py"), run_name="__main__")
    data = json.loads(target.read_bytes())
    v["validate"](data, args.version == "proposal")
    v["check"](v["encode"](data) == v["encode"](v["load"](args.version + "-probe.json")), "rows")
    print(args.version, "reproduced all 1088 observations")
