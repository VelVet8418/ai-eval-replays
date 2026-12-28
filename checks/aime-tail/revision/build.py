"""Build the bilingual revision view only if every displayed tuple matches both runs."""

import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from check import load, hosts, reconstruct, compare
from replay import examples, SCENARIOS, ARMS, fingerprint, check


def content():
    results = load("outcomes.json")
    hosts(load("hosts.json"))
    compare(results, reconstruct())
    ids = load("inputs.json")
    series = {}
    for name, rows in examples().items():
        entries = []
        for task, gold, text in rows:
            none = [None, "none", False]
            observed = {
                "final": [[gold, "tail_number", True], none],
                "hidden": [none, none],
                "correction": [[gold, "tail_number", True]] * 2,
                "boxed": [[gold, "boxed", True]] * 2,
            }[name]
            entries.append([text, gold, *observed])
        for i, arm in enumerate(ARMS):
            record = results[arm]["cross"][name]
            check(
                fingerprint([r[i + 2] for r in entries]) == record["outcomes"],
                "displayed outcomes",
            )
            check(fingerprint(rows) == record["inputs"], "displayed texts")
        series[name] = entries
    check(tuple(series) == SCENARIOS, "tab order")
    obj = {"series": series, "commits": [ids["parent"], ids["sha"]], "counts": {}}
    for name in SCENARIOS:
        obj["counts"][name] = [results[k]["cross"][name]["correct"] for k in ARMS]
    data = json.dumps(obj, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
    data = data.replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    html = (HERE / "template.html").read_text("utf8")
    check(html.count("@REPLAY@") == 1, "template")
    return html.replace("@REPLAY@", data).encode("utf8")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    result = content()
    destination = HERE / "index.html"
    if p.parse_args().check:
        check(destination.read_bytes() == result, "outdated revision view")
    else:
        destination.write_bytes(result)
    print(
        "1728 displayed texts and 3456 predicted outcomes match.", len(result), "bytes"
    )
