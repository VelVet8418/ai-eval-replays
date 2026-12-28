"""Build a single offline page. Every displayed grade comes from the CLI records."""

import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from cases import groups
from verify import ARMS, check, verify


def project():
    data = json.loads((HERE / "observed.json").read_bytes())
    verify(data)
    examples = []
    layouts = {}
    for label, rows in groups():
        layouts[label] = {a: data[a][label]["metrics"] for a in ARMS}
        for i in range(0, len(rows), 4):
            text = rows[i][2]
            prefix, marker, rest = text.partition("My draft was ")
            left, middle, grouped = rest.partition(" but my final answer is ")
            check(marker and middle and rows[i + 2][2] == text, "paired replies")
            check(int(left) == int(rows[i + 2][1]) and int(grouped[-3:]) == int(rows[i][1]), "numbers")
            if label == "suffix":
                examples.append(
                    {
                        "text": text,
                        "preamble": prefix,
                        "start": marker,
                        "draft": left,
                        "middle": middle + grouped[:-3],
                        "suffix": grouped[-3:],
                        "first": [data[a][label]["grades"][i][0] for a in ARMS],
                        "runs": {},
                    }
                )
            item = examples[i // 4]
            check(text == item["text"], "fixed first reply")
            tasks = []
            for j in (i, i + 2):
                entry = {"gold": rows[j][1], "second": data["base"][label]["grades"][j + 1][0]}
                for arm in ARMS:
                    first, second = data[arm][label]["grades"][j : j + 2]
                    check(
                        first[0] == item["first"][ARMS.index(arm)] and second[0] == entry["second"],
                        "paired extraction",
                    )
                    entry[arm] = [first[2], second[2]]
                tasks.append(entry)
            item["runs"][label] = tasks
    return {"examples": examples, "layouts": layouts}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    template = (HERE / "template.html").read_text(encoding="utf8")
    if template.count("@EVIDENCE@") != 1:
        raise ValueError("evidence marker")
    payload = json.dumps(
        project(), sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False
    )
    payload = payload.replace("<", "\\u003c").replace("&", "\\u0026").replace(">", "\\u003e")
    html = template.replace("@EVIDENCE@", payload).encode("utf8")
    target = HERE / "index.html"
    if args.check:
        if html != target.read_bytes():
            raise ValueError("Rebuild " + str(target))
    else:
        target.write_bytes(html)
    print("Standalone HTML checked", len(html))


if __name__ == "__main__":
    main()
