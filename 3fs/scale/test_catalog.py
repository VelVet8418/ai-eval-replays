"""Exercise all catalog cases and invalid input handling in isolated Python processes."""
from copy import deepcopy
import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
calls = [0, 0, 0]


def cli(*args, status=0, contains=""):
    cmd = [sys.executable, "-I", "-B", "-S", "-X", "utf8", str(HERE / "catalog.py")]
    p = subprocess.run(cmd + list(map(str, args)), capture_output=True, text=True, encoding="utf-8")
    assert p.returncode == status and "Traceback" not in p.stderr and contains in p.stderr, (args, p)
    calls[status] += 1
    return p.stdout


def test(root):
    expected = (HERE / "catalog.csv").read_text("ascii")
    assert cli() == cli("list") == expected
    cases = list(csv.DictReader(expected.splitlines()))
    assert len(cases) == 12 and sum(c["mode"] == "auto" for c in cases) == 9
    for c in cases:
        v, r, b = (int(c[key]) for key in ("v", "r", "b"))
        path = root / f"{v}-{r}.json"
        txt = path.with_suffix(".txt")
        extra = ["--degree", r] if c["mode"] == "manual" else []
        row = cli("export", v, *extra, "--json", path, "--matrix", txt)
        assert list(csv.DictReader(row.splitlines())) == [c]
        assert cli("check", "--json", path) == cli("check", "--matrix", txt) == row
        groups = json.loads(path.read_bytes())["groups"]
        raw = txt.read_bytes()
        assert sha256(raw).hexdigest() == c["matrix_sha256"]
        assert len(groups) == b and raw.count(b"\n") == v
        for i, line in enumerate(raw.splitlines()):
            assert len(line) == b and [j for j, x in enumerate(line) if x == 49] == [
                j for j, g in enumerate(groups) if i in g]
    txt, path = root / "125-31.txt", root / "125-31.json"
    bad = root / "bad"
    raw = txt.read_bytes()
    bad.write_bytes(raw.replace(b"\n", b"\r\n"))
    assert cli("check", "--matrix", bad) == cli("check", "--matrix", txt)
    for data in (b"", raw[1:], raw[776:], raw + raw[:776], raw + b"\n",
                 raw.replace(b"0", b" ", 1), raw.replace(b"1", b"2", 1),
                 raw.replace(b"1", b"0", 1), raw.replace(b"\n", b"0\n")):
        bad.write_bytes(data)
        cli("check", "--matrix", bad, status=1)
    data = json.loads(path.read_bytes())
    g = data["groups"]
    for obj in (None, {}, dict(data, k=4), dict(data, r=31.0), dict(data, extra=0),
                dict(data, groups=g[:-1]), dict(data, groups=[g[1][::-1]]+g[1:])):
        bad.write_text(json.dumps(obj), encoding="utf-8")
        cli("check", "--json", bad, status=1)
    bad.write_text('{"k":5,' + json.dumps(data)[1:], encoding="utf-8")
    cli("check", "--json", bad, status=1, contains="duplicate")
    for x in (True, None, -1, 125, 0.0, "0", g[0][1], []):
        obj = deepcopy(data)
        obj["groups"][0][0] = x
        bad.write_text(json.dumps(obj), encoding="utf-8")
        cli("check", "--json", bad, status=1)
    # Preserve row and column sums but break the exact pair balance of AG(3,5).
    g[0][1], g[1][1] = g[1][1], g[0][1]
    bad.write_text(json.dumps(data), encoding="utf-8")
    cli("check", "--json", bad, status=1, contains="pair count")
    for args in (["check"], ["check", "--json", path, "--matrix", txt],
                 ["check", "--json", path, "--json", path], ["check", "--mat", txt],
                 ["export", 127], ["export", 133, "--json", bad],
                 ["export", 127, "--degree", 0, "--json", bad],
                 ["export", 125, "--matrix", bad, "--json", bad]):
        cli(*args, status=2)
    new = root / "new"
    cli("export", 127, "--json", new, "--matrix", txt, status=1)
    assert not new.exists() and txt.read_bytes() == raw


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    with TemporaryDirectory() as tmp:
        test(Path(tmp))
    print(f"PASS: {calls[0]} valid, {calls[1]} invalid data/file, {calls[2]} usage errors")
