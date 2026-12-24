"""Alter the decoded records in memory, bypassing the compressed input digest."""
from copy import deepcopy
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify as v


def edits():
    for host in v.HOSTS:
        for key, value in (("count", 0), ("batch", "0"*64), ("cap", 0), ("slice", "a"*64)):
            yield ("correctness", host, "runs", 6, key), value
    yield ("correctness", "Windows", "batch_rows"), [1, 161]
    yield ("input", "groups"), 2
    yield ("clock_control", "heavy", 1, "VmHWM"), 12000000
    yield ("frozen", 1), "2000-01-01T00:00:00+00:00"
    for phase in ("initial", "confirmed"):
        base = ("measurements", phase, "Linux")
        for key, value in (("workers", 1), ("script", ""), ("io_threads", 2)):
            yield base + (key,), value
        for key, value in (("peak_bytes", 1), ("position", 1), ("inner", 0),
                           ("variant", "batch"), ("out", "f"*64), ("source_sha256", "d"*64)):
            yield base + ("runs", 0, key), value
        yield base + ("runs", 0, "wall_ns", 1), -1
        yield base + ("runs", 0, "cpu_ns", 1), False


def main():
    original = v.read()
    v.verify(original)
    count = 0
    for path, value in edits():
        obj = deepcopy(original)
        leaf = obj
        for k in path[:-1]:
            leaf = leaf[k]
        assert leaf[path[-1]] != value, path
        leaf[path[-1]] = value
        try:
            v.verify(obj)
        except AssertionError:
            count += 1
        else:
            raise RuntimeError(path)
    for i in (0, 2, 3):
        obj = deepcopy(original)
        for host in v.HOSTS:
            runs = obj["correctness"][host]["controls"]
            runs[i]["batch"] = "contradiction"
        try:
            v.verify(obj)
        except AssertionError:
            count += 1
        else:
            raise RuntimeError("matching erroneous boundary records")
    assert count == 37
    print("Rejected 37 altered Parquet records, including three matching errors on both hosts.")


if __name__ == "__main__":
    main()
