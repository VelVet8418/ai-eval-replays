"""Recount a frozen study using only the Python standard library, with no network access."""
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(file):
    return hashlib.sha256((HERE / file).read_bytes()).hexdigest()


def check_files():
    inventory = (HERE / "SHA256SUMS.txt").read_text("utf8").splitlines()
    seen = set()
    for line in inventory:
        token, name = line.split("  ", 1)
        require(re.fullmatch(r"[a-zA-Z][a-zA-Z0-9._-]{0,100}", name), "invalid filename")
        require(name not in seen and not (HERE / name).is_symlink(), name)
        seen.add(name)
        require(sha(name) == token, f"file content differs: {name}")
    require({"README.md", "verify.py", "results.json"} <= seen, "missing evidence")
    require(seen == {p.name for p in HERE.iterdir() if p.is_file() and p.name != "SHA256SUMS.txt"},
            "unlisted or missing files")
    return json.loads((HERE / "results.json").read_bytes())

import base64
from collections import Counter
from itertools import product
import math
from statistics import median
import zlib


def identical(x, y, what):
    require(x == y, what + "  " + str(x)[:85] + " vs " + str(y)[:85])


def close(x, y, what, abs_tol=2e-13, rel_tol=2e-13):
    if isinstance(x, list):
        require(isinstance(y, list) and len(x) == len(y), what + " length")
        for a, b in zip(x, y):
            close(a, b, what, abs_tol, rel_tol)
    elif x is None or y is None or isinstance(x,(str,bool)) or isinstance(y,(str,bool)):
        identical(x, y, what)
    else:
        require(math.isclose(x, y, rel_tol=rel_tol, abs_tol=abs_tol), what + " " + str([x, y]))


