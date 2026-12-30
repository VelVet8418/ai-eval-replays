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
    require(hashlib.sha256(raw).hexdigest()=="30b96616e1f4b877bf1c9bc7ab063ce1f09752e82bb86351f3335bdfc884117c","evidence pin")
    book = json.loads(raw)
    for filename, tag in book["files"].items():
        require(sha(filename)==tag, "changed input " + filename)
    got = study(book)
    identical(got,expected,"recalculation differs from summary")
    return got

"""Recount test lists, binary identities, reported commands and every ten-minute interval."""


def machines(book, group, main, before, after, failed, expected, seed):
    identical(book["group"], group, "study")
    identical(book["repo"], "NatLabRockies/EnergyPlus", "upstream")
    identical(book["develop"], "02713f12f9d19c8176761306646fe0014478b10d", "baseline")
    src = book["source"]
    identical(src["git"], book["develop"], "source")
    identical(src["git_manifest"], "2e2106bb7db93d0800b5e18442dba7c0ac114f99874834c5fe71fea1d7c86a83", "source files")
    identical([src["files"], src["skipped_symlinks"]], [11737, 7], "tree inventory")
    groups, labs, obs = {}, {}, {}
    raw = unpack(book)
    env = book["env"]
    for host, e in env.items():
        if host in ("windows", "linux"):
            require("26.2.0-4bd7a1f26f" in e["version"] and e["asset"]["digest"].startswith("sha256:"), "release")
            continue
        identical([e["rpath"], e["exit"]], ["$ORIGIN", 0], "isolated binary")
        identical(e["files"][e["loaded"]], e["files"]["libenergyplusapi.so"], "library alias")
        require("27.1.0" in e["version"] and e["compile_seconds"]>0, "compiled CLI")
        labs[host] = e["files"][e["loaded"]]
    identical(labs[before], labs[failed], "red uses original production code")
    require(labs[after] != labs[failed], "distinct implementation")
    cc, hh, tt = ("src/EnergyPlus/PlantLoopHeatPumpEIR.cc", "src/EnergyPlus/PlantLoopHeatPumpEIR.hh",
                  "tst/EnergyPlus/unit/PlantLoopHeatPumpEIR.unit.cc")
    for h in (before, after, failed):
        identical(set(env[h]["sources"]), {cc, hh, tt}, "source inventory")
    for f in (cc, hh):
        identical(env[failed]["sources"][f], env[before]["sources"][f], "original behavior")
    identical(env[after]["sources"][tt], env[failed]["sources"][tt], "same C++ test on both builds")
    identical(env[after]["sources"][hh], env[before]["sources"][hh], "header")
    require(env[before]["sources"][cc] != env[after]["sources"][cc] and env[before]["sources"][tt] != env[failed]["sources"][tt],
            "independent change and regression")
    identical(set(env[after]["formatted"]), {cc,tt}, "format check")
    for key, value in raw.items():
        host, label, filename, *args = key
        if filename != main:
            identical(args, [], "experiment key")
            obs[host, filename[:-3], label] = checked_rows(book, value, host, filename, label, labs)
            continue
        identical([value["library"], value["origin"], value["binary"]], [labs[host], "$ORIGIN", env[host]["files"]["energyplus_tests"]], "unit binary")
        identical(args, [str(value["seed"])], "test seed")
        require(value["seed"] == 0 if label!="plant" else value["seed"]>0, "randomization")
        ran, failures = set(), set()
        for name, status, result, n in value["rows"]:
            require(name not in ran and status=="RUN" and result=="COMPLETED", "test inventory")
            ran.add(name)
            if n:
                failures.add(name.split(".",1)[1])
        identical(failures, expected if host==failed else set(), "regression outcomes")
        identical(value["exit"], int(host==failed), "test exit")
        if host==failed:
            require(value.get("diagnostics"), "reproduction detail")
        total = value["totals"]
        identical([total["tests"], total["failures"], total["errors"], total["disabled"]], [len(ran), len(failures), 0, 0], "C++ totals")
        groups[host,label] = ran
    identical(groups[failed,"gate"], groups[after,"gate"], "same focused cases")
    extra = {"EnergyPlusFixture.calcOpMode_AWHP_ScheduledSingleSide"} if group=="sense" else set()
    for label in ("gate","plant","full"):
        identical(groups[after,label], groups[before,label] | extra, "matched C++ inventory")
    require((after,"plant",main,str(seed)) in raw, "shuffled test run")
    for h in (before,after):
        require(groups[h,"gate"] <= groups[h,"plant"] <= groups[h,"full"], "suite inclusion")
    stats = dict(original=len(groups[before,"full"]), passed=len(groups[after,"full"]), regression_failures=len(expected),
                 focused=len(groups[after,"gate"]), shuffled=len(groups[after,"plant"]), seed=seed)
    if group=="sense":
        expected_more = {"EnergyPlusFixture.calcOpMode_AWHP_HeatingAvailability"}
        for label in ("gate","plant","full"):
            identical(groups["signmix",label], groups[after,label] | expected_more, "combined availability inventory")
        stats["with_availability"] = len(groups["signmix","full"])
    return obs, stats


