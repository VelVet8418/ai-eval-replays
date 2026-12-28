"""Check both orders, three builds and both control paths without loading native code."""

from collections import Counter
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PINS = {
    "inputs.json": "7ce171421830603537e29a0b2d9dce84848637c835bac3b2a60f8ba8d67c5318",
    "record.json": "f25e0b774d3913afd6fad495b90fc168e01859b24c64c75e3ec2f26f92078562",
    "probe.py": "02ec844261e7140e2ca7d568aa27673d6ba42e4911323c63f7cef676f27048fb",
}
MODES = ("classic", "next", "abi3")


def check(ok, label):
    if not ok:
        raise ValueError(label)


def read():
    for name, pin in PINS.items():
        check(hashlib.sha256((HERE / name).read_bytes()).hexdigest() == pin, name)
    return json.loads((HERE / "record.json").read_bytes())


def verify(data):
    check(set(data) == set(MODES), "build modes")
    matrix = Counter()
    recipe = [
        (fn, delay, rc)
        for delay in (100, 350)
        for rc in (0, -1)
        for fn in ("hold", "force_fsync", "release")
    ]
    for mode in MODES:
        summary = data[mode]
        check(
            set(summary) == {"python", "gxx", "cases"}
            and (summary["python"], summary["gxx"]) == ("3.12.4", "11.4.0"),
            "compiler and runtime",
        )
        check(
            set(summary["cases"]) == {mode + "_" + side for side in ("base", "head")},
            "paired versions",
        )
        for side in ("base", "head"):
            rows = summary["cases"][mode + "_" + side]
            check(len(rows) == 24, "sample count")
            for i, (row, expected) in enumerate(zip(rows, recipe + recipe[::-1], strict=True)):
                check(type(row) is list and len(row) == 7, "observations")
                name, delay, rc, fd, value, entered, ms = row
                check((name, delay, rc) == expected and fd == 71 + i, "order and input")
                check(all(type(v) is int for v in (delay, rc, fd, value)) and value == rc, "return")
                check(type(ms) in (float, int) and 0 < ms < 1e6, "recorded duration")
                # Success depends only on the handshake, never on a speed threshold.
                wanted = name == "release" or (name == "force_fsync" and side == "head")
                check(entered is wanted, "peer ran before the stand-in returned")
                matrix[(side, name, entered)] += 1
    check(sum(matrix.values()) == 144, "trial count")
    return matrix


if __name__ == "__main__":
    verify(read())
    print("3FS          Three Linux builds. Peer acknowledged 0/24 then 24/24 calls.")
    print("             96 matching controls. All 144 simulated status codes preserved.")
