"""Edit one recorded outcome at a time, bypassing the JSON file digests."""

from copy import deepcopy
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify import HOSTS, integration_checks, load, signal_checks

data = load("results.json")
more = load("integration.json")
signal_checks(data)
integration_checks(data, more)


def reject(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return 1
    raise RuntimeError("An altered record passed")


count = 0
for host in HOSTS:
    for i in range(10):
        for j in range(7):
            edit = deepcopy(data)
            edit["hosts"][host]["rounds"][i][j][1] = "failed"
            count += reject(signal_checks, edit)
    for key in ("before", "after", "policy"):
        edit = deepcopy(data)
        mapping = edit["hosts"][host][key]
        mapping[next(iter(mapping))] = "unrecorded"
        count += reject(signal_checks, edit)
    for key in ("focus", "files"):
        edit = deepcopy(more)
        edit["combined"][host][key] = ""
        count += reject(integration_checks, data, edit)
for i in range(7):
    edit = deepcopy(data)
    edit["hosts"]["Windows"]["original_isolated_exits"][i] = 0
    count += reject(signal_checks, edit)
for key in data["gates"]:
    edit = deepcopy(data)
    edit["gates"][key] = False
    count += reject(signal_checks, edit)
for key in more["observations"]:
    edit = deepcopy(more)
    edit["observations"][key]["Linux"] = ""
    count += reject(integration_checks, data, edit)
for key in more["sets"]:
    edit = deepcopy(more)
    rows = edit["sets"][key]["outcomes"]
    del rows[next(iter(rows))]
    count += reject(integration_checks, data, edit)
if count != 172:
    raise RuntimeError(count)
print(count, "altered gbench signal and integration records rejected.")
