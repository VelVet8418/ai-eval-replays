"""Recount the five heat pump studies and check the shared controls. Standard library only."""
import base64
import json
from pathlib import Path
import subprocess
import sys
import zlib

ROOT = Path(__file__).resolve().parent
GROUPS = ("sizing", "availability", "scheduled", "capacity", "ems")
PIN = "02713f12f9d19c8176761306646fe0014478b10d"


def check(condition, label):
    if not condition:
        raise ValueError(label)


def read_group(name):
    folder = ROOT / name
    run = subprocess.run(
        [sys.executable, "-I", "-B", "-S", "-X", "utf8", "verify.py"],
        cwd=folder, timeout=180, capture_output=True, text=True, encoding="utf-8",
    )
    check(run.returncode == 0 and run.stdout.startswith("PASS"), name + "\n" + run.stderr)
    print(name, run.stdout.strip())
    encoded = (folder / "records.b64").read_bytes()
    raw = zlib.decompress(base64.b64decode(encoded))
    book = json.loads(raw)
    check(book["develop"] == PIN, name + " source revision")
    return book


def output_hashes(book, host, suite):
    keys = [e["key"] for e in book["experiments"]
            if e["host"] == host and e["mode"] == suite and e["fn"] == "modes.py"]
    check(len(keys) == 1, "expected one dispatch series")
    rows = book["records"][keys[0]]["records"]
    return [(row["input_sha"], row["exit"], row.get("energy"), row.get("schedules")) for row in rows]


def verify():
    groups = {g: read_group(g) for g in GROUPS}
    first = groups["sizing"]
    for name, book in groups.items():
        check(book["source"] == first["source"], name + " source snapshot")
        check(book["env"]["base"]["files"] == first["env"]["base"]["files"], name + " base files")
    modes, ems = groups["scheduled"], groups["ems"]
    capacity, availability = groups["capacity"], groups["availability"]
    for left, right, file in (
        (modes, capacity, "scheduled.patch"), (modes, availability, "availability.patch"),
        (modes, ems, "modes.py"), (capacity, modes, "modes.py")
    ):
        check(left["files"][file] == right["files"][file], "shared file " + file)
    for tag in ("sources", "files"):
        check(modes["env"]["signfix"][tag] == capacity["env"]["signfix"][tag],
              "signed schedule " + tag)
        check(modes["env"]["gatefix"][tag] == availability["env"]["gatefix"][tag],
              "availability " + tag)
    for suite in ("audit", "pulse", "native"):
        check(output_hashes(modes, "signfix", suite) == output_hashes(capacity, "signfix", suite),
              "signed baseline " + suite)
    for suite in ("audit", "pulse"):
        check(output_hashes(modes, "base", suite) == output_hashes(ems, "base", suite),
              "EMS baseline " + suite)
    print("PASS | 5 heat pump studies | matched binaries, candidate diffs and shared controls")


if __name__ == "__main__":
    verify()
