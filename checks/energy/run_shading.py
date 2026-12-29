"""Reproduce EnergyPlus #12063 with stock 1ZoneUncontrolled and Golden TMY3.

Run with Python 3.10+ and an installed EnergyPlus 26.2 or 27.1.
The default runs three short pairs. All files are created inside temporary
directories. Specify --keep to write a single, new, self-contained input case.
"""
import argparse
import concurrent.futures as futures
import contextlib
import datetime as dt
import functools
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile
import time

NAMES = dict(zip("1234FR", ["ZN001:" + k for k in
                            ["WALL001", "WALL002", "WALL003", "WALL004", "FLR001", "ROOF001"]]))
VALUES = dict(zip("1234FR", ["0.20", "0.25", "0.50", "0.80", "0.00", "0.65"]))
WEATHER = "USA_CO_Golden-NREL.724666_TMY3.epw"
MODEL = "1ZoneUncontrolled.idf"
MODEL_SHA = "cc928a894a73601be3b48756b8718229d6d4ff63cbdaa6b05da45f45c665d7bb"
WEATHER_SHA = "65041e11615dac66cfac8b2e3f83ea0297f42f20fc90ef3723a8241153a62e0b"
VARIABLES = {
    "sunlit": ("ZN001:WALL002", "Surface Outside Face Sunlit Fraction"),
    "incident": ("ZN001:WALL002", "Surface Outside Face Incident Solar Radiation Rate per Area"),
    "temperature": ("ZONE ONE", "Zone Mean Air Temperature"),
}
EXAMPLES = ["134FR2", "1134FR2", "1134FRR2"]


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inputs(model, weather):
    m = model.read_bytes().replace(b"\r\n", b"\n")
    w = weather.read_bytes().replace(b"\r\n", b"\n")
    need(sha(m.replace(b"Version,27.1;", b"Version,26.2;")) == MODEL_SHA,
         "Use the unmodified stock example from EnergyPlus 26.2 or 27.1")
    need(sha(w) == WEATHER_SHA, "Golden TMY3 input differs from the 26.2 distribution")
    return m.decode("utf-8"), w


def configure(base, period, export=False):
    need(period in ("day", "design", "year"), "unknown period")
    if period != "design":
        token = "Yes,                     !- Run Simulation for Sizing Periods"
        need(base.count(token) == 1, "unexpected sizing control")
        base = base.replace(token, "No,                      !- Run Simulation for Sizing Periods")
    if period == "day":
        base, n = re.subn(r"  RunPeriod,[^;]+;", "  RunPeriod,Test,7,21,,7,21,,Tuesday,Yes,Yes,No,Yes,Yes;", base)
        need(n == 1, "unexpected run period")
    if period == "year":
        # Limit the annual database to the outputs we actually inspect.
        base = re.sub(r"(?im)^  (?:Output:[^,]+|OutputControl:[^,]+),[^;]+;[^\n]*", "", base)
    if export:
        # Horizontal overhang on the east facade, 2.5 m of projection.
        base += """
  Shading:Building:Detailed,East overhang,,4,
    15.24,0,4.60, 17.74,0,4.60, 17.74,15.24,4.60, 15.24,15.24,4.60;
  ShadowCalculation,PolygonClipping,Periodic,1,,,,,Yes;
"""
    else:
        base += """
  ShadowCalculation,Imported,Periodic,1,,,,,No;
  Schedule:File:Shading,shade.csv;
  Output:Variable,*,Schedule Value,Hourly;
"""
    for key, name in VARIABLES.values():
        base += f"  Output:Variable,{key},{name},Hourly;\n"
    return (base + "  Output:SQLite,Simple;\n").encode()


@functools.lru_cache(maxsize=1)
def calendar():
    def stamps():
        for i in range(365):
            day = (dt.date(2019, 1, 1) + dt.timedelta(days=i)).strftime("%m/%d")
            for stop in range(15, 1441, 15):
                yield f" {day} {stop // 60:02d}:{stop % 60:02d},"
    return tuple(stamps())


