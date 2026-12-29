"""Recheck the compact energy records with Python 3.11+ and the standard library."""
from collections import Counter
import base64
import hashlib
from itertools import permutations
import json
import math
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
PINS = {
    "annual_shading.py": "e4d1092658d6dbb24c560b06a224ded8f5c019103170a76d160bc688a0c0af44",
    "availability.py": "4dc9e2805b0863bfb926bafc75221bd610e182adf7cc8d92f8ebcee3655d9cf4",
    "heatpump.json": "eaa00d6d7a72267cb3b91db2eae7ab63868970bda75db803cf9fb6a9fbe37a6a",
    "index.html": "db61834caee52871e001620976df0c88565259d713f3094eebdc6a9dff3db3c3",
    "run_shading.py": "c23050ecdef0d4038fe81c524680051e5a4b0ba74c4f91a88c37c46080316c2a",
    "shading.json": "88b7f00c4d8044cd395a5a76bd17bdf45cd0408342417f67c1428cd0f44d509e",
    "yaw.json": "22af0fd9be4abafc625f16871d84d42f83735fd0e17ded686b35082210e8ac63",
    "yaw52_stress.py": "479a46587481055736f8dff1e0208030ac15e6555339435bb6df452667ba5f97",
    "yaw52_test.py": "fe17f2ef77ac1a97e757e084e009d479aba1cb49b9b6afa26a52ed913fb1a7e7",
    "yaw_probe.py": "97ceb5620a9a47a07cca7c5922372a51c2f4852c06869a2dcd1b688540539830"
}


def require(value, label):
    if not value:
        raise ValueError(label)


def identical(actual, expected, label):
    require(actual == expected, label)


def signature(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                                     allow_nan=False).encode()).hexdigest()


def read(name):
    return json.loads((HERE / name).read_bytes())


def yaw(data):
    a, b = data["linux"], data["windows"]
    for field in ("versions", "draws", "grid"):
        identical(a[field], b[field], "paired environment or draws")
    identical([len(a["y"]), len(b["y"])], [280, 280], "bins")
    identical(sum(x != y for x, y in zip(a["y"], b["y"])), 199, "slightly different bin means")
    identical(a["y"][47], b["y"][47], "identical powers in fit 48")
    for side in ("windows", "linux"):
        for mode, index, limit in (("default", 47, 0.016528106192957637), ("jac", 223, 4.1760952562697184e-7)):
            left, right = (d["estimate"][side][mode] for d in (a, b))
            identical([len(left), len(right)], [280, 280], "crossed input count")
            gaps = [abs(x-y) for x, y in zip(left, right)]
            identical(gaps.index(max(gaps)), index, "maximum gap location")
            require(math.isclose(max(gaps), limit, rel_tol=1e-12), "peak gap")
            if mode == "jac":
                require(gaps[47] < 4.24e-9, "same inputs with analytic derivative")
    for block, count, largest in ((a, 18, 0.090676), (b, 12, 0.257738)):
        s = block["stress"]
        identical([len(s[k]) for k in ("default", "jac")], [1248, 1248], "stress length")
        gaps = [abs(x-y) for x, y in zip(s["default"], s["jac"])]
        identical(sum(d > 0.001 for d in gaps), count, "stress differences")
        identical(round(max(gaps), 6), largest, "largest stress difference")
        for mode in ("default", "jac"):
            require(52.94 < s[mode][s["extrapolation_index"]] < 52.95, "out-of-window peak")


def headers(pairs, fixed):
    names = dict(zip("1234FR", ("ZN001:"+n for n in ("WALL001","WALL002","WALL003","WALL004","FLR001","ROOF001"))))
    labels = []
    for prefix, suffix in (("4FR","123"), ("34FR","112"), ("4FR","1123"), ("4FR","11223")):
        labels.extend(prefix+"".join(p) for p in sorted(set(permutations(suffix))))
    identical(len(pairs), 102, "51 pairs")
    results = Counter()
    for i, key in enumerate(labels):
        clean, legacy = pairs[2*i:2*i+2]
        columns = [names[k] for k in key]
        values = [(n+1)/10 for n in range(len(columns))]
        for mark, row in ((False, clean), (True, legacy)):
            identical(row["case"], ["day",key,mark,True,True], "label order")
            identical(row["values"], values, "distinct test values")
            require(row["exit"] == row["severe"] == 0, "completed header case")
            order = columns + ["()"]*mark
            if mark:
                order.pop(-1 if fixed else len(set(order))-1)
            expected = {k:[values[order.index(k)]]*2 for k in set(order)}
            identical(row["schedules"], expected, "observed column mapping")
            identical(set(row["missing"]), set(columns)-set(expected), "missing report")
        before, after = clean["schedules"], legacy["schedules"]
        missing = set(before) - set(after)
        shifted = [k for k in before.keys() & after.keys() if before[k] != after[k]]
        require(not (missing and shifted), "overlapping categories")
        outcome = "missing" if missing else "shifted" if shifted else "placeholder" if "()" in after else "same"
        results[outcome] += 1
    identical(dict(results), {"same":51} if fixed else {"same":6,"placeholder":26,"missing":13,"shifted":6},
              "header outcomes")


