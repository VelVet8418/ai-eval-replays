"""Build a standalone page from checked results."""

import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from validation_check import read, verify

sys.path.insert(0, str(HERE / "titles"))
import audit_titles
from study import inputs, FORMATS


def project():
    data = read()
    verify(data)
    meta, ratings = audit_titles.read()
    counts = audit_titles.verify(meta, ratings)
    examples = {name: [[] for i in range(24)] for name in FORMATS}
    for q in inputs():
        rid = q["id"]
        examples[q["format"]][q["pair"]].append(
            dict(id=rid, spans=q["spans"], text=meta["rows"][rid]["text"], scores=ratings[rid])
        )
    return dict(
        validation=data,
        counts=counts,
        examples=examples,
        model=meta["reported"],
        request=meta["requested"],
        instructions=FORMATS,
    )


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
