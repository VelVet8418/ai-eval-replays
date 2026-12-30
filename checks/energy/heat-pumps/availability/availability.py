"""Check mode availability on EnergyPlus design days with and without a buffered loop.

Use Python 3.10+, e.g. python availability.py --exe /opt/EnergyPlus/energyplus
"""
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
SCHEDULES={
    "_":"",
    "0":"GateZero",
    "1":"GateOne",
    "A":"GateMorning",
    "P":"GateAfternoon",
    "B":"GateBlocks",
    "F":"GateFraction",
    "N":"GateNegative",
    "D":"GateSignedZero",
    "U":"GateBrief",
    "V":"GateLate"
}
OBJECTS="""
  Schedule:Constant,GateZero,On/Off,0;
  Schedule:Constant,GateOne,On/Off,1;
  Schedule:Constant,GateFraction,Any Number,0.5;
  Schedule:Constant,GateNegative,Any Number,-0.5;
  Schedule:Constant,GateSignedZero,Any Number,-0.0;
  Schedule:Compact,GateBrief,On/Off,Through: 12/31,For: AllDays,Until: 03:50,1,Until: 04:00,0,Until: 24:00,1;
  Schedule:Compact,GateLate,On/Off,Through: 12/31,For: AllDays,Until: 18:20,1,Until: 18:30,0,Until: 24:00,1;
  Schedule:Compact,GateMorning,On/Off,Through: 12/31,For: AllDays,Until: 12:00,1,Until: 24:00,0;
  Schedule:Compact,GateAfternoon,On/Off,Through: 12/31,For: AllDays,Until: 12:00,0,Until: 24:00,1;
  Schedule:Compact,GateBlocks,On/Off,Through: 12/31,For: AllDays,Until: 03:00,0,Until: 09:00,1,Until: 15:00,0,Until: 21:00,1,Until: 24:00,0;
  Schedule:Constant,ModePositive,Any Number,2;
  Schedule:Constant,ModeZero,Any Number,0;
  Schedule:Constant,ModeNegative,Any Number,-2;
  Output:SQLite,Simple;
"""
MODES={"L":"SingleMode","H":"HeatingPriority","C":"CoolingPriority","B":"Balanced",
       "+":"ModePositive","-":"ModeNegative","Z":"ModeZero"}
CHANNELS={k:("Heat Pump "+name+" in {mode} Mode") for k,name in (
    ("thermal","Load Side Heat Transfer Energy"),("electric","Electricity Energy"))}


def require(test, message):
    if not test:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def plan(scope):
    pairs = ["__", "11", "00", "0_", "_0", "AA", "PP", "AP", "PA", "BB", "B1", "1B", "FF", "NN", "DD"]
    singles = "_10APBFND"
    methods = "LCHB+-Z"
    if scope == "short":
        methods, pairs, singles = "L", ["__", "00", "AP", "PA"], "_0"
    elif scope == "native":
        methods, pairs, singles = "L", ["__", "11", "00", "0_", "_0", "AP", "PA", "FF", "NN"], "_10FNA"
    elif scope == "pulse":
        methods, pairs, singles = "LCHB+", ["__", "U_", "_U", "V_", "_V", "UV", "VU", "UU", "VV"], "_UV"
    elif scope != "buffered":
        raise ValueError(scope)
    cases = [("both", m, h, c) for m in methods for h, c in pairs]
    cases += [("heating", "L", h, "_") for h in singles]
    cases += [("cooling", "L", "_", c) for c in singles]
    require(len(cases) == len(set(cases)), "repeated case")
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


def modified(original,case):
    example,method,h,c=case
    s=original.decode("utf8")
    def replace(source,field,value):
        src,n=re.subn(r"(?m)^    [^\n!,]*,\s*(!- "+re.escape(field)+r")\s*$", "    "+value+r",  \1",source)
        require(n==1, "expected exactly one "+field)
        return src
    for side,gate in (("Heating",h),("Cooling",c)):
        s=replace(s,"Availability Schedule Name "+side,SCHEDULES[gate])
    if method in ("+","-","Z"):
        s=replace(s,"Operating Mode Control Method","ScheduledModes")
        s=replace(s,"Operating Mode Control Schedule Name",MODES[method])
    elif method!="L":
        s=replace(s,"Operating Mode Control Option for Multiple Unit",MODES[method])
    s+=OBJECTS
    for name in {**SCHEDULES,"+":"ModePositive","-":"ModeNegative","Z":"ModeZero"}.values():
        if name:s+="  Output:Variable,"+name+",Schedule Value,Timestep;\n"
    return s.encode()


