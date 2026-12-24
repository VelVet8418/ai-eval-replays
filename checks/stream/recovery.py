"""Inspect saved, offline xAI SDK traces without loading SDK code."""
import json
from pathlib import Path
from collections import defaultdict

source = Path(__file__).with_name("windows.json")
if not __debug__:
    raise RuntimeError("Run without -O")
rows = json.loads(source.read_text(encoding="utf8"))["rows"]
assert len(rows) == 768
groups = defaultdict(list)
for r in rows:
    if r["score_mask"] in (1, 2, 3) and r["role_mask"] in (2, 3):
        groups[r["index"], r["text"], r["score_mask"], r["role_mask"], r["view"]].append(r)
assert len(groups) == 48
for (index, text, mask, roles, view), group in groups.items():
    assert [r["prefix"] for r in group] == [1, 2, 3]
    n = mask.bit_count()
    saved = [mask & 1, n, n]
    for i, r in enumerate(group):
        visible = i != 1 or roles == 3
        assert r["279"] == [visible, visible, saved[i] if visible else 0, saved[i]]
        assert r["286"] == [True, True, 0, 0]
        assert r["combined"] == [True, True, saved[i], saved[i]]
print("Verified 12 synthetic inputs x 2 views per role pattern, 2 patterns, 144 prefix records.")
