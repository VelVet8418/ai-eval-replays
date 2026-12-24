"""Recalculate the two Parquet rounds and check the native outcome records offline."""
from pathlib import Path
from datetime import datetime
from statistics import median
from functools import lru_cache
import gzip
import hashlib
import itertools
import json
import math
import sys

D = Path(__file__).resolve().parent
INPUT = "0627ff529d8467154fe38478ae009655f5fea1b097bc25914f586fe894a80b9d"
STRESS = "eb61c2c8ba8f41cd2c71d5bbc46afb299a7f6a1b8dca9815e25ba05cef6cef2a"
PIN = "054f32b5c7a168003d230e34288f689955fd9866"
FULL = "0b973ef7ec26993896884a2cbfde640706390261778b4dc7a221ccb95b539ae2"
RECORDS = "f995e1b6c7f90972bdf464c86c17b3c1fe4ce77c38d1b3c2a6856e63e8766591"
SCRIPTS = {
    "initial": "f9c07e5bc5e8ecbda854de41061826ec4a6400eb94ab54695279ea85804d92c3",
    "confirmed": "fbbe921ab1d366e81234189dea81b691200ceae77f341e086dfdaad3501e8053",
    "limits": "120b24337ac9f4060c12f798c0ceb103007840cb4ec20ac606a72836428d7b5b",
}
MODULES = {
    "whole": "8945db7396864eabad1d4fee738a9f50c052d0e5c83b5d94c1c5bcc3b5351872",
    "batch": "3a7013d2a5b0d074a9e9025d0e08dfbe70cb4edfac2edc42c303aefdec0ef7a1",
    "slice": "cbe73dbb223559e1a3978cde4317fa3428f027ad27f4b3113c84e465ca5e36bc",
}
HOSTS = {"Windows": 3, "Linux": 6}
ORDERS = list(itertools.permutations(MODULES))


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def equal(actual, expected):
    def encode(obj):
        return json.dumps(obj, allow_nan=False, sort_keys=True)
    assert encode(actual) == encode(expected)


def driver(name):
    content = (D / "drivers" / (name + ".py.txt")).read_bytes().replace(b"\r\n", b"\n")
    # The captured Windows limits driver used CRLF on just its final line.
    if name == "limits":
        assert content.endswith(b"\n")
        content = content[:-1] + b"\r\n"
    assert digest(content) == SCRIPTS[name]
    return content


def read():
    if not __debug__:
        raise RuntimeError("Run without -O or -OO")
    for name in SCRIPTS:
        driver(name)
    b = gzip.decompress((D / "records.json.gz").read_bytes())
    assert digest(b) == RECORDS
    return json.loads(b)


def controls():
    out = [dict(kind="hive", cap=1, whole=1, batch="KeyError", slice=1)]
    for bad in (1024, 1025):
        for cap in (-1, 0, 1, 1023, 1024, 1025, None):
            row = dict(kind="date" + str(bad), cap=cap)
            for mode in MODULES:
                result = "OverflowError"
                if mode == "batch" and bad == 1025 and cap is not None and cap <= 1024:
                    result = max(0, cap)
                if mode == "slice" and cap is not None and 0 < cap < bad:
                    result = cap
                row[mode] = result
            out.append(row)
    return out


def correctness(obj):
    assert set(obj) == set(HOSTS)
    w, l = obj["Windows"], obj["Linux"]
    equal(l, dict(w, system="Linux"))
    equal([w["system"], w["python"], w["pyarrow"], w["revision"], w["input_sha256"], w["source_sha256"]],
          ["Windows", "3.12.4", "19.0.1", PIN, INPUT, MODULES])
    equal([w["limits"], w["matched"], w["rows"], w["row_groups"], w["batch_rows"]], [167, 501, 162, 1, [162]])
    equal(w["controls"], controls())
    rows = w["runs"]
    equal([r["cap"] for r in rows], [*range(-1, 164), None, 2**80])
    prefixes = {}
    for r in rows:
        cap = r["cap"]
        n = 162 if cap is None else min(162, max(0, cap))
        h, b = r["reference"], r["lf_bytes"]
        assert type(b) is int and len(h) == 64 and bytes.fromhex(h).hex() == h
        equal(r, dict(cap=cap, count=n, lf_bytes=b, reference=h, batch=h, slice=h, whole=h))
        equal(prefixes.setdefault(n, [b, h]), [b, h])
    equal(prefixes[0], [0, digest(b"")])
    equal(prefixes[162], [95118, FULL])
    assert len(prefixes) == len({item[1] for item in prefixes.values()}) == 163
    assert all(prefixes[i][0] < prefixes[i+1][0] for i in range(162))
    assert sum(r["count"] for r in rows) == 13689
    return prefixes


@lru_cache(maxsize=1)
def stress():
    h = hashlib.sha256()
    data = {}
    size = 0
    for j in range(65536):
        line = b'{"turns": ["case %06d ' % j + b"g" * 245 + b'"]}\n'
        h.update(line)
        size += len(line)
        if j + 1 in (1, 1025, 65536):
            data[j + 1] = [size, h.hexdigest()]
    return data


