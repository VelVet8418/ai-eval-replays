"""Isolate the difference between the two parent runs of the no-mutation test."""

import json
import os
from pathlib import Path
import sys

sys.path[:0] = [str(Path.cwd()), str(Path(sys.argv[2]).resolve())]
os.environ["TQDM_DISABLE"] = "1"


def offline(event, args):
    if event in {"socket.connect", "socket.bind", "socket.getaddrinfo"}:
        raise RuntimeError("Network request in an offline test")


sys.addaudithook(offline)
import numpy as np
import pandas as pd
from mlebench.utils import import_fn

grade = import_fn("mlebench.competitions.uw-madison-gi-tract-image-segmentation.grade:grade")


def observations():
    results = []
    for dtype in ("int64", "int32", "Int64"):
        for blank in (False, True):
            answer = pd.DataFrame(
                {
                    "id": ["case8_day3_slice_0001"] * 2 + ["case8_day3_slice_0002"] * 2,
                    "class": ["large_bowel", "stomach"] * 2,
                    "predicted": [None if blank else "2 1", "4 1", "10 1", "13 1"],
                    "image_height": pd.Series([4] * 4, dtype=dtype),
                    "image_width": pd.Series([4] * 4, dtype=dtype),
                }
            )
            submit = answer[["id", "class", "predicted"]].iloc[::-1].reset_index(drop=True)
            tables = [submit, answer]
            saved = [t.copy(deep=True) for t in tables]
            score = float(grade(submit, answer))
            changed = [
                [k for k in table if not table[k].equals(old[k])]
                for old, table in zip(saved, tables, strict=True)
            ]
            results.append(
                {
                    "input": dtype,
                    "blank": blank,
                    "score": round(score, 8),
                    "output": [str(answer[k].dtype) for k in ("image_height", "image_width")],
                    "changed": changed,
                }
            )
    return {"int_dtype": str(np.dtype(int)), "observations": results}


if __name__ == "__main__":
    data = observations()
    print(data["int_dtype"], [r["changed"] for r in data["observations"]])
    Path(sys.argv[1]).write_text(
        json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf8", newline="\n"
    )