def shading(data, html):
    encoded = html.split('id="data" type="application/octet-stream">')[1].split("</script>")[0]
    chart = json.loads(base64.b64decode(encoded, validate=True))
    all_series = chart["series"]
    require(len(all_series)==9 and all(len(v)==8760 and signature(v)[:12]==k for k,v in all_series.items()),
            "hourly vectors")
    for host in ("windows","linux","base","fixed"):
        r = data[host]
        headers(r["matrix"], host=="fixed")
        controls = r["control"]
        require(len(controls)==22 and all(q["exit"]==q["severe"]==0 for q in controls), "short controls")
        east = "ZN001:WALL002"
        identical([v["schedules"][east][0] for v in controls[4:6]], [0.25, 0.25 if host=="fixed" else 0.65],
                  "equal-value duplicate columns")
        identical(controls[5]["missing"], [], "no missing surface")
        identical(r["export"], [35040,8705], "annual export")
        identical(len(r["annual"]), 6, "annual reimports")
        if host not in ("base","fixed"):
            continue
        groups = chart["groups"][host]
        for case in r["annual"]:
            order, mark = case["case"]
            label = order if mark and order!="134FR2" else "clean"
            for channel, digest in case["vectors"].items():
                identical(signature(all_series[groups[label][channel]]), digest, "series origin")
        for order in ("1134FR2","1134FRR2"):
            differences = []
            for k in ("sunlit", "incident", "temperature"):
                left, right = (all_series[groups[o][k]] for o in ("clean", order))
                gaps = [abs(x-y) for x,y in zip(left,right)]
                differences.append(sum(n>1 for n in gaps))
                if host=="fixed":
                    identical(max(gaps), 0, "unchanged local variant")
                elif k=="temperature" and order=="1134FRR2":
                    identical(max(gaps), 1422539, "largest temperature difference")
            expected = [4671,4399,8760] if order=="1134FR2" else [4686,4409,8760]
            identical(differences, [0,0,0] if host=="fixed" else expected, "hourly differences")


def expected_cases(scope):
    if scope=="controls":
        return ([("both","L",a,b)for a,b in "__ 11 00 0_ _0 AA PP AP PA BB B1 1B FF".split()]
               +[("heating","L",q,"_")for q in "_10APBF"]+[("cooling","L","_",q)for q in "_10APBF"])
    if scope=="stops":
        return [("both",m,"1","1")for m in "-Z"]
    return [("both",m,h,c)for m in ("CHB+" if scope=="priority" else "L+-Z")for h,c in "__ 11 00 AP PA BB".split()]


def expected_schedules():
    out={tag:[float(v)]*288 for tag,v in {"0":0,"1":1,"F":0.5,"+":2,"-":-2,"Z":0}.items()}
    for tag in "APB":
        out[tag]=[float({"A":i<72,"P":i>=72,"B":18<=i<54 or 90<=i<126}[tag])for i in range(144)]*2
    return out


