"""Run the fixed single-node models with ONNX Runtime CPU in a single thread."""

import argparse
import base64
import collections
import hashlib
import json
import platform
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixture import reference, rows, values


def run():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--deps", type=Path)
    p.add_argument("--infile", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    if a.deps:
        sys.path.insert(0, str(a.deps.resolve()))
    import numpy as np
    import onnxruntime as ort

    cases = json.loads(a.infile.read_bytes())
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 1
    opts.inter_op_num_threads = 1
    opts.log_severity_level = 4
    final = []
    counts = collections.Counter()
    for key, item in zip(rows(), cases["rows"], strict=True):
        s, _d, p, profile, o = key
        raw = base64.b64decode(item["model"], validate=True)
        if (
            list(key) != item["key"]
            or reference(key) != item["expect"]
            or hashlib.sha256(raw).hexdigest() != item["sha256"]
        ):
            raise ValueError(key)
        x = np.array(values(profile)[0], dtype=np.float32).reshape(1, 1, -1)
        session = ort.InferenceSession(
            raw, sess_options=opts, providers=["CPUExecutionProvider"]
        )
        if session.get_providers() != ["CPUExecutionProvider"]:
            raise RuntimeError("unexpected provider")
        try:
            got = session.run(["y"], {"x": x})[0]
        except Exception as e:
            error = str(e)
            if (
                type(e).__name__ != "InvalidArgument"
                or "Computed output shape is inconsistent with input spatial dimensions"
                not in error
            ):
                raise
            verdict = "shape_error"
            value = None
        else:
            if (
                got.shape != (1, 1, len(item["expect"]))
                or got.reshape(-1).tolist() != item["expect"]
            ):
                raise ValueError((key, got.shape))
            verdict = "match"
            value = got.astype(int).reshape(-1).tolist()
        final.append({"key": key, "observed": value, "verdict": verdict})
        counts[(o < s, verdict)] += 1
    result = {
        "os": platform.system(),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "ort": ort.__version__,
        "fixture": hashlib.sha256(a.infile.read_bytes()).hexdigest(),
        "rows": final,
    }
    a.out.write_text(
        json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n",
        "utf8",
        newline="\n",
    )
    print(result["os"], result["ort"], result["numpy"], counts, flush=True)


if __name__ == "__main__":
    run()