def table(labels, marker, comma=True, position=False):
    need(set(labels) == set(NAMES), "expected all six surfaces")
    names = [NAMES[k] for k in labels]
    head = ",".join(["Surface Name", *names] + (["()"] if marker else []))
    values = [f"{(i + 1) / 10:.2f}" if position else VALUES[k] for i, k in enumerate(labels)]
    tail = ",".join(values) + ("," if comma else "") + "\n"
    data = (head + "\n" + "".join(t + tail for t in calendar())).encode()
    return data, [float(v) for v in values]


def plan(suite):
    cases = []
    def pair(period, order, comma=True, positional=False):
        for mark in (False, True):
            cases.append((period, order, mark, comma, positional))
    if suite in ("short", "control"):
        for labels in EXAMPLES:
            pair("day", labels)
    if suite == "control":
        for labels in EXAMPLES:
            pair("design", labels)
            pair("day", labels, False)
        pair("day", "134FR22")
        pair("day", "134FR21")
    if suite == "matrix":
        for pattern in ("123", "112", "1123", "11223"):
            prefix = ("3" if "3" not in pattern else "") + "4FR"
            for perm in sorted(set(itertools.permutations(pattern))):
                pair("day", prefix + "".join(perm), True, True)
    need(cases and len(cases) == len(set(cases)), "unknown suite or duplicate case")
    return cases


def environment(exe, tmp, lib_dir):
    keep = ("SYSTEMROOT", "WINDIR", "COMSPEC", "SYSTEMDRIVE", "PATHEXT")
    env = {k: v for k, v in os.environ.items() if k.upper() in keep}
    env.update({k: str(tmp) for k in ("HOME", "USERPROFILE", "TEMP", "TMP", "TMPDIR", "APPDATA", "LOCALAPPDATA")})
    libs = [str(exe.parent)] + ([str(lib_dir)] if lib_dir else [])
    env.update(PATH=os.pathsep.join(libs + [os.defpath]), LD_LIBRARY_PATH=os.pathsep.join(libs),
               LANG="C", OMP_NUM_THREADS="1", TZ="UTC")
    return env


def write_case(folder, idf, weather, data):
    for path, blob in (("case.idf", idf), ("gold.epw", weather), ("shade.csv", data)):
        if blob is not None:
            with (folder / path).open("xb") as out:
                out.write(blob)


def simulate(folder, exe, period, lib_dir):
    args = ["-D"] if period == "design" else ["-w", "gold.epw"]
    proc = subprocess.run([str(exe), *args, "-d", "out", "case.idf"], cwd=folder,
                          env=environment(exe, folder, lib_dir), capture_output=True, timeout=360)
    out = folder / "out"
    msg = ((out / "eplusout.err").read_text("utf8", errors="replace") if (out / "eplusout.err").exists()
           else (proc.stdout + proc.stderr).decode("utf8", "replace")).replace(str(folder), "<case>")
    need(proc.returncode == 0 and "EnergyPlus Completed Successfully" in msg, msg[:1000] + msg[-350:])
    warns = [v.split("Warning **", 1)[1].strip() for v in msg.splitlines() if "** Warning **" in v]
    missing = sorted(set(re.findall(r"no schedule (?:was )?provided for (ZN001:[A-Z0-9]+)", msg, re.I)))
    return dict(version=msg.split(", YMD=")[0].splitlines()[0].removeprefix("Program Version,").strip(),
                warnings=warns, missing=missing, exit=proc.returncode, severe=msg.count("** Severe **"))


