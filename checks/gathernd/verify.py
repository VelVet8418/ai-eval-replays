"""Validate the saved matrix independently with the Python standard library."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WIN_HASH = "b7cbfaf82d0028d6174429544698be82f725668974aa46b05b586439e1e68b79"


def validate(rows):
    assert len(rows) == 600
    remaining = {(op, r, a, k, g, s) for op in (12, 13) for r in range(1, 6)
                 for a in (None, *range(r)) for k in range(1, r-(a or 0)+1)
                 for g in ((), (5,), (5, 2)) for s in (True, False)}
    failures = 0
    for row in rows:
        rank = len(row["data"])
        attr, k, grid, symbolic = (row[key] for key in ("batch_dims", "k", "grid", "symbolic"))
        remaining.remove((row["opset"], rank, attr, k, tuple(grid), symbolic))
        batch = attr or 0
        data = [2, 3, 4, 2, 3][:rank]
        x = ["D0", "D1", "D2", "D3", "D4"][:rank] if symbolic else data
        y = x[:batch] + (["G0", "G1"][:len(grid)] if symbolic else grid)
        assert row["indices"] == y + [k] and row["data"] == x
        assert row["base"] == y + x[k:]
        assert row["head"] == row["expected"] == y + x[batch+k:]
        assert row["cpu"] == data[:batch] + grid + data[batch+k:]
        assert row["numpy_equal"] is True
        failures += row["head"] != row["base"]
    assert not remaining and failures == 240


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Require assertions")
    win = (ROOT / "windows.json").read_bytes()
    assert hashlib.sha256(win).hexdigest() == WIN_HASH
    expected = json.loads(win)["rows"]
    validate(expected)
    print("Saved Windows matrix complete: 600 distinct cases, 240 corrections, 360 unchanged.")
    replay = ROOT / "onnxruntime-34820" / "results.json"
    if replay.is_file():
        rows = json.loads(replay.read_bytes())["rows"]
        validate(rows)
        assert rows == expected
        print("Local replay matches all 600 Windows records.")
    else:
        print("Saved data only. Run gather.py to execute models.")