def signature(v):
    raw = json.dumps(v, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def unpack(book):
    rows = {}
    keys = set()
    for entry in book["experiments"]:
        name = (entry["host"], entry["mode"], entry["fn"], *entry["args"])
        require(name not in rows and entry["host"] in book["env"], "duplicate or unknown experiment")
        require(entry["fn"] in book["files"] and entry["elapsed"] > 0, "experiment identity")
        require(entry["checked"].endswith("Z") and all(re.fullmatch(r"[a-f0-9]{64}",entry[k])
                for k in ("payload","run","key")), "experiment receipt")
        item = book["records"][entry["key"]]
        keys.add(entry["key"])
        require(signature(item)==entry["key"],"evidence hash")
        rows[name] = item
    identical(keys,set(book["records"]),"unused observations")
    return rows


def recheck():
    expected = check_files()
    encoded = (HERE/"records.b64").read_bytes()
    require(len(encoded)<12000000,"payload too large")
    body = base64.b64decode(b"".join(encoded.splitlines()),validate=True)
    buf = zlib.decompressobj()
    raw = buf.decompress(body,24000000)
    require(buf.eof and not buf.unused_data and not buf.unconsumed_tail, "compressed evidence")
    require(hashlib.sha256(raw).hexdigest()=="eb90edb3a2169cf097a424b7856334e6068a5e11e07839bd02517e88b97f35c6","evidence pin")
    book = json.loads(raw)
    for filename, tag in book["files"].items():
        require(sha(filename)==tag, "changed input " + filename)
    got = study(book)
    identical(got,expected,"recalculation differs from summary")
    return got

def validate_build(book, kind, driver, number, suites):
    data = unpack(book)
    identical(book["repo"], "NatLabRockies/EnergyPlus", "upstream repository")
    identical(book["develop"], "02713f12f9d19c8176761306646fe0014478b10d", "develop revision")
    identical(book["issue"], number, "issue")
    identical(book["source"]["git"], book["develop"], "source identity")
    identical(book["source"]["git_manifest"], "2e2106bb7db93d0800b5e18442dba7c0ac114f99874834c5fe71fea1d7c86a83", "tree")
    identical(book["source"]["files"], 11737, "file inventory")
    identical(book["source"]["skipped_symlinks"], 7, "macOS links")
    env = book["env"]
    fixed, red = kind + "fix", kind + "red"
    hosts = ["base", fixed] + (["linux", "windows"] if kind == "size" else [])
    identical(set(env), set(hosts + [red]), "binary inventory")
    require(len(data) == 9 + len(hosts) * len(suites), "experiment count")
    identities = {}
    tests = {}
    for host in ["base", red, fixed]:
        e = env[host]
        identical(e["rpath"], "$ORIGIN", "isolated binary")
        require(e["exit"] == 0 and "27.1.0" in e["version"], "build")
        identities[host] = e["files"][e["loaded"]]
        identical(identities[host], e["files"]["libenergyplusapi.so"], "runtime library")
        for label in ([kind] if host == red else [kind, "pump", "plant", "full"]):
            seed = number if label == "plant" else 0
            row = data[host, label, driver + ".patch", str(seed)]
            identical(row["origin"], "$ORIGIN", "test isolation")
            identical(row["library"], identities[host], "test binding")
            identical(row["binary"], e["files"]["energyplus_tests"], "build test identity")
            identical(row["seed"], seed, "shuffle seed")
            seen = set()
            failing = set()
            for name, status, result, failures in row["rows"]:
                require(name not in seen and status == "RUN" and result == "COMPLETED", "test was not run")
                seen.add(name)
                if failures:
                    failing.add(name.split(".", 1)[1])
            tests[host, label] = seen
            identical(row["totals"]["tests"], len(seen), "test total")
            identical(row["totals"]["failures"], len(failing), "failed count")
            require(not row["totals"]["errors"] and not row["totals"]["disabled"], "disabled/error")
            expected = set()
            if host == red:
                expected = ({"HeatingSimulate_AirSource_AWHP_AutosizedCapacity"} if kind == "size" else
                            {"LeavingSetpointModulatedFlow_AWHP", "calcOpMode_AWHP_HeatingAvailability"})
                require(row.get("diagnostics"), "missing failure details")
            identical(failing, expected, "reproduction")
            identical(row["exit"], int(bool(expected)), "test exit code")
    identical(identities[red], identities["base"], "regression test uses original implementation")
    require(identities[fixed] != identities["base"], "independent repaired library")
    original = env["base"]["sources"]
    changes = {k for k in original if original[k] != env[fixed]["sources"][k]}
    test_paths = {k for k in original if original[k] != env[red]["sources"][k]}
    identical(test_paths, {"tst/EnergyPlus/unit/PlantLoopHeatPumpEIR.unit.cc"}, "only test applied")
    for name in test_paths:
        identical(env[red]["sources"][name], env[fixed]["sources"][name], "identical regression tests")
    identical(changes, test_paths | {"src/EnergyPlus/PlantLoopHeatPumpEIR.cc"} |
              ({"src/EnergyPlus/PlantLoopHeatPumpEIR.hh"} if kind == "gate" else set()), "patch scope")
    identical(changes, set(env[fixed]["formatted"]), "format checks")
    identical(tests[red, kind], tests[fixed, kind], "red and green inventories")
    for group in (kind, "pump", "plant", "full"):
        added = {"EnergyPlusFixture.calcOpMode_AWHP_HeatingAvailability"} if kind == "gate" else set()
        identical(tests[fixed, group], tests["base", group] | added, "matched test list")
    identical(len(tests["base", "full"]), 2643, "base test count")
    summary = dict(base_passed=2643, full_passed=len(tests[fixed, "full"]), regression_failures=(1 if kind == "size" else 2),
                   focused_passed=len(tests[fixed, kind]), heat_pump_passed=len(tests[fixed, "pump"]),
                   shuffled_passed=len(tests[fixed, "plant"]), seed=number)
    groups = {}
    for host in hosts:
        for suite in suites:
            obs = data[host, suite, driver + ".py"]
            spec = obs["spec"]
            identical([spec["host"], spec["mode"], spec["program"]], [host, suite, driver + ".py"], "execution details")
            identical(spec["scripts"], {driver + ".py": book["files"][driver + ".py"]}, "replayed source")
            identical(spec["exe"], env[host]["files"]["energyplus.exe" if host == "windows" else "energyplus"], "CLI")
            if host in identities:
                identical(spec["library"], identities[host], "CLI library")
            for row in obs["records"]:
                key = row["case"][0]
                suffix = "" if key == "both" else "_" + key + "_only"
                identical(row["source"], spec["inputs"]["PlantLoopHeatPump_EIR_AirSource_and_AWHP" + suffix + ".idf"], "IDF input")
                identical(row["version"], env[host]["version"], "version")
                require(re.fullmatch("[a-f0-9]{64}", row["input_sha"]), "input digest")
            groups[host, suite] = obs
    return groups, summary

def dispatch_cases(scope):
    if scope == "buffered":
        methods, pairs, singles = "LCHB+-Z", "__ 11 00 0_ _0 AA PP AP PA BB B1 1B FF NN DD", "_10APBFND"
    elif scope == "pulse":
        methods, pairs, singles = "LCHB+", "__ U_ _U V_ _V UV VU UU VV", "_UV"
    else:
        methods, pairs, singles = "L", "__ 11 00 0_ _0 AP PA FF NN", "_10FNA"
    return ([["both", m, h, c] for m in methods for h, c in pairs.split()] +
            [["heating", "L", h, "_"] for h in singles] + [["cooling", "L", "_", c] for c in singles])


def gates():
    constants = {"0": 0, "1": 1, "F": .5, "N": -.5, "D": 0, "+": 2, "-": -2, "Z": 0}
    wanted = {k: [v] * 288 for k, v in constants.items()}
    for tag in "APBUV":
        wanted[tag] = [int({"A": i < 72, "P": i >= 72, "B": 18 <= i < 54 or 90 <= i < 126,
                            "U": i != 23, "V": i != 110}[tag]) for i in range(144)] * 2
    return wanted


def inspect_dispatch(obs, scope, repaired):
    expected = dispatch_cases(scope)
    identical([row["case"] for row in obs["records"]], expected, "case inventory")
    table = obs["table"]
    for key, value in table.items():
        identical(signature(value), key, "series hash")
    failures = {("both", "L", h, c) for h, c in ["00", "0_", "_0", "AP", "PA"]} | {
        ("heating", "L", "0", "_"), ("cooling", "L", "_", "0")}
    positions = [[day, minute, 10] for day in (1, 2) for minute in range(10, 1441, 10)]
    schedule = gates()
    used = set()
    counts = Counter(attempted=0, completed=0, hot=0, cold=0, with_warnings=0, heat_when_off=0,
                     cool_when_off=0, electric_when_off=0, active=0, returns=0, available_active=0)
    output = {}
    for row in obs["records"]:
        counts["attempted"] += 1
        key = tuple(row["case"])
        kind, method, heating, cooling = key
        if scope == "native" and repaired and key in failures:
            require(row["exit"] != 0 and "energy" not in row, "warmup is not a zero trace")
            text = "\n".join(row["diagnostics"])
            direction = "cold" if kind == "heating" or (heating, cooling) == ("0", "_") else "hot"
            require("During Warmup" in text and "CheckForRunawayPlantTemps" in text and "too " + direction in text, "runaway check")
            counts[direction] += 1
            continue
        identical(row["exit"], 0, "EnergyPlus exit")
        counts["completed"] += 1
        if scope == "native" and repaired and kind != "both" and "A" in key[2:]:
            require(any("out of range" in s for s in row["warnings"]), "expected water property warnings")
            counts["with_warnings"] += 1
        else:
            require(not row["warnings"], "unexpected warning")
        used.update(row[k] for k in ("grid", "days", "energy", "schedules"))
        identical(table[row["grid"]], positions, "10-minute grid")
        days = table[row["days"]]
        require(len(days) == 2 and "SUMMER" in days[0][1] and "HTG" in days[1][1] and
                all(x[2] == 1 for x in days), "design days")
        actual = table[row["schedules"]]
        identical(actual, schedule, "measured schedule signals")
        energy = table[row["energy"]]
        identical(set(energy), {"heating", "cooling"} if kind == "both" else {kind}, "reported sides")
        output[key] = energy
        for mode, series in energy.items():
            heat = mode == "heating"
            permit = actual.get(heating if heat else cooling, [1] * 288)
            # The stock paired example produces no activity for negative or zero mode requests on either build.
            # This reproduces an existing mode-sign limitation, not an assertion of the intended direction.
            demand = [method not in "-Z" and (i >= 144) == heat for i in range(288)]
            expected_active = [d and (not repaired or v != 0) for d, v in zip(demand, permit)]
            for measure in ("thermal", "electric"):
                values = series[measure]
                identical(series[measure + "_n"], 288, "system readings")
                require(len(values) == 288 and all(isinstance(v, int) and v >= 0 for v in values), "millijoule ledger")
                identical([v > 0 for v in values], expected_active, "mode activity " + str((key, mode, measure)))
                label = ("heat_when_off" if heat else "cool_when_off") if measure == "thermal" else "electric_when_off"
                counts[label] += sum(x > 0 and not s for x, s in zip(values, permit))
            counts["active"] += sum(expected_active)
            counts["available_active"] += sum(bool(x) and bool(s) for x, s in zip(series["thermal"], permit))
            if scope == "pulse" and repaired:
                for i in range(1, 287):
                    if demand[i] and permit[i] == 0:
                        require(series["thermal"][i-1] > 0 and series["thermal"][i] == 0 and series["thermal"][i+1] > 0,
                                "failed stop/restart")
                        counts["returns"] += 1
    identical(used, set(table), "unreferenced series")
    return dict(counts), output


def study(book):
    scopes = ["native", "buffered", "pulse"]
    obs, unit = validate_build(book, "gate", "availability", 12024, scopes)
    totals = {}
    for scope in scopes:
        old, new = obs["base", scope], obs["gatefix", scope]
        identical([r["input_sha"] for r in old["records"]], [r["input_sha"] for r in new["records"]], "same IDF")
        original, before = inspect_dispatch(old, scope, False)
        proposed, after = inspect_dispatch(new, scope, True)
        same = [key for key in before if set(key[2:]) <= set("_1FN")]
        for key in same:
            identical(before[key], after[key], "blank or nonzero energy traces")
        if scope in ("buffered", "pulse"):
            identical(original["available_active"], proposed["available_active"], "unblocked demand still served")
        result = {"original": original, "proposed": proposed, "unchanged_nonzero_or_blank": len(same)}
        if scope == "buffered":
            identical(original["heat_when_off"] + original["cool_when_off"], 9648, "original gate overlap")
            for key in [("both", "L", "0", "0"), ("both", "L", "D", "D")]:
                identical(before[key], before["both", "L", "_", "_"], "ignored gates before")
                for item in after[key].values():
                    identical(sum(item["thermal"]) + sum(item["electric"]), 0, "closed gates")
            result["paired_blank_kWh"] = {k: round(sum(v["thermal"]) / 3.6e9, 6) for k, v in before["both", "L", "_", "_"].items()}
        if scope == "pulse":
            identical(proposed["returns"], 64, "restart count")
        if scope == "native":
            identical([proposed["hot"], proposed["cold"], proposed["with_warnings"]], [5, 2, 2], "thermal limits")
        identical(proposed["heat_when_off"] + proposed["cool_when_off"] + proposed["electric_when_off"], 0, "no closed-mode output")
        totals[scope] = result
    return dict(issue=12024, author=book["author"], revision=book["develop"], unit=unit, **totals,
                limits="Linux CPU design days. Negative mode control is already inactive in this fixture. No EMS program or annual load run.")


if __name__ == "__main__":
    outcome = recheck()
    print("PASS 12024 | 123 buffered pairs |", outcome["pulse"]["proposed"]["returns"], "restarts |",
          outcome["native"]["proposed"]["hot"] + outcome["native"]["proposed"]["cold"],
          "warmup exits retained |", outcome["unit"]["full_passed"], "unit tests")
