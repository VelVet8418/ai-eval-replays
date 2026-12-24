"""Recount finite response labels and verify independent parser predictions offline."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parent


def check(ok, note):
    if not ok:
        raise ValueError(note)


def read(filename, digest):
    data = json.loads((ROOT / filename).read_bytes())
    check(sha256(json.dumps(data, sort_keys=True).encode()).hexdigest() == digest, filename)
    return data


def main():
    obs = read("observed.json", "7681ca9f1fd442c9310cc326c029fad5f31bb3843c9f9e5a3dfa05e28aaf0425")
    parses = read("parses.json", "01560918ed7124ca5e0f4fa213621fe864fde600c477d67dce879205cc775be2")
    p = runpy.run_path(str(ROOT / "plan.py"))
    labels = p["LETTERS"]
    names = p["NAMES"]
    grid = defaultdict(Counter)
    complete = correct = valid = tokens = 0
    good = set()
    for j, o, d in zip(p["jobs"](), obs, parses, strict=True):
        k, index = j["kind"], j["item"]
        counts = grid[k]
        counts["sent"] += 1
        check(o["digest"] == j["digest"] and o["status"] == 200 and o["finish"] == "stop", "call")
        tokens += o["tokens"]
        table = [line.split(" | ") for line in j["prompt"].splitlines()[2:6]]
        order = sorted(table, key=lambda row: int(row[2]), reverse="highest" in j["prompt"].splitlines()[0])
        check(order[0][0] == j["gold"] and order[-1][0] == j["other"], "table")
        check((index, k) not in good, "duplicate")
        good.add((index, k))
        if o["fields"] is None:
            check(d is None and k == "bold" and index == 10, "unmatched")
            continue
        valid += 1
        y, x, name = o["fields"]
        check(y in labels and (x == "-" if k == "bare" else x in labels), "letter")
        check(name in range(4) if k in ("ascii", "fullwidth") else name == -1, "name")
        text = p["layout"](k, y, x, names[name] if name >= 0 else "")
        check(p["observe"](j, text) == o["fields"], "format")
        correct += y == j["gold"]
        complete += (y == j["gold"] and x in ("-", j["other"]) and
                     (name < 0 or names[name] == order[0][1]))
        counts["matched"] += 1
        counts["chosen_correctly"] += y == j["gold"]
        check(set(d) == {"base", "pr319", "pr329", "control", "before", "after"}, "parsers")
        for key, value in d.items():
            check(value in (y, x) and value in labels, "unexpected extraction")
            counts[key] += value == y
        for name1 in ("base", "control", "after"):
            check(d[name1] == y, "letter fidelity")
    expected = {"bare": (48, 48, 48, 48, 48), "plain": (48, 48, 48, 48, 48),
                "bold": (47, 47, 47, 47, 47), "bold_period": (48, 48, 0, 48, 48),
                "ascii": (48, 48, 48, 0, 48), "fullwidth": (48, 47, 48, 0, 11)}
    for k, row in expected.items():
        keys = ("matched", "chosen_correctly", "pr319", "pr329", "before")
        check(grid[k]["sent"] == 48 and tuple(grid[k][key] for key in keys) == row, k)
    check((len(good), valid, correct, complete, tokens) == (288, 287, 286, 284, 40430), "totals")
    print(json.dumps(dict(requests=len(obs), valid=valid, correct=correct, all_fields=complete,
                          tokens=tokens, formats=grid), sort_keys=True))


if __name__ == "__main__":
    main()
