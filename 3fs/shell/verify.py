"""Validate the nine shell outcomes without running a solver or reading pickle data."""
import json
import hashlib
from pathlib import Path
import re
import sys


def require(ok, context):
    if not ok:
        raise ValueError(context)


def verify(data):
    require(set(data) == {"base", "539", "539+541"}, "variant set")
    for variant, rows in data.items():
        success, retry, fresh = rows
        saved = success["matrices"]
        require(len(saved) == 1 and saved == retry["matrices"], variant + " matrix changed")
        name, digest = next(iter(saved.items()))
        require(name == "DataPlacementModel-EC-v_6-b_4-r_2-k_3-\u03bb_1-lb_1-ub_0/incidence_matrix.pickle"
                and re.fullmatch("[0-9a-f]{64}", digest), variant + " matrix identity")
        require(fresh["matrices"] == {}, variant + " unexpected matrix")
        for index, row in enumerate(rows):
            expected_exit = int(index > 0 and variant != "base")
            require(type(row["exit"]) is int and row["exit"] == expected_exit
                    and row["next_step"] is (expected_exit == 0)
                    and type(row["failed_windows"]) is int and row["failed_windows"] == (0 if index == 0 else 2)
                    and row["signal"] == ("saved solution to", "maxTimeLimit", "infeasible")[index],
                    f"{variant} case {index + 1}")
    print("PASS: 9 shell outcomes, 3 preserved matrices, 3 fresh failures without matrices")


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("results.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    if len(sys.argv) == 1:
        require(hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
                == "246a85b4adfad99ade146241a4404db5a9874273ff68844806e39c06ab6941a2",
                "archived observations changed")
    verify(data)
