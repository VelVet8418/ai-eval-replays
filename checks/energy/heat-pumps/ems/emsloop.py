"""Trace HeatPump:AirToWater EMS commands, actuator keys and loop order in public examples. Requires Python 3.10+."""
import argparse
import collections
import concurrent.futures as futures
import contextlib
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import tempfile
import time

STEM="PlantLoopHeatPump_EIR_AirSource_and_AWHP"
NAMES={k:STEM+suffix+".idf" for k,suffix in (("both",""),("heating","_heating_only"),("cooling","_cooling_only"))}
CASE_TYPES = ("both", "heating", "cooling")
SUITES = ("trace", "order", "typed", "confirm", "pilot")
CHANNELS={k:("Heat Pump "+name+" in {mode} Mode") for k,name in (
    ("thermal","Load Side Heat Transfer Energy"),("electric","Electricity Energy"))}


def require(test, message):
    if not test:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def plan(scope):
    # Fixture, control method, commanded profile, installed modules, availability, input order, actuator type.
    cases = []
    if scope == "typed":
        for kind in CASE_TYPES:
            for suffix in ("Heating", "Cooling"):
                if kind in ("both", suffix.lower()):
                    cases.append((kind, "E", "1", 2, "_", "original", suffix))
    elif scope == "trace":
        for kind in CASE_TYPES:
            for profile in ("0", "1", "2", "pulse", "toggle"):
                cases.append((kind, "E", profile, 2, "_", "original", "shared"))
    elif scope in ("order", "confirm", "pilot"):
        permutations = ("original", "swapped", "renamed", "both")
        if scope == "pilot":
            permutations = permutations[:2]
        for permutation in permutations:
            for profile in ("0", "1", "2", "pulse", "toggle", "late", "morning", "back"):
                cases.append(("both", "E", profile, 2, "_", permutation, "shared"))
            cases.append(("both", "L", "0", 2, "_", permutation, "shared"))
        if scope == "confirm":
            cases.reverse()
    else:
        raise ValueError(scope)
    return cases


