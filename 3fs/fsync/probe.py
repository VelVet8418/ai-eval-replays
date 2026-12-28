"""Build the selected 3FS Python binding around a controlled blocking stand-in on Linux."""

from __future__ import annotations
import argparse
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import sysconfig
import tempfile
import threading
import time
from urllib.request import urlopen
import zipfile
from concurrent.futures import ThreadPoolExecutor

HERE = Path(__file__).resolve().parent

CPP = r"""
#include <pybind11/pybind11.h>
#include <condition_variable>
#include <chrono>
#include <mutex>
namespace py = pybind11;
namespace hf3fs { namespace lib { namespace fuse {
constexpr unsigned long HF3FS_IOC_FSYNC = 57;
}}}
namespace trial {
using namespace std::chrono;
std::mutex mu;
std::condition_variable cv;
bool ready=false, entered=false, done=false, ack=false;
int result=0, delay_ms=0, received=-1, calls=0;
unsigned long command=0;
void setup(int rc,int ms) {
 std::lock_guard<std::mutex> hold(mu);
 ready=entered=done=ack=false; result=rc;delay_ms=ms;received=-1;command=0;calls=0;
}
void before() {
 py::gil_scoped_release release;
 std::unique_lock<std::mutex> hold(mu);
 if (!cv.wait_for(hold,seconds(4),[]{return ready;})) throw std::runtime_error("peer did not start");
}
bool wait_for_entry() {
 py::gil_scoped_release release;
 std::unique_lock<std::mutex> hold(mu);
 ready=true;cv.notify_all();
 return cv.wait_for(hold,seconds(4),[]{return entered;});
}
bool acknowledge() {
 std::lock_guard<std::mutex> hold(mu);
 if (entered && !done) ack=true;
 cv.notify_all();return ack;
}
int ioctl(int fd,unsigned long request) {
 std::unique_lock<std::mutex> hold(mu);
 received=fd;command=request;++calls;entered=true;cv.notify_all();
 cv.wait_for(hold,milliseconds(delay_ms),[]{return ack;});
 done=true;
 return result;
}
py::tuple status() {
 std::lock_guard<std::mutex> hold(mu);
 return py::make_tuple(received, command, calls, ack, done);
}
void bind(py::module_& m) {
@BINDING@
 m.def("setup", &setup);
 m.def("before", &before);
 m.def("wait_for_entry", &wait_for_entry);
 m.def("acknowledge", &acknowledge);
 m.def("status", &status);
 m.def("hold",[](int fd){return ioctl(fd,57);});
 m.def("release",[](int fd){py::gil_scoped_release release;return ioctl(fd,57);});
}
}
PYBIND11_MODULE(@NAME@, m){trial::bind(m);}
"""


def check(ok, what):
    if not ok:
        raise ValueError(what)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def blob(raw):
    return hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest()


def encoded(data):
    return (
        json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    ).encode()


def read(args, path, url):
    if args.sources:
        return (args.sources / path).read_bytes()
    with urlopen(url, timeout=65) as r:
        return r.read(12000000)


def inputs(args, temp):
    d = json.loads((HERE / "inputs.json").read_bytes())
    selected = {}
    for side in ("base", "head"):
        repo = d["repo" if side == "base" else "head_repo"]
        rel = d["file"]
        url = f"https://raw.githubusercontent.com/{repo}/{d[side]}/{rel}"
        raw = read(args, f"fsync-{side}/{rel}", url)
        check(blob(raw) == d[side + "_blob"], side)
        s = raw.decode()
        a = s.index('  m.def(\n      "force_fsync",')
        b = s.index('  m.def(\n      "hardlink",', a)
        selected[side] = s[a:b].strip()
        check(
            selected[side].count("m.def(") == 1
            and selected[side].count("return ioctl(fd, hf3fs::lib::fuse::HF3FS_IOC_FSYNC);") == 1,
            "binding",
        )
        check(
            selected[side].count("py::gil_scoped_release release;") == int(side == "head"),
            "GIL guard",
        )
    for key, meta in d["headers"].items():
        raw = read(
            args,
            "pybind-" + key + ".zip",
            "https://codeload.github.com/pybind/pybind11/zip/" + meta["commit"],
        )
        headers = {}
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            for name in z.namelist():
                k = name.partition("/")[2]
                if k.startswith("include/pybind11/") and k.endswith(".h"):
                    check(".." not in Path(k).parts and "\\" not in k, "path")
                    headers[k] = z.read(name)
        pins = {k: blob(b) for k, b in headers.items()}
        check(
            len(pins) == meta["count"] and sha(encoded(pins).rstrip(b"\n")) == meta["header_map"],
            "headers",
        )
        for k, b in headers.items():
            f = temp / key / k
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(b)
    return selected


