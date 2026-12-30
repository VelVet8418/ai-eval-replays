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
    require(hashlib.sha256(raw).hexdigest()=="122f99f9112d00adebcf8d86376f911bb4f446ca5e5a336ec4275c67ffb9961c","evidence pin")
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

def study(book):
    groups, unit = validate_build(book, "size", "sizing", 12080, ["grid"])
    identical(book["release"], "4bd7a1f26fb749a83257855aba6760e26c8a3c8f", "release")
    cases = [[side, "stock"] for side in ("heating", "cooling", "both")]
    cases += [["heating", "grid", f, dt, a] for f, dt, a in product((.004, .005, .006), (8, 11, 14), (1.0, 1.15))
              if (f, dt, a) != (.005, 11, 1.0)]
    cases += [["heating", "hard"], ["both", "autoheat"], ["cooling", "autocool"], ["both", "autoboth"]]
    # Default water table in FluidProperties.cc. Linear interpolation at 5.05 C and the 60 C knot.
    fraction = (5.05 - 5.0) / 5.0
    chilled = (999.9 + fraction * (999.7 - 999.9)) * (4198 + fraction * (4191 - 4198))
    hot = 983.2 * 4185
    counts = Counter()
    air = "Design Size Rated Air Volume Flow Rate in Heating Mode [m3/s]"
    heat = "Design Size Rated Heating Capacity [W]"
    cool = "Design Size Rated Cooling Capacity [W]"
    baseline = groups["base", "grid"]["records"]
    final = groups["sizefix", "grid"]["records"]
    for (host, suite), data in groups.items():
        records = data["records"]
        identical([r["case"] for r in records], cases, "design cases")
        identical(len({r["input_sha"] for r in records}), len(cases), "distinct inputs")
        for row, prev in zip(records, baseline):
            case, values = row["case"], row["values"]
            side, method = case[:2]
            require(row["exit"] == 0 and len(row["days"]) == 2 and all(t == 1 for _, t in row["days"]), "design days")
            counts["runs"] += 1
            if method == "stock":
                raw = row["unmodified"]
                identical(raw["input_sha"], row["source"], "unmodified example")
                identical(raw["eio"], row["eio"], "SQLite did not change sizes")
                require(not raw["exit"] and not raw["warnings"], "stock run")
                counts["runs"] += 1
            identical(set(values), set(row["eio"]), "EIO and SQLite fields")
            identical(len(values), 6 if side == "both" else 3, "reported fields")
            for key, value in values.items():
                require(value > 0, "positive size")
                close(float(row["eio"][key]), value, "printed precision", rel_tol=5e-6)
            if host in ("windows", "linux"):
                identical(row["input_sha"], groups["linux", "grid"]["records"][cases.index(case)]["input_sha"], "matched release inputs")
                expected_warnings = 15 if method == "autoboth" else 0
                identical(sum(row["warnings"].values()), expected_warnings, "release warnings")
                require(all("Maximum iterations" in x for x in row["warnings"]), "warning class")
            else:
                identical(row["input_sha"], prev["input_sha"], "matched develop inputs")
                require(not row["warnings"], "develop warnings")
            if host != "sizefix":
                identical(row["eio"], prev["eio"], "unpatched EIO")
            if side in ("heating", "both"):
                f, dt, factor = case[2:] if method == "grid" else (0.005, 11, 1)
                # The heating loop and pump both retain the example's 0.005 m3/s maximum.
                if f > .005 and host == "sizefix":
                    counts["limited_flow_cases"] += 1
                f = min(f, .005)
                close(values["Design Size Rated Water Volume Flow Rate in Heating Mode [m3/s]"], f * factor, "water flow")
                if method == "hard" or side == "both" and method == "stock":
                    identical(values["User-Specified Rated Heating Capacity [W]"], 240000 if method == "hard" else 80000, "hard-sized heat")
                else:
                    expected = f * dt * factor * (hot if host == "sizefix" else chilled)
                    close(values[heat], expected, "water property check", abs_tol=1e-6)
            if side in ("cooling", "both"):
                cf = (.02 if side == "both" else .005) * .9
                close(values["Design Size Rated Water Volume Flow Rate in Cooling Mode [m3/s]"], cf, "cooling flow")
                if method in ("autocool", "autoboth"):
                    close(values[cool], cf * 4 * chilled, "cooling capacity", abs_tol=1e-6)
                else:
                    identical(values["User-Specified Rated Cooling Capacity [W]"], 800000, "hard-sized cool")
            if host == "sizefix":
                changed = {k for k, v in values.items() if v != prev["values"][k]}
                identical(changed, {heat, air} if heat in values else set(), "scope of effect")
                counts["unchanged_fields"] += len(values) - len(changed)
                if heat in values:
                    close(values[air] / prev["values"][air], hot / chilled, "air flow ratio")
                    counts["heating_changed"] += 1
                counts["cooling_controls"] += int(side != "heating")
                counts["hard_heat_controls"] += int(side != "cooling" and heat not in values)
    identical(counts["runs"], 108, "all executions")
    identical(counts["heating_changed"], 20, "automatic heating cases")
    def stock(r):
        return dict(capacity_W=r["values"][heat], airflow_m3_s=r["values"][air], printed=r["eio"])
    return dict(issue=book["issue"], author=book["author"], revision=book["develop"], unit=unit,
                per_runtime_cases=len(cases), counts=dict(counts), original=stock(baseline[0]), proposed=stock(final[0]),
                capacity_reduction_pct=round((1-hot/chilled)*100, 6), warnings_26_2_per_os_in_autoboth=15,
                limits="Design days only. Windows and Linux 26.2 are release controls. Both develop builds are Linux CPU.")


if __name__ == "__main__":
    result = recheck()
    print("PASS 12080 |", result["counts"]["runs"], "design runs |", result["counts"]["heating_changed"],
          "heating cases corrected |", result["unit"]["full_passed"], "unit tests")