def reports(folder, hours):
    db = folder / "out" / "eplusout.sql"
    need(db.is_file(), "no SQLite database")
    with contextlib.closing(sqlite3.connect(str(db))) as conn:
        sql = """SELECT KeyValue,Name,ReportDataDictionaryIndex,Units
                 FROM ReportDataDictionary WHERE ReportingFrequency='Hourly' AND KeyValue IS NOT NULL"""
        keys = list(conn.execute(sql))
        out = {}
        schedules = {}
        for label, (key, var) in VARIABLES.items():
            [(idx, unit)] = [(i, u) for k, v, i, u in keys if k.upper() == key and v == var]
            vals = [v for (v,) in conn.execute(
                "SELECT Value FROM ReportData WHERE ReportDataDictionaryIndex=? ORDER BY TimeIndex", (idx,))]
            need(len(vals) == hours and all(map(math.isfinite, vals)), f"invalid series {label} {len(vals)}")
            out[label] = vals
        for k, v, idx, u in keys:
            if v != "Schedule Value" or not k.upper().endswith("_SHADING"):
                continue
            name = k[:-8].upper()
            need(name not in schedules, "duplicate output schedule")
            row = conn.execute(
                "SELECT COUNT(*), MIN(Value), MAX(Value) FROM ReportData WHERE ReportDataDictionaryIndex=?", (idx,)).fetchone()
            need(row[0] == hours, "bad schedule duration")
            schedules[name] = list(row[1:])
    return schedules, out


def one(case, exe, base, weather, lib_dir, keep=None):
    period, labels, mark, comma, positional = case
    csv, values = table(labels, mark, comma, positional)
    model = configure(base, period)
    if keep:
        keep.mkdir(parents=True, exist_ok=False)
        write_case(keep, model, weather, csv)
    start = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="shade-") as tmp:
        folder = Path(tmp)
        write_case(folder, model, weather, csv)
        meta = simulate(folder, exe, period, lib_dir)
        schedules, series = reports(folder, 48 if period == "design" else 24)
    row = dict(case=list(case), header=csv.partition(b"\n")[0].decode(), values=values,
               input_sha=sha(model), csv_sha=sha(csv), csv_rows=csv.count(b"\n")-1,
               schedules=schedules, elapsed=round(time.monotonic()-start, 6), **meta)
    if positional:
        row["series_sha"] = sha(json.dumps(series, sort_keys=True).encode())
    else:
        row["series"] = series
    return row


def compact(rows):
    summary = []
    for a, b in zip(rows[::2], rows[1::2]):
        row = dict(order=a["case"][1], period=a["case"][0], comma=a["case"][3],
                   deleted=sorted(a["schedules"].keys() - b["schedules"].keys()),
                   assigned={k:[v[0], b["schedules"][k][0]] for k, v in a["schedules"].items()
                             if k in b["schedules"] and b["schedules"][k] != v},
                   dummy=b["schedules"].get("()"), warnings=b["warnings"])
        if "series" in a:
            row["max_abs_delta"] = {k:max(abs(x-y) for x, y in zip(v, b["series"][k]))
                                    for k, v in a["series"].items()}
        summary.append(row)
    return summary


def cli():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe", required=True, type=Path)
    ap.add_argument("--model", type=Path)
    ap.add_argument("--weather", type=Path)
    ap.add_argument("--lib-dir", type=Path)
    ap.add_argument("--suite", choices=["short", "control", "matrix"], default="short")
    ap.add_argument("--jobs", type=int, choices=range(1, 9), default=1)
    ap.add_argument("--json", action="store_true", help="Emit full records")
    ap.add_argument("--keep", type=Path, help="Write the double-duplicate legacy input to a new directory")
    args = ap.parse_args()
    exe = args.exe.resolve(strict=True)
    base, weather = inputs(args.model or exe.parent / "ExampleFiles" / MODEL,
                           args.weather or exe.parent / "WeatherData" / WEATHER)
    def run(case):
        keep = args.keep if case == ("day", "1134FRR2", True, True, False) else None
        return one(case, exe, base, weather, args.lib_dir, keep)
    with futures.ThreadPoolExecutor(args.jobs) as pool:
        rows = list(pool.map(run, plan(args.suite)))
    print(json.dumps(rows if args.json else compact(rows), indent=None if args.json else 2, allow_nan=False))


if __name__ == "__main__":
    cli()
