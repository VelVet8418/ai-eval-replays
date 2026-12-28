"""Validate one revision with the merged regression file and the existing 1,088-row probe."""

import io
import json
import os
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
import sys
import tempfile

here = Path(__file__).resolve().parent
sys.path[:0] = [str(Path.cwd()), str(Path(sys.argv[2]).resolve()), str(here)]
os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"


def offline(event, args):
    if event in ("socket.connect", "socket.bind", "socket.getaddrinfo"):
        raise RuntimeError("Offline probe")


sys.addaudithook(offline)
import numpy
import pandas
import pytest
from counter_grid import experiment


class Results:
    def __init__(self):
        self.outcomes = {}

    def pytest_runtest_logreport(self, report):
        if report.when == "call" or report.failed or report.skipped:
            self.outcomes[report.nodeid] = report.outcome


results = Results()
capture = io.StringIO()
with redirect_stdout(capture), redirect_stderr(capture):
    code = pytest.main(
        [
            "-q",
            "-p",
            "no:cacheprovider",
            "--disable-warnings",
            "--tb=short",
            "tests/test_output_integers.py",
        ],
        plugins=[results],
    )
if code not in (0, 1):
    raise RuntimeError(capture.getvalue()[-1300:])
with tempfile.TemporaryDirectory() as tmp:
    cases = experiment(Path(tmp))
data = {
    "python": sys.version.split()[0],
    "pandas": pandas.__version__,
    "numpy": numpy.__version__,
    "pytest": pytest.__version__,
    "tests": results.outcomes,
    "exit": int(code),
    "disagreed": "".join("1" if x[-2] == "disagreement" else "0" for x in cases),
    "cli": sum(x[-1] for x in cases),
}
Path(sys.argv[1]).write_text(
    json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n", "utf8", newline="\n"
)
print(
    len(data["tests"]),
    list(data["tests"].values()).count("passed"),
    len(cases),
    data["disagreed"].count("1"),
)
