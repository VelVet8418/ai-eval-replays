"""Reject a changed observation in every column of every trial."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify import read, verify


def main():
    data = read()
    verify(data)
    count = 0
    for mode in data.values():
        for trials in mode["cases"].values():
            for row in trials:
                for i, damage in enumerate(["unknown", 0, 2, -1, True, not row[5], -0.1]):
                    saved = row[i]
                    row[i] = damage
                    try:
                        verify(data)
                    except ValueError:
                        count += 1
                    else:
                        raise RuntimeError((row, i))
                    finally:
                        row[i] = saved
    if count != 1008:
        raise RuntimeError("coverage")
    print(count, "altered fsync records rejected.")


if __name__ == "__main__":
    main()
