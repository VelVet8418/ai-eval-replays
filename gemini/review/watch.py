"""Count asyncio warnings by matching the spawned FFmpeg processes. Python 3.11+."""
import asyncio
from collections import Counter
import importlib.util
import json
import logging
from pathlib import Path
import platform
import re
import sys
import tempfile
import time
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("matrix", HERE / "matrix.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def observe(source, repeats):
    ids, seen, unknown = {}, [], []
    native = asyncio.create_subprocess_exec

    class Capture(logging.Handler):
        def emit(self, record):
            match = re.search(r"Unknown child process pid (\d+),", record.getMessage())
            if match:
                seen.append(int(match[1]))
            else:
                unknown.append(record.levelname)

    handler = Capture(logging.WARNING)
    logger = logging.getLogger("asyncio")
    logger.addHandler(handler)
    logger.propagate = False
    counters = {k: Counter() for k in ("base", "review")}
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        variants = m.load(root, source, HERE / "submitted.patch")
        # Alternate order and run in series to keep process ownership unambiguous.
        for path, family, _, _, _ in m.fixtures(root):
            if family != "damaged" and path.name not in ("tone_8000_1_40.wav", "tone_16000_2_40.wav"):
                continue
            ref = m.ffmpeg("-i", path, "-f", "s16le", "-acodec", "pcm_s16le",
                           "-ar", "16000", "-ac", "1", "-")
            for i in range(repeats):
                for j in (i % 2, 1-i % 2):
                    name = ("base", "review")[j]

                    async def observe_start(*a, **kw):
                        proc = await native(*a, **kw)
                        assert proc.pid not in ids and a[0] == "ffmpeg"
                        ids[proc.pid] = (name, path.name)
                        return proc

                    with patch.object(asyncio, "create_subprocess_exec", observe_start):
                        sent, status, finished, log = m.run_cli(variants[j], path)
                    expected = int(bool(j and ref.returncode))
                    assert sent == ref.stdout and (status, finished) == (expected, not expected)
                    if expected:
                        assert "ffmpeg exited with status " + str(ref.returncode) in log
                    counters[name][path.name] += 1
    time.sleep(0.2)
    logger.removeHandler(handler)
    assert len(ids) == 2 * 8 * repeats and not unknown
    counts = Counter(ids[p] for p in seen)
    report = [dict(revision=name, case=case, runs=runs, warnings=counts[name, case])
              for name in counters for case, runs in sorted(counters[name].items())]
    return dict(os=platform.system(), python=platform.python_version(),
                ffmpeg=m.ffmpeg("-version").stdout.split()[2].decode(),
                runs=len(ids), warning_count=len(seen), matching_results=len(ids), by_case=report)


if __name__ == "__main__":
    if len(sys.argv) != 2 or not __debug__:
        raise SystemExit("Run without -O: python watch.py upstream.py")
    print(json.dumps(observe(Path(sys.argv[1]), 12), indent=2))
