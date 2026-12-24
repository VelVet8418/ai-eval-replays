"""Score just the strict templates with isolated GPT-OSS and Kimi parser definitions."""
from pathlib import Path
import argparse
import json
import runpy

HERE = Path(__file__).resolve().parent


def score(abcd_dir, kimi_dir):
    plan = runpy.run_path(str(HERE / "plan.py"))
    abcd = runpy.run_path(str(HERE.parent / "abcd/replay.py"))
    kimi = runpy.run_path(str(HERE.parent / "kimi-fix/replay.py"))
    data = json.loads((HERE / "observed.json").read_bytes())
    parsers = {name: abcd["parser"](abcd_dir, rev, local)
               for name, rev, local in (("base", "7b58334", False), ("pr319", "21b8bef", False),
                                        ("pr329", "d91e86c", False), ("control", "21b8bef", True))}
    versions = {name: kimi["load"](kimi_dir, rev)
                for name, rev in (("before", "64679df"), ("after", "4d80de0"))}
    output = []
    for j, d in zip(plan["jobs"](), data, strict=True):
        if j["digest"] != d["digest"]:
            raise ValueError("Input order")
        values = d["fields"]
        if values is None:
            output.append(None)
            continue
        picked, rejected, name = values
        body = plan["layout"](j["kind"], picked, rejected, "" if name == -1 else plan["NAMES"][name])
        if plan["observe"](j, body) != values:
            raise ValueError("Cannot reconstruct the observed fields")
        letter_map = dict(zip(plan["LETTERS"], j["names"], strict=True))
        result = {k: fn(body) for k, fn in parsers.items()}
        result.update({k: fn(body, list(letter_map), letter_map) for k, fn in versions.items()})
        output.append(result)
    return output


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("abcd", type=Path)
    cli.add_argument("kimi", type=Path)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    rows = score(args.abcd, args.kimi)
    if args.check and rows != json.loads((HERE / "parses.json").read_bytes()):
        raise ValueError("Parser outputs changed")
    print(json.dumps(rows, sort_keys=True, indent=1))