def profiles(prefixes):
    result = []
    for src, nums, labels, repeats in [("lbpp", (1, 16, 162), prefixes, 11), ("stress", (1, 1025, 65536), stress(), 1)]:
        for n in nums:
            size, token = labels[n]
            result.append(dict(input=src, cap=n if n != nums[-1] else None, rows=n, bytes=size, out=token, inner=repeats))
    return result


def clocks(probe):
    assert set(probe) == {"light", "heavy"}
    for before, after in probe.values():
        for row in (before, after):
            assert all(type(n) is int and n > 0 for n in row.values())
            assert row["VmHWM"] >= row["VmRSS"]
        assert 28 * 2**20 < after["VmHWM"] - before["VmHWM"] < 35 * 2**20
    low, high = probe["light"], probe["heavy"]
    assert low[0]["resource_peak"] < low[1]["resource_peak"] < high[0]["resource_peak"]
    assert high[0]["resource_peak"] == high[1]["resource_peak"]
    assert high[0]["resource_peak"] > 135 * 2**20 and high[0]["VmHWM"] < 20 * 2**20


def reduce_run(record, host, phase, workloads):
    equal([record[k] for k in ("system", "workers", "script", "python", "pyarrow", "modules", "io_threads", "arrow_threads")],
          [host, HOSTS[host], SCRIPTS[phase], "3.12.4", "19.0.1", MODULES, 1, 1])
    equal(record["sizes"], {"lbpp": 286619, "stress": 58625676})
    equal(record["hashes"], {"lbpp": INPUT, "stress": STRESS})
    equal(record["profiles"], workloads)
    elapsed = (datetime.fromisoformat(record["ended"]) - datetime.fromisoformat(record["started"])).total_seconds()
    assert elapsed > 0 and math.isfinite(record["wall"]) and abs(elapsed-record["wall"]) < 0.1
    rows = record["runs"]
    assert len(rows) == 108
    slots = {}
    for j, r in enumerate(rows):
        block, index = divmod(j, 18)
        shift, pos = divmod(index, 3)
        key = (shift + block) % 6
        v = ORDERS[block][pos]
        fields = dict(**workloads[key], block=block, position=pos, variant=v, source_sha256=MODULES[v])
        equal({k: r[k] for k in fields}, fields)
        for field in ("wall_ns", "cpu_ns"):
            values = r[field]
            assert len(values) == r["inner"] and all(type(n) is int and n >= (field == "wall_ns") for n in values)
        assert type(r["peak_bytes"]) is type(r["warm_peak_bytes"]) is int
        assert r["peak_bytes"] >= r["warm_peak_bytes"] > 0
        assert type(r["arrow_allocated"]) is int and r["arrow_allocated"] >= 0
        slots[key, block, v] = r
    assert len(slots) == 108 and sum(r["inner"] for r in rows) == 648
    results = []
    for key, p in enumerate(workloads):
        wall = {v: [median(slots[key, i, v]["wall_ns"]) for i in range(6)] for v in MODULES}
        out = dict(input=p["input"], rows=p["rows"], ms={v: round(median(wall[v])/1e6, 5) for v in MODULES})
        if phase == "confirmed":
            out["peak_mib"] = {v: round(median(slots[key, i, v]["peak_bytes"] for i in range(6))/2**20, 4)
                               for v in MODULES}
        for v in ("batch", "slice"):
            ratios = [a/b for a, b in zip(wall["whole"], wall[v])]
            out[v] = dict(median=round(median(ratios), 6), wins=sum(t > 1 for t in ratios),
                          low=round(min(ratios), 6), high=round(max(ratios), 6), ratios=[round(t, 6) for t in ratios])
        results.append(out)
    return results


def summarize(obj):
    meta = obj["input"]
    equal([meta[k] for k in ("bytes", "rows", "groups", "revision", "sha256", "url")],
          [286619, 162, 1, PIN, INPUT, "https://huggingface.co/datasets/CohereLabs/lbpp/resolve/" + PIN + "/python/test.parquet"])
    assert len(set(meta["fields"])) == len(meta["fields"]) == 10 and "instruction" in meta["fields"]
    workloads = profiles(correctness(obj["correctness"]))
    clocks(obj["clock_control"])
    rows = obj["measurements"]
    assert set(rows) == {"initial", "confirmed"} and len(obj["frozen"]) == 2
    start, later = map(datetime.fromisoformat, obj["frozen"])
    result = dict(limits=167, matched_per_host=501, control_conversions_per_host=45,
                  measurement_processes=432, timed_conversions=2592, groups=6, median_ratio="whole / candidate")
    for phase in ("initial", "confirmed"):
        assert set(rows[phase]) == set(HOSTS)
        result[phase] = {}
        for host in HOSTS:
            run = rows[phase][host]
            d = datetime.fromisoformat(run["started"])
            if phase == "initial":
                assert start < d < datetime.fromisoformat(run["ended"]) < later
            else:
                assert later < d
            result[phase][host] = reduce_run(run, host, phase, workloads)
    return result


def verify(obj):
    equal(summarize(obj), json.loads((D / "summary.json").read_bytes()))


if __name__ == "__main__":
    verify(read())
    print("Checked 501 LBPP conversions per host and 2,592 timed conversions across two rounds.")