def compile_one(temp, selected, mode, side):
    name = "sync_" + mode + "_" + side
    tag = "stable" if mode == "classic" else "next"
    cpp = temp / (name + ".cc")
    cpp.write_text(
        CPP.replace("@NAME@", name).replace("@BINDING@", selected[side]), encoding="utf8"
    )
    output = temp / (
        name + (".abi3.so" if mode == "abi3" else sysconfig.get_config_var("EXT_SUFFIX"))
    )
    flags = ["-DPy_LIMITED_API=0x030C0000"] if mode == "abi3" else []
    args = [
        "g++",
        "-std=c++17",
        "-pthread",
        "-fPIC",
        "-shared",
        "-O0",
        "-fvisibility=hidden",
        *flags,
        "-I" + str(temp / tag / "include"),
        "-I" + sysconfig.get_path("include"),
        str(cpp),
        "-o",
        str(output),
    ]
    p = subprocess.run(args, capture_output=True, timeout=180)
    if p.returncode:
        errors = p.stderr.decode("utf8", "replace").replace(str(temp), "<tmp>")
        raise RuntimeError(
            [mode, side, [l for l in errors.splitlines() if "error:" in l][:5] or errors[-550:]]
        )
    return name, output


def load(args):
    name, path = args
    mod = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(mod)
    mod.loader.exec_module(m)
    return m


def measure(m, fn, delay, rc, n):
    m.setup(rc, delay)
    observed = []

    def peer():
        ok = m.wait_for_entry()
        # Back in Python after the C++ wait. This call requires the GIL.
        observed.extend([ok, m.acknowledge()])

    t = threading.Thread(target=peer)
    t.start()
    m.before()
    fd = 71 + n
    start = time.monotonic_ns()
    value = getattr(m, fn)(fd=fd) if fn == "force_fsync" and n % 2 else getattr(m, fn)(fd)
    ms = (time.monotonic_ns() - start) / 1e6
    t.join(5)
    check(not t.is_alive() and len(observed) == 2 and observed[0], "peer")
    got, request, calls, ack, done = m.status()
    check(
        (got, request, calls, ack, done, value) == (fd, 57, 1, observed[1], True, rc),
        "argument/return",
    )
    return [fn, delay, rc, fd, value, ack, round(ms, 3)]


def main(args):
    out = {
        "python": platform.python_version(),
        "gxx": subprocess.check_output(["g++", "-dumpfullversion"], text=True).strip(),
        "cases": {},
    }
    with tempfile.TemporaryDirectory(prefix="fsync-check-") as td:
        temp = Path(td)
        selected = inputs(args, temp)
        work = [(mode, side) for mode in args.modes for side in ("base", "head")]
        with ThreadPoolExecutor(2) as pool:
            compiled = [pool.submit(compile_one, temp, selected, *k) for k in work]
            for k, task in zip(work, compiled, strict=True):
                mode, side = k
                m = load(task.result())
                rows = []
                plan = [
                    (fn, delay, rc)
                    for delay in (100, 350)
                    for rc in (0, -1)
                    for fn in ("hold", "force_fsync", "release")
                ]
                for i, trial in enumerate(plan + plan[::-1]):
                    rows.append(measure(m, *trial, i))
                counts = {
                    name: sum(r[5] for r in rows if r[0] == name)
                    for name in ("hold", "force_fsync", "release")
                }
                print(mode, side, counts, flush=True)
                out["cases"][mode + "_" + side] = rows
    with args.out.open("xb") as f:
        f.write(encoded(out))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--sources", type=Path)
    g.add_argument("--fetch", action="store_true")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument(
        "--modes",
        nargs="+",
        default=["classic", "next", "abi3"],
        choices=["classic", "next", "abi3"],
    )
    main(p.parse_args())
