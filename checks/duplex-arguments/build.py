"""Refresh just the recorded data in the standalone explorer."""
from collections import Counter
import json
from pathlib import Path
import re
import runpy
import sys

HERE = Path(__file__).resolve().parent
api = runpy.run_path(str(HERE / "verify.py"))
source = api["records"]()
api["verify"](source)
cases = {key: {"values": pair, **{arm: source[arm]["examples"][key]["single"] for arm in api["ARMS"]}}
         for key, pair in api["CASES"].items()}
delta = Counter((row["main"][m][3], row["proposal"][m][3]) for row in cases.values() for m in range(8))
doc = {"cases": cases, "equivalent": [source[k]["corpus"]["decisions"].count("1") for k in api["ARMS"]],
       "changes": [delta[key] for key in ((1, 1), (0, 0), (0, 1), (1, 0))]}
payload = json.dumps(doc, ensure_ascii=True, separators=(",", ":"), sort_keys=True)
if "<" in payload:
    raise ValueError("Unexpected markup")
html = HERE / "index.html"
before = html.read_text(encoding="utf8")
pattern = r'(?<=<script id="records" type="application/json">).*?(?=</script>)'
after, n = re.subn(pattern, lambda match: payload, before, flags=re.S)
if n != 1:
    raise ValueError("Expected a single record")
if sys.argv[1:] == ["--check"]:
    if before != after:
        raise ValueError("Refresh the embedded record with build.py")
    print("Matched all 384 case, placement and version combinations in the explorer.")
elif not sys.argv[1:]:
    html.write_text(after, encoding="utf8", newline="\n")
else:
    raise SystemExit("Use build.py or build.py --check")
