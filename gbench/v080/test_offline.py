"""Attempt one edit at a time inside ephemeral copies, beyond the manifest checks."""
import copy
from pathlib import Path
import runpy


ns = runpy.run_path(str(Path(__file__).resolve().with_name("verify.py")))
read = ns["read"]


def damaged(section, edits, check):
    data = read(section)
    check(data)
    for path, replacement in edits:
        variant = copy.deepcopy(data)
        target = variant
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = replacement
        try:
            check(variant)
        except ValueError:
            continue
        raise RuntimeError("undetected edit " + str(path))
    return len(edits)


def main():
    rejected = damaged("release", [
        (["tests","Linux","skipped"],1),
        (["tests","Windows","passed"],277),
        (["included",2,"number"],145),
        (["nodes",0],"wrong"),
        (["selection","earlier"],[]),
    ], ns["release"])
    for fixed in (False, True):
        prefix = "after-" if fixed else "before-"
        rejected += damaged(prefix + "trace", [
            (["runner","full"],66.67),
            (["runner","simulated_replies"],7),
            (["runner","cli",1,"created"],True),
            (["runner","cli",4,"exit"],0 if fixed else 2),
            (["runner","cli",4,"results"],1 if fixed else 0),
            (["runner","cli",8,"accuracy"],50.0),
            (["runner","cli",11,"reversed"],False),
            (["controls","attempts",0],2),
            (["controls","outage",2],50.0),
            (["controls","excluded",2],50.0),
            (["controls","legacy",1],1),
            (["controls","empty",0],0),
            (["cases",0,0],3),
            (["cases",1,1],"0010"),
            (["cases",10,2,2],66.67),
            (["cases",10,3,1],"count" if not fixed else [3,2,66.67]),
            (["cases",1,3,1],"count"),
            (["cases",-1,3,-1],"accuracy"),
            (["cases",2],read(prefix + "trace")["cases"][1]),
            (["cases"],read(prefix + "trace")["cases"][:-1]),
        ], lambda doc: ns["traces"](doc, fixed))
        rows = read(prefix + "sources")
        spot = lambda **kw: next(i for i,r in enumerate(rows) if all(r[k] == v for k,v in kw.items()))
        target = spot(shape="mixed", sharded=True, mode="write")
        edits = [
            ([0,"outputs",0,3],0.0),
            ([0,"created"],1),
            ([0,"index","gsm8k"],"unrelated.json"),
            ([spot(shape="single",mode="dry"),"created"],True),
            ([spot(shape="same-name",mode="cli"),"code"],0),
            ([spot(shape="same-key",mode="write"),"code"],"collision"),
            ([spot(shape="formats",mode="cli-dry"),"index"],{}),
            ([spot(shape="models",mode="link"),"outputs"],[]),
            ([target,"inputs",1,3,0],"reassigned.json"),
            ([target,"outputs",1,4],[]),
            ([target,"planned"],["unrelated.json"]),
            ([target,"index","hellaswag","shards"],3),
            ([-1],rows[0]),
        ]
        if fixed:
            group = [target,"index","gsm8k","configurations"]
            edits += [(group+[1,"shards"],2), (group+[1,"format"],"hf"),
                      (group+[2,"model_short"],"a"), (group+[1,"files"],[])]
        else:
            edits += [([target,"index","gsm8k","files"],[])]
        rejected += damaged(prefix + "sources", edits, lambda doc: ns["sources"](doc, fixed))
    print("Rejected %d edited observations without consulting their file digests." % rejected)


if __name__ == "__main__":
    main()