def measure_awhp(groups):
    grid=[[i,k,10]for i in (1,2)for k in range(10,1441,10)]
    schedules=expected_schedules()
    controls={}
    seen=set()
    runs=Counter()
    ledgers={}
    for scope in ("controls","priority","buffered","stops"):
        rec=groups[scope]
        table=rec["table"]
        used=set()
        identical([tuple(r["case"])for r in rec["records"]],expected_cases(scope),"input inventory")
        for k,v in table.items():identical(signature(v),k,"series fingerprint")
        for row in rec["records"]:
            kind,m,h,c=row["case"]
            stamp=row["input_sha"]
            require(re.fullmatch(r"[a-f0-9]{64}",stamp) and stamp not in seen,"unique model")
            seen.add(stamp)
            if scope=="stops":
                msg="\n".join(row["diagnostics"])
                require(row["exit"]!=0 and "CheckForRunawayPlantTemps" in msg and "During Warmup" in msg and "too hot" in msg
                        and "CHICAGO SUMMER" in msg and "energy" not in row,"recognised warmup failure")
                runs["warmup_failures"]+=1
                continue
            require(row["exit"]==0 and not row["warnings"],"completed run")
            runs["complete"]+=1
            runs[scope]+=1
            used.update(row[k]for k in ("grid","days","schedules","energy"))
            identical(table[row["grid"]],grid,"two full 10-minute grids")
            days=table[row["days"]]
            require(len(days)==2 and "SUMMER" in days[0][1] and "HTG" in days[1][1] and all(x[2]==1 for x in days),"design days")
            identical(table[row["schedules"]],schedules,"actual schedule readings")
            energy=table[row["energy"]]
            sides={"heating","cooling"} if kind=="both" else {kind}
            identical(set(energy),sides,"available modes")
            off=scope=="buffered" and m in "-Z"
            group=("off" if off else "lower")if scope=="buffered" else kind
            if group not in controls:controls[group]=energy
            identical(energy,controls[group],"same thermal and electricity series at mJ resolution")
            for side,v in energy.items():
                tag=h if side=="heating" else c
                gate=schedules.get(tag,[1]*288)
                expected=[not off and ((i>=144)==(side=="heating"))for i in range(288)]
                for channel in ("thermal","electric"):
                    identical(v[channel+"_n"],288,"system reports")
                    require(all(isinstance(x,int) for x in v[channel]),"energy units")
                    if channel=="electric" and kind=="heating":
                        identical([x!=0 for x in v[channel]],expected,"signed electricity intervals")
                        continue
                    require(min(v[channel])>=0,"nonnegative energies")
                    identical([x>0 for x in v[channel]],expected,"mode activity")
                during=[k for k,(x,t) in enumerate(zip(v["thermal"],gate))if x>0 and t==0]
                if not off:
                    identical(len(during),144 if tag=="0" else 72 if tag in "APB" else 0,"zero schedule overlap")
                else:identical(during,[],"off control")
                if scope=="controls" and tag=="0" and (kind!="both" or h==c):
                    ledgers.setdefault(kind,{})[side]=dict(active_during_zero=len(during),
                            negative_electric_slots=sum(x<0 for x in v["electric"]),thermal_kWh=sum(v["thermal"])/3.6e9,electric_kWh=sum(v["electric"])/3.6e9)
        identical(set(table),used,"all vectors referenced")
    identical(len(seen),77,"all cases")
    identical(dict(runs),dict(controls=27,priority=24,buffered=24,complete=75,warmup_failures=2),"process counts")
    identical(set(controls),{"heating","cooling","both","off","lower"},"distinct outcomes")
    identical(len({signature(v) for v in controls.values()}),5,"five energy traces")
    identical([ledgers["both"][s]["thermal_kWh"]for s in ("heating","cooling")],[685.7277502186112,6828.0043044847225],"thermal totals")
    return dict(counts=dict(runs),stock=ledgers,off_thermal_kWh={s:sum(v["thermal"])/3.6e9 for s,v in controls["off"].items()},
                lower_thermal_kWh={s:sum(v["thermal"])/3.6e9 for s,v in controls["lower"].items()},
                stock_signatures={k:signature(v)for k,v in controls.items()})


def pumps(data):
    verified = {host:measure_awhp(rows) for host, rows in data.items()}
    identical(set(verified), {"linux","windows","base"}, "heat pump environment coverage")
    identical(verified["linux"], verified["windows"], "release traces")
    for h, d in verified.items():
        identical(d["stock"]["heating"]["heating"]["negative_electric_slots"], 0 if h=="base" else 74,
                  "signed single-mode electrical readings")
        identical(d["off_thermal_kWh"], {"heating":0.0,"cooling":0.0}, "separate mode control")


def main():
    for name, pin in PINS.items():
        identical(hashlib.sha256((HERE/name).read_bytes()).hexdigest(), pin, name)
    yaw(read("yaw.json"))
    shading(read("shading.json"), (HERE/"index.html").read_text("utf8"))
    pumps(read("heatpump.json"))
    print("280 crossed yaw fits, 51 shading pairs per build, 231 heat pump runs (6 warmup exits)")


if __name__ == "__main__":
    main()
