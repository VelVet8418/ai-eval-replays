"""Build an offline view from the two CPU result files and verified reference graphs."""

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from verify import check, check_all


def build():
    models, win, linux = check_all()
    series = []
    for m, a, b in zip(models["rows"], win["rows"], linux["rows"], strict=True):
        check(a == b and m["key"] == a["key"], "hosts")
        series.append(
            {k: m[k] for k in ("key", "expect", "sha256")} | {"verdict": a["verdict"]}
        )
    raw = json.dumps(series, sort_keys=True, allow_nan=False, separators=(",", ":"))
    template = (HERE / "template.html").read_text("utf8")
    check(template.count("@SERIES@") == 1 and "<" not in raw, "template")
    return template.replace("@SERIES@", raw).encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    file = HERE / "index.html"
    content = build()
    if parser.parse_args().check:
        check(content == file.read_bytes(), "stale HTML")
        print("204 displayed cases agree.")
    else:
        file.write_bytes(content)
        print(len(content), "bytes")
