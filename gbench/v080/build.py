"""Refresh the self-contained HTML observations from the audited JSON files."""
import json
from pathlib import Path
import re
import runpy
import sys


HERE = Path(__file__).resolve().parent
ns = runpy.run_path(str(HERE / "verify.py"))
ns["verify"]()
data = {k:ns["read"](k) for k in ("before-sources", "after-sources", "before-trace", "after-trace")}
data["rev"] = ns["REV"]
target = HERE / "index.html"
old = target.read_text(encoding="utf-8")
bundle = json.dumps(data, sort_keys=True, ensure_ascii=True, separators=(",", ":")).replace("<", r"\u003c")
new, n = re.subn(r'(<script type="application/json" id="observations">).*?(</script>)',
                 lambda m:m[1]+bundle+m[2], old, flags=re.DOTALL)
if n != 1:
    raise ValueError("one embedded data block required")
if sys.argv[1:] == ["--check"]:
    if old != new:
        raise SystemExit("refresh the embedded observation block")
    print("HTML contains the checked observations.")
elif not sys.argv[1:]:
    target.write_text(new, encoding="utf-8", newline="\n")
else:
    raise SystemExit("build.py [--check]")
