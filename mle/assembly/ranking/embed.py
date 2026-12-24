"""Refresh or check the offline data block. The HTML is also the page template."""
import argparse
import csv
import hashlib
from itertools import product
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent


def data(patterns, result):
    raw = patterns.read_bytes().replace(b"\r\n", b"\n")
    saved = json.loads(result.read_bytes())
    if hashlib.sha256(raw).hexdigest() != saved["patterns_sha256"]:
        raise ValueError("Unexpected histogram")
    columns = ["".join(t) for t in product("-01", repeat=3)]
    groups = {}
    for row in csv.DictReader(raw.decode("ascii").splitlines()):
        values = {c:int(row["p"+c]) for c in columns if int(row["p"+c])}
        if sum(values.values()) != 75 or min(values.values()) < 0:
            raise ValueError("Unexpected coverage")
        groups.setdefault(row["group"], {})[row["metric"]] = values
    reports = [saved["by_k"][str(k)]["reports"] for k in (1, 2, 3)]
    outcomes = [{s: x["outcomes"] for s, x in group.items()} for group in reports]
    if len(groups) != 7 or any(len(g) != 7 for g in groups.values()):
        raise ValueError("Unexpected group or metric count")
    return dict(groups=groups, outcomes=outcomes)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--patterns", type=Path, default=ROOT.parent / "patterns.csv")
    p.add_argument("--result", type=Path, default=ROOT / "result.json")
    p.add_argument("--write", action="store_true", help="update embedded JSON in index.html")
    a = p.parse_args()
    page = ROOT / "index.html"
    html = page.read_text("utf-8")
    blob = json.dumps(data(a.patterns, a.result), separators=(",", ":")).replace("<", "\\u003c")
    new, n = re.subn(r'(<script id="inputs" type="application/json">).*?(</script>)',
                     lambda m: m[1] + blob + m[2], html, flags=re.S)
    if n != 1:
        raise ValueError("Expected a single inputs block")
    if a.write:
        page.write_text(new, encoding="utf-8", newline="\n")
    elif html != new:
        raise ValueError("Embedded input differs. Review data before running --write.")
    print("Checked 49 histograms and nine sets of outcome counts.")


if __name__ == "__main__":
    main()