def env(exe,folder,libs):
    e={k:v for k,v in os.environ.items() if k.upper() in ("SYSTEMROOT","WINDIR","COMSPEC","SYSTEMDRIVE","PATHEXT")}
    e.update({k:str(folder)for k in ("HOME","USERPROFILE","TEMP","TMP","TMPDIR","APPDATA","LOCALAPPDATA")})
    paths=[str(exe.parent)]+([str(libs)] if libs else [])
    e.update(PATH=os.pathsep.join(paths+[os.defpath]), LD_LIBRARY_PATH=os.pathsep.join(paths),
             LANG="C",TZ="UTC",OMP_NUM_THREADS="1")
    return e


def read(conn,example):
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
    schedules={**SCHEDULES,"+":"ModePositive","-":"ModeNegative","Z":"ModeZero"}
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
    return dict(grid=positions,days=envs,schedules=traces,energy=energy)


def run_case(case, originals, exe, libs, scope="short"):
    tick=time.monotonic()
    src=originals[case[0]]
    payload=modified(buffered(src,case[0]) if scope not in ("native","pulse") else src,case)
    with tempfile.TemporaryDirectory(prefix="awhp-")as tmp:
        folder=Path(tmp)
        (folder/"input.idf").write_bytes(payload)
        q=subprocess.run([str(exe),"-D","-d","out","input.idf"],cwd=folder,env=env(exe,folder,libs),capture_output=True,timeout=150)
        out=folder/"out"
        msg=(out/"eplusout.err").read_text("utf8","replace").replace(str(folder),"<tmp>") if (out/"eplusout.err").is_file() else (q.stdout+q.stderr).decode("utf8","replace")
        if scope in ("native","pulse") and q.returncode:
            diagnostics=[x.strip() for x in msg.splitlines() if "** Fatal **" in x or "** Severe  **" in x or "Runaway" in x or "Warmup" in x]
            require("Fatal" in msg and ("temperature" in msg.lower() or "runaway" in msg.lower()), "unexpected failure")
            return dict(case=case,source=sha(src),input_sha=sha(payload),exit=q.returncode,
                        version=msg.split(", YMD=")[0].splitlines()[0].removeprefix("Program Version,").strip(),
                        elapsed=round(time.monotonic()-tick,5),diagnostics=diagnostics[:10])
        require(q.returncode==0 and "EnergyPlus Completed Successfully" in msg, str(case)+"\n"+msg[:1100]+"\n"+msg[-500:])
        warnings=collections.Counter(x.split("Warning **",1)[1].strip() for x in msg.splitlines() if "** Warning **" in x)
        with contextlib.closing(sqlite3.connect(str(out/"eplusout.sql")))as conn:
            measurements=read(conn,case[0])
    return dict(case=case,source=sha(src),input_sha=sha(payload),exit=q.returncode,
                version=msg.split(", YMD=")[0].splitlines()[0].removeprefix("Program Version,").strip(),
                warnings=dict(warnings),elapsed=round(time.monotonic()-tick,5),**measurements)


def summary(r):
    if r["exit"]:return {"exit":r["exit"],"diagnostic":r["diagnostics"]}
    result={}
    for mode,item in r["energy"].items():
        tag=r["case"][2 if mode=="heating" else 3]
        schedule=([1]*288 if tag=="_" else r["schedules"][tag])
        result[mode]={"selected":tag,"thermal_kWh":sum(item["thermal"])/3.6e9,"active":sum(x>0 for x in item["thermal"]),
                      "active_when_off":sum(s==0 and x>0 for s,x in zip(schedule,item["thermal"]))}
    return result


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
    parser.add_argument("--suite",choices=("short","buffered","native","pulse"),default="short")
    parser.add_argument("--jobs",type=int,choices=range(1,9),default=1)
    parser.add_argument("--json",action="store_true")
    args=parser.parse_args()
    exe=args.exe.resolve(strict=True)
    folder=args.examples or exe.parent/"ExampleFiles"
    originals={key:(folder/fn).read_bytes().replace(b"\r\n",b"\n") for key,fn in NAMES.items()}
    with futures.ThreadPoolExecutor(args.jobs)as pool:
        rows=list(pool.map(lambda case:run_case(case,originals,exe,args.lib_dir,args.suite),plan(args.suite)))
    if args.json:print(json.dumps(compress(rows),allow_nan=False))
    else:
        for r in rows:print(*r["case"],summary(r))


if __name__=="__main__":
    main()
