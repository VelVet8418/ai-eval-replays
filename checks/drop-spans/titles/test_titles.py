"""Change each grade, response and usage count without relying on file checksums."""

from copy import deepcopy
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit_titles import read, verify, row_check, inputs


def run():
    meta, ratings = read()
    verify(meta, ratings)
    count = 0
    for q in inputs():
        orig = meta["rows"][q["id"]]
        scores = ratings[q["id"]]
        edits = []
        for name in scores:
            for field in scores[name]:
                bad = deepcopy(scores)
                bad[name][field] = True
                edits.append((orig, bad))
        edits.append(({**orig, "total_tokens": orig["total_tokens"] + 1}, scores))
        edits.append(({**orig, "text": ""}, scores))
        for reply, row in edits:
            try:
                row_check(q, reply, row)
            except ValueError:
                count += 1
            else:
                raise RuntimeError(q["id"])
    if count != 1104:
        raise RuntimeError(count)
    print(count, "altered title records rejected.")


if __name__ == "__main__":
    run()
