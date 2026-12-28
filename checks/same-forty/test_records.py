"""Negative controls for the two observed versions. No upstream packages required."""
from copy import deepcopy
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
lib = run_path(str(ROOT / "verify.py"))
require = lib["require"]


def reject(operation, *args):
    try:
        operation(*args)
    except ValueError:
        return 1
    raise RuntimeError("An altered record was accepted")


def focused_trials(data):
    # Replace just the selected row. Other cases sharing a row ID must keep their own record.
    count = 0
    for label in ("base", "candidate"):
        record = data[label]
        table = list(record["table"])
        trial = dict(record, table=table)
        for i, key in enumerate(lib["scenarios"]()):
            _, total, _, _ = key
            _, _, _, _, row, neighbor = record["rows"][i]
            fields = record["table"][row]
            # Change the printed outcome without changing any of the scored pairs.
            bogus = "A higher" if fields["verdict"] == "no clear difference" else "no clear difference"
            table[row] = dict(fields, verdict=bogus)
            count += reject(lib["inspect_one"], trial, i, key, label)
            table[row] = fields
            if total != -1:
                fields = record["table"][neighbor]
                table[neighbor] = dict(fields, unscored_a=fields["unscored_a"] + 1)
                count += reject(lib["inspect_one"], trial, i, key, label)
                table[neighbor] = fields
            else:
                require(neighbor is None, "only one test expected")
    require(count == 9300, "per-setting controls")
    return count


def metadata_trials(data):
    count = 0
    changes = [
        (("revision",), "unpinned"),
        (("base", "fixture"), "unknown"),
        (("base", "probe"), "unknown"),
        (("candidate", "module"), "unknown"),
        (("candidate", "presets"), "unknown"),
        (("base", "models"), 238),
        (("candidate", "stream"), "unexpected"),
        (("base", "rows", 0, 1), False),
        (("base", "rows", 1, 4), -1),
        (("base", "rows", 2, 5), None),
        (("base", "table", 0, "p_value"), 0.125),
        (("runs", 0, "pytest"), "unrecorded"),
        (("runs", 0, "candidate", "rows_hash"), "wrong digest"),
        (("runs", 0, "base", "stream"), "wrong stream"),
        (("runs", 1), data["runs"][0]),
        (("base", "extra"), "unknown field"),
        (("candidate", "rows"), data["candidate"]["rows"][:-1]),
        (("base", "table"), data["base"]["table"] + [data["base"]["table"][0]]),
        (("candidate", "table"), data["candidate"]["table"] + [{}]),
    ]
    for path, value in changes:
        trial = deepcopy(data)
        selected = trial
        for key in path[:-1]:
            selected = selected[key]
        selected[path[-1]] = value
        count += reject(lib["verify"], trial)
    with TemporaryDirectory() as temp:
        file = Path(temp) / "test.json"
        for altered in (b'{"n":1,"n":2}\n', b'{"n":NaN}\n', b'{"n":', b'{"n": 2}\n'):
            file.write_bytes(altered)
            count += reject(lib["load"], file)
    require(count == 23, "metadata and format controls")
    return count


if __name__ == "__main__":
    original = lib["load"](ROOT / "observations.json")
    lib["verify"](original)
    rows = focused_trials(original)
    metadata = metadata_trials(original)
    require(original == lib["load"](ROOT / "observations.json"), "input changed")
    print(f"Rejected {rows} altered observations and {metadata} structural or file changes.")