def checked_rows(book, item, host, filename, label, labs):
    s = item["spec"]
    env = book["env"][host]
    identical([s["host"],s["program"],s["mode"]], [host,filename,label], "driver invocation")
    identical(s["scripts"], {filename:book["files"][filename]}, "executed script")
    identical(s["exe"], env["files"]["energyplus.exe" if host=="windows" else "energyplus"], "CLI digest")
    if host in labs:
        identical(s["library"], labs[host], "paired library")
    table, used, out = item["table"], set(), {}
    for digest, value in table.items():
        identical(signature(value), digest, "timeseries identity")
    for row in item["records"]:
        case = tuple(row["case"])
        require(case not in out, "duplicate case")
        fixture = case[0]
        suffix = "" if fixture=="both" else "_" + fixture + "_only"
        name = "PlantLoopHeatPump_EIR_AirSource_and_AWHP" + suffix + ".idf"
        identical(row["source"], s["inputs"][name], "fixture digest")
        identical(row["version"], env["version"], "driver version")
        require(re.fullmatch("[0-9a-f]{64}", row["input_sha"]) and row["elapsed"]>0, "input receipt")
        v = {k: x for k,x in row.items() if k not in ("elapsed","version")}
        out[case] = v
        if row["exit"]:
            require(row.get("diagnostics") and "energy" not in row, "failed cases must not receive a score")
            continue
        require(not row["warnings"], "unexpected warning")
        for name in ("grid","days","energy","schedules"):
            used.add(row[name])
            v[name] = table[row[name]]
        identical(v["grid"], [[i,t,10] for i in (1,2)for t in range(10,1441,10)], "output grid")
        days = v["days"]
        require(len(days)==2 and "SUMMER" in days[0][1] and "HTG" in days[1][1] and all(d[2]==1 for d in days), "design days")
        identical(v["schedules"]["brief"], [int(i!=23)for i in range(144)]*2, "ten minute gate")
        identical(v["schedules"]["off"], [0]*288, "zero gate")
        if case[1]=="E":
            identical(v["schedules"]["emsSteps"], 288, "matched EMS input readings")
            identical(v["actuators"], ["EnergyManagementSystem:Actuator Available,TEST_AWHP,HeatPump:AirToWater,Operating Mode,[ ]"], "actuator list")
        identical(set(v["energy"]), {"heating","cooling"} if fixture=="both" else {fixture}, "equipment modes")
        for side,t in v["energy"].items():
            identical([t["unitSteps"], t["thermal_n"], t["electric_n"]], [288]*3, "complete substeps")
            require(all(len(t[k])==288 for k in ("minUnits","maxUnits","thermal","electric")), "series length")
            identical(t["minUnits"],t["maxUnits"],"unit count at each ten minute reading")
            legacy=(filename=="emsloop.py" and label=="trace" and host in ("linux","windows") and fixture=="heating")
            require(all(int(k)==k and (-1 if legacy else 0)<=k<=case[3] for k in t["maxUnits"]), "installed count")
            require(all(type(k)==int and k>=0 for k in t["thermal"]) and all(type(k)==int for k in t["electric"]), "energy in mJ")
            for i,x in enumerate(t["thermal"]):
                if (i>=144)!=(side=="heating"):
                    require(x==0, "unexpected thermal demand outside design day")
    identical(used,set(table),"unused series")
    return out


