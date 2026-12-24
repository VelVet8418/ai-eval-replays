"""Rebuild both converter patches and run the archived Arrow drivers on a user-supplied input."""
from pathlib import Path
import argparse
import importlib.util
import json
import platform
import subprocess
import sys
import tempfile

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D))
import verify as v


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parquet", type=Path, help="the pinned LBPP Python test.parquet")
    parser.add_argument("--timings", type=Path, help="optional new JSON path for the whole second round")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Remove -O and -OO")
    host = platform.system()
    if host not in v.HOSTS or platform.python_version() != "3.12.4":
        parser.error("This capture used CPython 3.12.4 on Windows or Linux")
    if args.timings and (args.timings.exists() or not args.timings.parent.is_dir()):
        parser.error("Choose a new file in an existing directory")
    if not args.parquet.is_file() or args.parquet.stat().st_size != 286619:
        parser.error("Expected a 286619-byte LBPP Python partition")
    data = args.parquet.read_bytes()
    if v.digest(data) != v.INPUT:
        parser.error("The input digest differs from the pinned partition")
    try:
        import pyarrow as pa
    except ImportError:
        parser.error("The native replay requires PyArrow 19.0.1")
    if pa.__version__ != "19.0.1":
        parser.error("This capture used PyArrow 19.0.1")
    obj = v.read()
    v.verify(obj)
    spec = importlib.util.spec_from_file_location("orders", D.parent / "merge-orders" / "verify.py")
    orders = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(orders)
    with tempfile.TemporaryDirectory(prefix="parquet-replay-") as temp:
        wd = Path(temp).resolve()
        methods, _ = orders.build(wd, D.parent / "inputs")
        code = methods["100_then_101"]
        assert code == methods["101_then_100"] and v.digest(code) == v.MODULES["whole"]
        (wd / "merged.py").write_bytes(code)
        (wd / "test.parquet").write_bytes(data)
        for name in ("confirmed", "limits"):
            (wd / (name + ".py")).write_bytes(v.driver(name))
        def run(*args):
            subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", *args], cwd=wd, check=True, timeout=3600)
        run("limits.py", "--source", "merged.py", "--parquet", "test.parquet", "--out", "local.json")
        v.equal(json.loads((wd / "local.json").read_bytes()), obj["correctness"][host])
        if args.timings:
            run("confirmed.py", "run", "merged.py", "test.parquet", "measure.json", str(v.HOSTS[host]))
            measured = json.loads((wd / "measure.json").read_bytes())
            workloads = v.profiles(v.correctness(obj["correctness"]))
            report = v.reduce_run(measured, host, "confirmed", workloads)
            with args.timings.open("x", encoding="utf8", newline="\n") as out:
                json.dump(dict(raw=measured, summary=report), out, indent=2)
                out.write("\n")
    print("Native LBPP replay matched 501 conversions and 45 synthetic controls.")


if __name__ == "__main__":
    main()
