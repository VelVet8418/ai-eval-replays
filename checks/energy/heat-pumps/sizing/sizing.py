"""Replay EnergyPlus air-to-water sizing on three upstream design-day examples."""
import argparse
import collections
import concurrent.futures as futures
import contextlib
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import tempfile

STEM = "PlantLoopHeatPump_EIR_AirSource_and_AWHP"
NAMES = {"both": STEM + ".idf", "heating": STEM + "_heating_only.idf", "cooling": STEM + "_cooling_only.idf"}


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def plan(suite):
    cases = [("heating", "stock"), ("cooling", "stock"), ("both", "stock")]
    if suite == "grid":
        cases.extend(("heating", "grid", flow, delta, factor)
                     for flow in (0.004, 0.005, 0.006)
                     for delta in (8, 11, 14)
                     for factor in (1.0, 1.15) if (flow, delta, factor) != (0.005, 11, 1.0))
        cases.extend([("heating", "hard"), ("both", "autoheat"), ("cooling", "autocool"), ("both", "autoboth")])
    return cases


def prepare(raw, case):
    text = raw.decode("utf8")
    def replace(field, expected, value):
        nonlocal text
        pattern = r"(?m)^([ \t]*)" + re.escape(str(expected)) + r"([,;][ \t]*!- " + re.escape(field) + r"[ \t]*$)"
        text, n = re.subn(pattern, lambda match: match[1] + str(value) + match[2], text)
        require(n == 1, ("field changed", field, n))
    if case[1] == "grid":
        replace("Peak Flow Rate {m3/s}", "0.005", case[2])
        replace("Loop Design Temperature Difference {deltaC}", "11", case[3])
        replace("Sizing Factor for Heating", "1.0", case[4])
    if case[1] == "hard":
        replace("Rated Heating Capacity at Speed 2 {W}", "autosize", 120000)
    if case[1] in ("autoheat", "autoboth"):
        replace("Rated Heating Capacity at Speed 2 {W}", 40000, "autosize")
    if case[1] in ("autocool", "autoboth"):
        # Keep speed 1 below the new per-unit maximum. Reduce cooling load for the new size.
        replace("Rated Cooling Capacity at Speed 1 {W}", 200000, 10000)
        replace("Rated Cooling Capacity at Speed 2 {W}", 400000, "autosize")
        def scale(match):
            require(int(match[2]) in (200000, 410000, 250000), "unexpected load")
            return match[1] + str(int(match[2]) // 20)
        text, count = re.subn(r"(?i)(UNTIL: +\d+:00,-)(\d{4,})\b", scale, text)
        require(count == 3, "unexpected cooling profile")
    return text.encode()


def env(exe, folder, libs):
    e = {k: v for k, v in os.environ.items() if k.upper() in ("SYSTEMROOT", "WINDIR", "COMSPEC", "SYSTEMDRIVE", "PATHEXT")}
    e.update({k: str(folder) for k in ("HOME", "USERPROFILE", "TEMP", "TMP", "TMPDIR", "APPDATA", "LOCALAPPDATA")})
    paths = [str(exe.parent)] + ([str(libs)] if libs else [])
    e.update(PATH=os.pathsep.join(paths + [os.defpath]), LD_LIBRARY_PATH=os.pathsep.join(paths),
             LANG="C", TZ="UTC", OMP_NUM_THREADS="1")
    return e


def execute(raw, case, exe, libs, with_sql=True):
    data = prepare(raw, case)
    if with_sql:
        data += b"\n  Output:SQLite,Simple;\n"
    with tempfile.TemporaryDirectory(prefix="awhp-size-") as tmp:
        folder = Path(tmp)
        (folder / "input.idf").write_bytes(data)
        q = subprocess.run([str(exe), "-D", "-d", "out", "input.idf"], cwd=folder,
                           env=env(exe, folder, libs), capture_output=True, timeout=180)
        out = folder / "out"
        msg = (out / "eplusout.err").read_text("utf8", "replace").replace(str(folder), "<tmp>")
        require(q.returncode == 0 and "EnergyPlus Completed Successfully" in msg,
                (case, msg[:240], msg[-680:]))
        warnings = collections.Counter(x.split("Warning **", 1)[1].strip() for x in msg.splitlines() if "** Warning **" in x)
        text = (out / "eplusout.eio").read_text("utf8")
        parts = [r for r in csv.reader(io.StringIO(text), skipinitialspace=True)
                 if r[:3] == ["Component Sizing Information", "HeatPump:AirToWater", "TEST_AWHP"]]
        eio = {r[3]: r[4] for r in parts}
        require(len(eio) == len(parts) == (6 if case[0] == "both" else 3), (case, "eio", parts))
        values = {}
        days = []
        if with_sql:
            with contextlib.closing(sqlite3.connect(str(out / "eplusout.sql"))) as con:
                rows = con.execute("SELECT Description, Value, Units FROM ComponentSizes "
                                   "WHERE CompType='HeatPump:AirToWater' AND CompName='TEST_AWHP'").fetchall()
                values = {k + " [" + u + "]": v for k, v, u in rows}
                days = con.execute("SELECT EnvironmentName, EnvironmentType FROM EnvironmentPeriods "
                                   "ORDER BY EnvironmentPeriodIndex").fetchall()
                require(len(days) == 2 and all(t == 1 for _, t in days), "design day pair")
            require(len(rows) == len(eio) and set(values) == set(eio), (case, "SQL differs", rows))
            for k, v in values.items():
                require(v > 0 and math.isfinite(v) and math.isclose(float(eio[k]), v, rel_tol=5e-6), (case, k, v, eio[k]))
    return dict(case=case, source=sha(raw), input_sha=sha(data), exit=q.returncode, values=values, eio=eio, days=days,
                version=msg.split(", YMD=")[0].splitlines()[0].removeprefix("Program Version,").strip(), warnings=dict(warnings))


def run(case, inputs, exe, libs):
    raw = inputs[case[0]]
    record = execute(raw, case, exe, libs)
    if case[1] == "stock":
        plain = execute(raw, case, exe, libs, with_sql=False)
        require(plain["source"] == plain["input_sha"] and plain["eio"] == record["eio"], "stock mismatch")
        record["unmodified"] = plain
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, required=True)
    parser.add_argument("--examples", type=Path)
    parser.add_argument("--lib-dir", type=Path)
    parser.add_argument("--suite", choices=("stock", "grid"), default="stock")
    parser.add_argument("--jobs", type=int, choices=range(1, 9), default=1)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    exe = args.exe.resolve(strict=True)
    folder = args.examples or exe.parent / "ExampleFiles"
    inputs = {key: (folder / name).read_bytes().replace(b"\r\n", b"\n") for key, name in NAMES.items()}
    with futures.ThreadPoolExecutor(args.jobs) as pool:
        rows = list(pool.map(lambda case: run(case, inputs, exe, args.lib_dir), plan(args.suite)))
    if args.json:
        print(json.dumps(dict(records=rows), allow_nan=False))
    else:
        for r in rows:
            print(*r["case"], r["eio"])


if __name__ == "__main__":
    main()