def profile(pattern, i, family):
    pos = i%144
    sign = 1 if i>=144 else -1
    if family=="isolate":
        value = int(pattern[0]) if i>=144 else -int(pattern[1])
        return 0 if (pattern[2],pos) in (("U",23),("V",110)) else value
    if pattern.lstrip("-").isdigit():
        return int(pattern)
    if pattern=="pulse":
        return int(pos!=23)
    if pattern=="toggle":
        return (1,0,2,1)[pos//36]
    if pattern=="morning":
        return int(pos>=72)
    if pattern=="late":
        return int(pos<72)
    if pattern=="back" and family=="emsloop":
        return (2,1,0,2)[pos//36]
    if pattern=="switch":
        return (1,-1,0,-2)[pos//36]
    if pattern=="back":
        return -2 if pos<33 else 1 if pos<69 else 0 if pos<72 else 2 if pos<108 else -1
    if pattern=="one":
        return sign
    if pattern=="all":
        return 5*sign
    if pattern=="flip":
        return sign if pos in (18,66) else 2*sign
    if pattern=="design":
        return 2*sign
    if pattern=="opposite":
        return -2*sign if pos==23 else 2*sign
    require(pattern in ("U","V","U1","V1"), "unknown pattern")
    return 0 if pos==(23 if pattern[0]=="U" else 110) else sign*(1 if pattern.endswith("1") else 2)


def paired(a,b):
    identical(set(a),set(b),"paired cases")
    for k,v in a.items():
        identical(v["input_sha"],b[k]["input_sha"],"identical input bytes")
        if k[1]=="L":
            identical(v["energy"],b[k]["energy"],"unchanged load-based controls")


def tally(rows, family, gated=False):
    counts=Counter(attempted=len(rows), completed=0, warmup_hot=0, warmup_cold=0,
                   slots=0, active=0, wrong_on=0, wrong_off=0, wrong_count=0, idle_nonzero_count=0,
                   agreed_slots=0, agreed_wrong=0, zero_active=0, zero_slots=0, zero_electric=0,
                   restarts=0, active_allowed=0, negative_electric=0, above_command=0, above_reported=0,
                   typed_rejections=0, load_controls=0)
    for k,r in rows.items():
        fixture,control,pattern,m,gate = k[:5]
        if r["exit"]:
            text="\n".join(r["diagnostics"])
            if family=="emsloop":
                require(k[6] in ("Heating","Cooling") and "HEATPUMP:AIRTOWATER:"+k[6].upper() in text.upper() and
                        "DISPATCHACT" in text and "not available" in text and "Fatal" in text, "unavailable typed actuator")
                counts["typed_rejections"]+=1
            else:
                require("CheckForRunawayPlantTemps" in text and "warmup" in text.lower(), "plant warmup")
                direction = "hot" if "too hot" in text else "cold"
                require("too "+direction in text, "runaway reason")
                counts["warmup_"+direction]+=1
            continue
        counts["completed"]+=1
        commands=r["schedules"]["cmd"]
        identical(commands,[profile(pattern,i,family)for i in range(288)], "actual command profile")
        if control=="L":
            counts["load_controls"]+=1
        for side, rec in r["energy"].items():
            heating=side=="heating"
            for i,(q,power,n,cmd)in enumerate(zip(rec["thermal"],rec["electric"],rec["maxUnits"],commands)):
                counts["negative_electric"]+=int(power<0)
                if control=="L":
                    continue
                if heating!=(i>=144):
                    counts["idle_nonzero_count"]+=int(n!=0)
                    continue
                counts["slots"]+=1
                cmd_units=cmd if (control=="E" or heating) else -cmd
                wanted=min(m,max(0,cmd_units))
                if gated and (gate in (side[0].upper(),"both") or (gate=="brief" and i%144==23)):
                    wanted=0
                ran=q>0
                counts["wrong_count"]+=int(n!=wanted)
                counts["wrong_on"]+=int(ran and wanted==0)
                counts["wrong_off"]+=int(not ran and wanted>0)
                counts["active"]+=int(ran)
                counts["active_allowed"]+=int(ran and wanted>0)
                counts["zero_slots"]+=int(cmd==0)
                counts["zero_active"]+=int(ran and cmd==0)
                counts["zero_electric"]+=int(power!=0 and cmd==0)
                if cmd in (0,2):
                    counts["agreed_slots"]+=1
                    counts["agreed_wrong"]+=int(ran != (wanted>0))
                if wanted==0 and q==0 and power==0 and 0<i%144<143 and rec["thermal"][i-1]>0 and rec["thermal"][i+1]>0:
                    counts["restarts"]+=1
                if family=="capacity":
                    watts=k[5] if heating else k[6]
                    counts["above_command"]+=int(q>600000*watts*wanted+2)
                    counts["above_reported"]+=int(n>0 and q>600000*watts*n+2)
    return dict(counts)


def subset(c, fields):
    return {f:c[f] for f in fields.split()}


def audit_total(obs):
    return dict(simulator_invocations=sum(len(v)for v in obs.values()),
                completed=sum(row["exit"]==0 for rows in obs.values()for row in rows.values()),
                unique_inputs=len({row["input_sha"] for rows in obs.values()for row in rows.values()}),
                runs=len(obs))

def study(book):
    expected={"LeavingSetpointModulatedFlow_AWHP","calcOpMode_AWHP"}
    obs,unit=machines(book,"ems","ems-off.patch","base","offfix2","offred2",expected,30063)
    identical(len(obs),22,"experiment inventory")
    totals, examples, typed, separate = {}, {}, {}, {}
    for host in ("base","windows","linux","offfix2"):
        revised=host=="offfix2"
        exp=obs[host,"emsloop","order"]
        repeat=obs[host,"emsloop","confirm"]
        identical(list(exp),list(reversed(list(repeat))),"reverse ordering")
        identical(exp,repeat,"exact repeat")
        identical(len(exp),36,"permutation set")
        if revised:
            paired(obs["base","emsloop","order"],exp)
        checked=tally(exp,"emsloop")
        identical([checked[x]for x in ("completed","slots","zero_slots","active_allowed","load_controls")],
                  [36,9216,2888,6328,4],"EMS sample inventory")
        identical([checked["zero_active"],checked["zero_electric"]],[0 if revised else 2312]*2,"output with zero actuator")
        for k,r in exp.items():
            kind,method,profile_key,m,gate,layout,key=k
            if method=="L":
                identical(r["energy"],exp["both","L","0",2,"_","original","shared"]["energy"],"load controls")
            if layout in ("renamed","both"):
                original=(*k[:5],"original" if layout=="renamed" else "swapped","shared")
                identical(r["energy"],exp[original]["energy"],"rename only")
            if method=="E" and profile_key in ("0","pulse"):
                active=[sum(v>0 for v in r["energy"][side]["thermal"]) for side in ("heating","cooling")]
                if profile_key=="0":
                    expected_slots=[0,0] if revised else ([0,144] if layout in ("original","renamed") else [144,0])
                    identical(active,expected_slots,"fixed zero by loop order")
                    examples[host+"-"+layout]=active
                else:
                    identical(active,[143,143] if revised else [144,144],"transient off")
                    for side,idx in (("heating",167),("cooling",23)):
                        for channel in ("electric","thermal"):
                            if host in ("base","offfix2"):
                                vec=r["energy"][side][channel]
                                require(vec[idx-1]>0 and vec[idx+1]>0 and (vec[idx]==0)==revised,"stop and recovery")
        for label in ("typed","trace"):
            mixed=obs[host,"emsloop",label]
            if revised:
                paired(obs["base","emsloop",label],mixed)
            t=tally(mixed,"emsloop")
            if label=="typed":
                identical([t["attempted"],t["typed_rejections"]],[4,4],"documented actuator names")
                typed[host]=t["typed_rejections"]
            else:
                identical(t["attempted"],15,"single-side cases")
                negatives=sum(n<0 for r in mixed.values()for values in r["energy"].values()for n in values["maxUnits"])
                identical([negatives,t["negative_electric"]],[4,3] if host in ("windows","linux") else [0,0],
                          "release-only negative readings retained")
                separate[host]=dict(negative_units=negatives,negative_electric=t["negative_electric"],
                                    zero_active=t["zero_active"],positive_without_output=t["wrong_off"])
                for side in ("heating","cooling"):
                    double=mixed[side,"E","2",2,"_","original","shared"]
                    require(not any(double["energy"][side]["thermal"]), "single-mode value 2 remains off")
        summary=subset(checked,"slots zero_slots zero_active zero_electric active_allowed restarts")
        summary["positive_count_disagreements"]=checked["wrong_count"]-checked["zero_active"]
        totals[host]=summary
    for k in ("audit","pulse"):
        original=obs["base","modes",k]
        repaired=obs["offfix2","modes",k]
        paired(original,repaired)
        for key,r in original.items():
            if r["exit"]:
                require(repaired[key]["exit"] and "too hot" in str(repaired[key]["diagnostics"]), "known warmup issue")
            else:
                identical(r["energy"],repaired[key]["energy"],"non-EMS output")
        tally(repaired,"modes")
    paired(obs["base","modes","ems"],obs["offfix2","modes","ems"])
    expanded={}
    for h in ("base","offfix2"):
        t=tally(obs[h,"modes","ems"],"modes")
        identical([t["slots"],t["zero_slots"],t["zero_active"]],[17280,3620,1090 if h=="base" else 0],"expanded EMS controls")
        expanded[h]=subset(t,"slots zero_slots zero_active zero_electric active_allowed")
    return dict(inventory=audit_total(obs),unit=unit,ordered=totals,zero_case_heating_cooling=examples,
                typed_names_rejected=typed,supplementary=separate,expanded=expanded)


if __name__=="__main__":
    result=recheck()
    print("PASS | shared EMS off | 2312 to 0 active bins | 4 typed names rejected per build |",
          result["inventory"]["simulator_invocations"],"runs")
