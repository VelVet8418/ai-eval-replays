"""Run a full year, export simulated east-wall shading, then re-import copies.

The duplicated labels and legacy marker are deliberately introduced during
the re-import. They are not produced by EnergyPlus in this model.
"""
import argparse
from collections import Counter
import concurrent.futures as futures
import contextlib
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_shading as core

SCALE = 10 ** 6
OVERHANG = """
  Shading:Building:Detailed,East overhang,,4,
    15.24,0,4.60, 17.74,0,4.60, 17.74,15.24,4.60, 15.24,15.24,4.60;
"""


def model(base, export):
    base = base.replace("MinimalShadowing,", "FullExterior,")
    core.need("FullExterior," in base, "full exterior shading not enabled")
    body = core.configure(base, "year", export)
    if not export:
        body += OVERHANG.encode()
    core.need(body.count(b"Shading:Building:Detailed,East overhang") == 1, "overhang")
    return body


def parse(blob):
    lines = blob.decode("ascii").splitlines()
    core.need(len(lines) == 35041, "expected a full non-leap year")
    header = lines[0].rstrip(",").split(",")
    core.need(len(header) == len(set(header)) == 9 and header[0] == "Surface Name", "unusual header")
    core.need(set(header[1:]) == {"EAST OVERHANG", "Mir-EAST OVERHANG", *core.NAMES.values()}, "surface names")
    rows = []
    for stamp, line in zip(core.calendar(), lines[1:]):
        cells = line.rstrip(",").split(",")
        core.need(len(cells) == len(header) and cells[0].strip() == stamp.rstrip(",").strip(), "time or column mismatch")
        rows.append(cells)
    return header, rows


def reordered(table, labels, mark):
    header, rows = table
    names = ["Surface Name", "EAST OVERHANG", "Mir-EAST OVERHANG"] + [core.NAMES[k] for k in labels]
    indices = [header.index(k) for k in names]
    first = ",".join(names) + (",()" if mark else "")
    return (first + "\n" + "".join(",".join(row[i] for i in indices) + ",\n" for row in rows)).encode()


def hourly(table, label):
    header, rows = table
    idx = header.index(core.NAMES[label])
    return [sum(float(r[idx]) for r in rows[i:i+4]) / 4 for i in range(0, len(rows), 4)]


def read(db, key):
    with contextlib.closing(sqlite3.connect(str(db))) as c:
        return [n for n, in c.execute("""SELECT x.Value FROM ReportData x JOIN ReportDataDictionary d
          USING (ReportDataDictionaryIndex) WHERE d.Name='Schedule Value' AND d.ReportingFrequency='Hourly'
          AND upper(d.KeyValue)=? ORDER BY x.TimeIndex""", (key.upper() + "_SHADING",))]


def fixed(values):
    core.need(len(values) == 8760 and all(math.isfinite(x) for x in values), "annual series")
    return [round(x * SCALE) for x in values]


def identity(values):
    return hashlib.sha256(json.dumps(values, separators=(",", ":")).encode()).hexdigest()


def run(exe, base, weather, libs, jobs):
    start = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="ep-export-") as t:
        folder = Path(t)
        doc = model(base, True)
        core.write_case(folder, doc, weather, None)
        meta = core.simulate(folder, exe, "year", libs)
        export = (folder / "out" / "eplusshading.csv").read_bytes().replace(b"\r\n", b"\n")
        _, direct = core.reports(folder, 8760)
    table = parse(export)
    expected = {k:hourly(table, k) for k in ("2","R")}
    partial = sum(0 < float(row[table[0].index(core.NAMES["2"])]) < 1 for row in table[1])
    core.need(partial > 0, "expected partial shade for some hours")
    def enter(pair):
        order, mark = pair
        csv = reordered(table, order, mark)
        idf = model(base, False)
        with tempfile.TemporaryDirectory(prefix="ep-reimport-") as t:
            p = Path(t)
            core.write_case(p, idf, weather, csv)
            stats = core.simulate(p, exe, "year", libs)
            schedules, observed = core.reports(p, 8760)
            w = read(p / "out" / "eplusout.sql", core.NAMES["2"])
            dummy = read(p / "out" / "eplusout.sql", "()")
            for tag, v in [("wall",w), ("dummy",dummy)]:
                if v:
                    observed[tag] = v
        return dict(case=list(pair), input_sha=core.sha(idf), csv_sha=core.sha(csv),
                    header=csv.partition(b"\n")[0].decode(), schedules=schedules, series=observed, **stats)
    pairs = [(labels, mark) for labels in core.EXAMPLES for mark in (False, True)]
    with futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        returned = list(pool.map(enter, pairs))
    storage = {}
    def intern(arrays):
        refs = {}
        for key, values in arrays.items():
            ints = fixed(values)
            h = identity(ints)
            if h in storage:
                core.need(storage[h] == ints, "series identity")
            else:
                storage[h] = ints
            refs[key] = h
        return refs
    for r in returned:
        r["series"] = intern(r["series"])
    return dict(export=dict(input_sha=core.sha(doc), csv_sha=core.sha(export), headers=table[0], rows=len(table[1]),
                            partially_shaded_quarters=partial, expected=intern(expected), direct=intern(direct), **meta),
                runs=returned, scale=SCALE, series=storage, elapsed=round(time.monotonic()-start, 5))


def summary(data):
    result = []
    for a,b in zip(data["runs"][::2], data["runs"][1::2]):
        row = dict(order=a["case"][0], warnings=b["warnings"])
        for name in core.VARIABLES:
            x,y = [data["series"][r["series"][name]] for r in (a,b)]
            diffs = [abs(j-i) for i,j in zip(x,y)]
            row[name] = dict(above_one_millionth=sum(d>1 for d in diffs), peak=max(diffs)/SCALE)
        result.append(row)
    return result


def cli():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--exe", type=Path, required=True)
    p.add_argument("--model", type=Path)
    p.add_argument("--weather", type=Path)
    p.add_argument("--lib-dir", type=Path)
    p.add_argument("--jobs", type=int, choices=range(1,7), default=1)
    p.add_argument("--suite", choices=["annual"], default="annual")
    p.add_argument("--json", action="store_true")
    args=p.parse_args()
    exe=args.exe.resolve(strict=True)
    base, weather = core.inputs(args.model or exe.parent / "ExampleFiles" / core.MODEL,
                                args.weather or exe.parent / "WeatherData" / core.WEATHER)
    data = run(exe, base, weather, args.lib_dir, args.jobs)
    print(json.dumps(data if args.json else summary(data), allow_nan=False))


if __name__ == "__main__":
    cli()
