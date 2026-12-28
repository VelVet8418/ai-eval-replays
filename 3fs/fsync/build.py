"""Build or check the offline view of two independent three-build runs."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from compare import compare
from verify import MODES, check, read, verify

REPEAT = "ba234209dc6644e4457b66bb5ad7aa721896544b9323fc93d66781a931f56c1d"


def documents():
    raw = (HERE / "repeat.json").read_bytes()
    check(hashlib.sha256(raw).hexdigest() == REPEAT, "repeat digest")
    repeat = json.loads(raw)
    check((repeat["python"], repeat["gxx"]) == ("3.12.4", "11.4.0"), "rebuild versions")
    check(compare(repeat) == 144, "rebuild")
    records = read()
    verify(records)
    first = {k: rows for m in MODES for k, rows in records[m]["cases"].items()}
    check(
        all(first[k] != rows for k, rows in repeat["cases"].items()),
        "independent timings",
    )
    return {"first": first, "repeat": repeat["cases"]}


def render():
    template = (HERE / "template.html").read_text(encoding="utf-8")
    check(template.count("@DATA@") == 1, "template marker")
    encoded = json.dumps(
        documents(), sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    check("<" not in encoded, "unexpected markup")
    return template.replace("@DATA@", encoded).encode("utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    check_only = parser.parse_args().check
    page = HERE / "index.html"
    result = render()
    if check_only:
        check(page.read_bytes() == result, "refresh the offline view")
        print("Both runs and 288 displayed observations match.")
    else:
        page.write_bytes(result)
        print(len(result), "bytes")
