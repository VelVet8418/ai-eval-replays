"""Embed the 3 x 576 paired grade observations in a dependency-free page."""

import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from verify import ORDERS, SCENARIOS, check, verify


def project():
    data = json.loads((HERE / "observations.json").read_bytes())
    other = json.loads((HERE / "observations-Linux.json").read_bytes())
    verify(data, "Windows")
    verify(other, "Linux")
    result = {"orders": ORDERS, "pred": SCENARIOS}
    for k in ("base", "proposal"):
        result[k] = data[k]["scores"]
        check(result[k] == other[k]["scores"], "host parity")
    return result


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
