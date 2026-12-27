"""Refresh the single-file view or check its embedded source."""
import json
from pathlib import Path
import re
import runpy
import sys

HERE = Path(__file__).resolve().parent
audit = runpy.run_path(str(HERE / "verify.py"))
obs = audit["read"]()
audit["verify"](obs)
selected = {name: obs[name] for name in ("orders", "files", "coverage", "last19")}
payload = json.dumps(selected, ensure_ascii=True, separators=(",", ":"), sort_keys=True)
if "<" in payload:
    raise ValueError("Unexpected markup")
page = HERE / "index.html"
html = page.read_text(encoding="utf8")
pattern = r'(?<=<script id="record" type="application/json">).*?(?=</script>)'
result, count = re.subn(pattern, lambda _: payload, html, flags=re.S)
if count != 1:
    raise ValueError("Missing or ambiguous record")
if sys.argv[1:] == ["--check"]:
    if result != html:
        raise ValueError("Refresh the embedded totals with build.py")
    print("The page contains all 24 orders, six patterns and the trailing control.")
elif not sys.argv[1:]:
    page.write_text(result, encoding="utf8", newline="\n")
else:
    raise SystemExit("Use build.py [--check]")