def buffered(original, example):
    """Reduce every nonzero thermal demand to 5% and use 15 m3 loops for the off controls."""
    s, n = re.subn(r"(?m)^    (?:1|2|15), +!- Plant Loop Volume", "    15,  !- Plant Loop Volume", original.decode("utf8"))
    require(n == (2 if example == "both" else 1), "expected loop volume fields")
    def reduce_load(m):
        load = int(m[2])
        require(load in (62000, 25000, 15000, 9000, 36000, -200000, -410000, -250000), "unexpected load")
        return m[1] + str(load // 20)
    s, n = re.subn(r"(?i)(UNTIL: +\d+:00,)(-?\d{4,})\b", reduce_load, s)
    require(n == {"heating": 10, "cooling": 3, "both": 13}[example], "unexpected load count")
    return s.encode()


def command_profile(pattern):
    # Values are commands at the end of each 10-minute interval.
    if pattern.lstrip("-").isdigit():
        return "Schedule:Constant,DispatchProfile,Any Number," + pattern + ";"
    def series(day):
        normal = -2 if day == "SummerDesignDay" else 2
        if pattern == "morning":
            return [(720, 0), (1440, 1)]
        if pattern == "late":
            return [(720, 1), (1440, 0)]
        if pattern == "back":
            return [(360, 2), (720, 1), (1080, 0), (1440, 2)]
        if pattern == "switch":
            return [(360, 1), (720, -1), (1080, 0), (1440, -2)]
        if pattern == "back":
            return [(330, -2), (690, 1), (720, 0), (1080, 2), (1440, -1)]
        if pattern == "design":
            return [(1440, normal)]
        if pattern == "pulse":
            return [(230, 1), (240, 0), (1440, 1)]
        if pattern == "toggle":
            return [(360, 1), (720, 0), (1080, 2), (1440, 1)]
        slot = 1110 if pattern.startswith("V") else 240
        changed = -normal if pattern == "opposite" else 0
        if pattern.endswith("1"):
            normal //= 2
        return [(slot-10, normal), (slot, changed), (1440, normal)]
    out = "Schedule:Compact,DispatchProfile,Any Number,Through: 12/31,"
    for day in ("SummerDesignDay", "WinterDesignDay"):
        out += "For: " + day + ","
        for end, value in series(day):
            out += "Until: %02d:%02d,%d," % (end//60, end%60, value)
    return out + "For: AllOtherDays,Until: 24:00,0;"


def modified(original, case):
    example, method, pattern, multiplier, availability, order, suffix = case
    s = original.decode("utf8")
    if order in ("swapped", "both"):
        # Only exchange the two complete PlantLoop objects. Names and references are preserved.
        parts = list(re.finditer(r"(?ms)^  PlantLoop,\n.*?;[^\n]*\n", s))
        require(len(parts)==2 and "Heating Coil Load Loop," in parts[0][0] and "Cooling Coil Load Loop," in parts[1][0], "loop order")
        a, b = parts
        s = s[:a.start()] + b[0] + s[a.end():b.start()] + a[0] + s[b.end():]
    if order in ("renamed", "both"):
        # Reverse lexical order without changing which components belong to each loop.
        for old,new in (("Heating Coil Load Loop", "A Heating Loop"), ("Cooling Coil Load Loop", "Z Cooling Loop")):
            s, n = re.subn(r"(?m)^    "+old+r"(?=,)", "    "+new, s)
            require(n == 2, "plant name and its sizing reference")
            s, n = re.subn(r"(?m)^  Output:Variable,"+old+r",", "  Output:Variable,"+new+",", s)
            require(n == 1, "update plant output reference")

    def replace(field, value):
        nonlocal s
        regex = r"(?m)^    [^\n!,]*,([ \t]*!- " + re.escape(field) + r")[ \t]*$"
        s, n = re.subn(regex, lambda m: "    " + str(value) + "," + m[1], s)
        require(n == 1, "missing or repeated " + field)
    for side in ("Heating", "Cooling"):
        if example not in ("both", side.lower()):
            continue
        gate = "GateOff" if availability in (side[0], "both") else ("GateBrief" if availability == "brief" else "")
        if gate:
            replace("Availability Schedule Name " + side, gate)
    if multiplier != 2:
        replace("Heat Pump Multiplier", multiplier)
    if method == "S":
        replace("Operating Mode Control Method", "ScheduledModes")
        replace("Operating Mode Control Schedule Name", "DispatchProfile")
    if method == "E":
        replace("Operating Mode Control Method", "EMSControlled")
        if "Output:EnergyManagementSystem," not in s:
            s += "\nOutput:EnergyManagementSystem,Verbose,Verbose,ErrorsOnly;\n"
        s += """
EnergyManagementSystem:Sensor,DispatchRead,DispatchProfile,Schedule Value;
EnergyManagementSystem:Actuator,DispatchAct,test_AWHP,HeatPump:AirToWater,Operating Mode;
EnergyManagementSystem:Program,SetDispatch,SET DispatchAct = DispatchRead;
EnergyManagementSystem:ProgramCallingManager,RunDispatch,AfterPredictorAfterHVACManagers,SetDispatch;
EnergyManagementSystem:OutputVariable,Dispatch Command,DispatchAct,Averaged,SystemTimestep,,;
Output:Variable,*,Dispatch Command,Detailed;
"""
    if suffix != "shared":
        require(s.count("test_AWHP,HeatPump:AirToWater,Operating Mode;")==1, "actuator name")
        s = s.replace("test_AWHP,HeatPump:AirToWater,Operating Mode;", "test_AWHP,HeatPump:AirToWater:"+suffix+",Operating Mode;")
    s += "\n" + command_profile(pattern) + "\n"
    s += """Schedule:Constant,GateOff,Any Number,0;
Schedule:Compact,GateBrief,Any Number,Through: 12/31,For: AllDays,Until: 03:50,1,Until: 04:00,0,Until: 24:00,1;
Output:SQLite,Simple;
"""
    for name in ("DispatchProfile", "GateBrief", "GateOff"):
        s += "Output:Variable," + name + ",Schedule Value,Timestep;\n"
    return s.encode()


def env(exe,folder,libs):
    e={k:v for k,v in os.environ.items() if k.upper() in ("SYSTEMROOT","WINDIR","COMSPEC","SYSTEMDRIVE","PATHEXT")}
    e.update({k:str(folder)for k in ("HOME","USERPROFILE","TEMP","TMP","TMPDIR","APPDATA","LOCALAPPDATA")})
    paths=[str(exe.parent)]+([str(libs)] if libs else [])
    e.update(PATH=os.pathsep.join(paths+[os.defpath]), LD_LIBRARY_PATH=os.pathsep.join(paths),
             LANG="C",TZ="UTC",OMP_NUM_THREADS="1")
    return e


def read(conn,example,ems):
    keys=conn.execute("""SELECT ReportDataDictionaryIndex,KeyValue,Name,ReportingFrequency,Units
        FROM ReportDataDictionary WHERE KeyValue IS NOT NULL""").fetchall()
    envs=conn.execute("SELECT EnvironmentPeriodIndex,EnvironmentName,EnvironmentType FROM EnvironmentPeriods ORDER BY EnvironmentPeriodIndex").fetchall()
    require(len(envs)==2 and all(v[2]==1 for v in envs),"expect two design days")
    def fetch(name,key,unit,frequency):
        matches=[idx for idx,k,n,f,u in keys if k.upper()==key and n==name and u==unit and f==frequency]
        require(len(matches)==1,"unexpected output "+str((key,name,unit,frequency,len(matches))))
        return list(conn.execute("""SELECT t.EnvironmentPeriodIndex,t.Hour,t.Minute,t.Interval,x.Value
           FROM ReportData x JOIN Time t USING(TimeIndex)
           WHERE x.ReportDataDictionaryIndex=? AND t.WarmupFlag=0 ORDER BY t.TimeIndex""", (matches[0],)))
    traces={}
    positions=None
    schedules={"cmd":"DispatchProfile","brief":"GateBrief","off":"GateOff"}
    for tag,name in schedules.items():
        if not name:continue
        samples=fetch("Schedule Value",name.upper(),"","Zone Timestep")
        grid=[(i,h*60+m,t)for i,h,m,t,v in samples]
        if positions is None:positions=grid
        require(positions==grid and len(samples)==288 and all(t==10 for _,_,t in grid),"schedule grid")
        traces[tag]=[v for i,h,m,t,v in samples]
    index={slot[:2]:n for n,slot in enumerate(positions)}
    require(len(index)==288,"ambiguous 10-minute output")
    energy={}
    for mode in ("heating","cooling"):
        if example not in ("both",mode):continue
        series={}
        for channel,pattern in CHANNELS.items():
            samples=fetch(pattern.format(mode=mode.title()),"TEST_AWHP","J","HVAC System Timestep")
            groups=[[] for _ in positions]
            durations=[0]*len(positions)
            for i,h,m,t,v in samples:
                end=60*h+m
                j=index[i,10*((end+9)//10)]
                require(positions[j][1]-10<=end-t and math.isfinite(v),"unmatched HVAC timestep")
                groups[j].append(v)
                durations[j]+=t
            require(all(t==10 for t in durations),"incomplete HVAC interval")
            series[channel]=[round(math.fsum(group)*1000) for group in groups]
            series[channel+"_n"]=len(samples)
        energy[mode]=series
        count = fetch("Heat Pump Number Of " + mode.title() + " Unit On",
                      "TEST_AWHP", "", "HVAC System Timestep")
        groups = [[] for _ in positions]
        for i,h,m,t,v in count:
            j = index[i,10*((60*h+m+9)//10)]
            require(positions[j][1]-10 <= 60*h+m-t and math.isfinite(v), "bad count timing")
            groups[j].append((t, v))
        require(all(sum(t for t,v in vals) == 10 for vals in groups), "unit count intervals")
        series["minUnits"] = [min(v for t,v in vals) for vals in groups]
        series["maxUnits"] = [max(v for t,v in vals) for vals in groups]
        series["unitSteps"] = len(count)
    if ems:
        labels = [(k,n,u,f) for idx,k,n,f,u in keys if n.upper()=="DISPATCH COMMAND"]
        require(len(labels) == 1, "missing EMS reporting channel " + str(labels))
        k, name, unit, freq = labels[0]
        require(freq == "HVAC System Timestep", "unexpected EMS frequency")
        observed = fetch(name,k.upper(),unit,freq)
        durations = [0]*len(positions)
        for i,h,m,t,v in observed:
            j = index[i,10*((60*h+m+9)//10)]
            require(positions[j][1]-10 <= 60*h+m-t and v == traces["cmd"][j], "EMS differs from command")
            durations[j] += t
        require(all(t == 10 for t in durations), "missing EMS steps")
        traces["emsSteps"] = len(observed)
    return dict(grid=positions, days=envs, schedules=traces, energy=energy)


def run_case(case, originals, exe, libs, scope="pilot"):
    tick=time.monotonic()
    src=originals[case[0]]
    payload=modified(buffered(src,case[0]) if scope not in ("native","pulse") else src,case)
    with tempfile.TemporaryDirectory(prefix="awhp-")as tmp:
        folder=Path(tmp)
        (folder/"input.idf").write_bytes(payload)
        q=subprocess.run([str(exe),"-D","-d","out","input.idf"],cwd=folder,env=env(exe,folder,libs),capture_output=True,timeout=150)
        out=folder/"out"
        msg=(out/"eplusout.err").read_text("utf8","replace").replace(str(folder),"<tmp>") if (out/"eplusout.err").is_file() else (q.stdout+q.stderr).decode("utf8","replace")
        if scope == "typed" and q.returncode:
            messages=[s.strip() for s in msg.splitlines() if any(k in s.lower() for k in ("actuator", "heatpump:airtowater","dispatchact","** fatal **", "**  fatal  **", "** severe  **"))]
            require("Actuator" in msg and "Fatal" in msg, msg[:1100])
            return dict(case=case,source=sha(src),input_sha=sha(payload),exit=q.returncode,
                        version=msg.split(", YMD=")[0].splitlines()[0].removeprefix("Program Version,").strip(),
                        elapsed=round(time.monotonic()-tick,5),diagnostics=messages[:14])
        require(q.returncode==0 and "EnergyPlus Completed Successfully" in msg, str(case)+"\n"+msg[:1100]+"\n"+msg[-500:])
        warnings=collections.Counter(x.split("Warning **",1)[1].strip() for x in msg.splitlines() if "** Warning **" in x)
        with contextlib.closing(sqlite3.connect(str(out/"eplusout.sql")))as conn:
            measurements=read(conn,case[0],case[1]=="E")
        if case[1] == "E":
            edd = (out/"eplusout.edd").read_text("utf8","replace")
            matches = [v.strip() for v in edd.splitlines() if "actuator available" in v.lower()
                       and "test_awhp" in v.lower() and "operating mode" in v.lower()]
            require(matches, "No operating mode in actuator dictionary")
            measurements["actuators"] = matches
    return dict(case=case,source=sha(src),input_sha=sha(payload),exit=q.returncode,
                version=msg.split(", YMD=")[0].splitlines()[0].removeprefix("Program Version,").strip(),
                warnings=dict(warnings),elapsed=round(time.monotonic()-tick,5),**measurements)


def summary(r):
    if r["exit"]:
        return {"exit":r["exit"],"diagnostic":r["diagnostics"]}
    out = {}
    for side, series in r["energy"].items():
        out[side] = {"thermal_kWh":sum(series["thermal"])/3.6e9,
                     "active":sum(v>0 for v in series["thermal"]),
                     "maxUnits":max(series["maxUnits"])}
    return out


def compress(rows):
    samples={}
    for row in rows:
        if row["exit"]:continue
        for key in ("grid","days","schedules","energy"):
            payload=json.dumps(row[key],sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
            stamp=sha(payload)
            samples[stamp]=row[key]
            row[key]=stamp
    return dict(records=rows,table=samples)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe",type=Path,required=True)
    parser.add_argument("--examples",type=Path)
    parser.add_argument("--lib-dir",type=Path)
    parser.add_argument("--suite",choices=SUITES,default="pilot")
    parser.add_argument("--jobs",type=int,choices=range(1,9),default=1)
    parser.add_argument("--json",action="store_true")
    parser.add_argument("--export",type=Path,help="write example variants without launching EnergyPlus")
    args=parser.parse_args()
    exe=args.exe.resolve(strict=True)
    folder=args.examples or exe.parent/"ExampleFiles"
    originals={key:(folder/fn).read_bytes().replace(b"\r\n",b"\n") for key,fn in NAMES.items()}
    if args.export:
        args.export.mkdir(parents=True,exist_ok=True)
        for case in plan(args.suite):
            src = originals[case[0]]
            data = modified(buffered(src,case[0]) if args.suite not in ("pulse","native") else src,case)
            dst = args.export/("_".join(map(str,case))+".idf")
            with dst.open("xb") as handle:
                handle.write(data)
            print(sha(data), dst.name)
        return
    with futures.ThreadPoolExecutor(args.jobs)as pool:
        rows=list(pool.map(lambda case:run_case(case,originals,exe,args.lib_dir,args.suite),plan(args.suite)))
    if args.json:print(json.dumps(compress(rows),allow_nan=False))
    else:
        for r in rows:print(*r["case"],summary(r))


if __name__=="__main__":
    main()
