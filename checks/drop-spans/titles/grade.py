"""Run pinned LightEval callbacks on the fixed synthetic title responses."""

import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
from study import inputs
from rerun import load, conditions, check


def score(m, doc, parts):
    out = m.drop_qa.metrics[0].compute_sample(doc=doc, model_response=m.ModelResponse(text=parts))
    return {k: float(v) for k, v in out.items()}


def run(raw, site):
    def offline(event, args):
        if event in {"socket.connect", "socket.getaddrinfo", "socket.bind"}:
            raise RuntimeError("Network during grading")

    sys.addaudithook(offline)
    if site:
        sys.path.insert(0, str(site.resolve()))
    base, route = [conditions(raw, mode, False) for mode in (False, True)]
    replies = json.loads((HERE / "responses.json").read_bytes())["rows"]
    saved = {}
    for rec in inputs():
        line = {
            "question": "",
            "passage": "",
            "answer": {"spans": rec["spans"], "number": "", "date": {}},
            "validated_answers": {"spans": [], "number": [], "date": []},
        }
        left, right = [m.drop_qa.prompt_function(line, "drop") for m in (base, route)]
        check(left.choices == right.choices == [", ".join(rec["spans"])], "choices")
        text = replies[rec["id"]]["text"]
        row = {
            "base": score(base, left, [text]),
            "drop": score(route, right, [text]),
            "split": score(route, right, text.split(", ")),
        }
        if rec["format"] == "array":
            parts = json.loads(text)
            check(isinstance(parts, list) and all(isinstance(x, str) for x in parts), "strings")
            row["decoded"] = score(route, right, parts)
        saved[rec["id"]] = row
    for mode in ("open", "joined", "array"):
        seen = [v for k, v in saved.items() if k.endswith("-" + mode)]
        print(mode, len(seen), {key: sum(r[key]["em"] for r in seen) for key in seen[0]})
    return (
        json.dumps(saved, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    ).encode()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    targets = p.add_mutually_exclusive_group(required=True)
    targets.add_argument("--fetch", action="store_true")
    targets.add_argument("--sources", type=Path)
    p.add_argument("--site", type=Path)
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    actual = run(load(args.sources), args.site)
    if args.out:
        with args.out.open("xb") as f:
            f.write(actual)
    else:
        check(actual == (HERE / "scores.json").read_bytes(), "observations")
        print("All title grades match.")
