"""No gbench and no HTTP. Decode the 72 distinct (prompt, graph, cap) combinations."""
import hashlib
import json
from pathlib import Path
import platform
import sys

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer
import tokenizers


def check(value, message):
    if not value:
        raise ValueError(message)


def verify_file(path, expected):
    with path.open("rb") as stream:
        check(hashlib.file_digest(stream, "sha256").hexdigest() == expected, "asset digest differs")


def collect(where, data, idx):
    model, revision, weights, cfg = data["models"][idx]
    folder = where / revision
    verify_file(folder / "model_int8.onnx", weights)
    verify_file(folder / "tokenizer_config.json", cfg)
    verify_file(folder / "tokenizer.json", data["tokenizer"])
    tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
    end = tokenizer.token_to_id("<|im_end|>")
    check(end == 2, "unexpected end token")
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 3
    opts.inter_op_num_threads = 1
    opts.enable_mem_pattern = False
    network = ort.InferenceSession(str(folder / "model_int8.onnx"), opts, providers=["CPUExecutionProvider"])
    check(network.get_providers() == ["CPUExecutionProvider"], "device")
    # Associate the key and value outputs by name instead of relying on ONNX output order.
    kv = {f"past_key_values.{i}.{key}": f"present.{i}.{key}"
          for i in range(30) for key in ("key", "value")}
    check(set(kv) | {"input_ids", "position_ids", "attention_mask"} ==
          {node.name for node in network.get_inputs()}, "unexpected inputs")
    results = {}
    for case, prompts in data["prompts"].items():
        limit = 128 if case == "long" else 32
        cases = []
        for i, text in enumerate(prompts):
            initial = tokenizer.encode(text, add_special_tokens=False).ids
            check(tokenizer.decode(initial, skip_special_tokens=False) == text, "prompt round trip")
            ids = list(initial)
            result = []
            offset = 0
            cache = {name: np.zeros([1, 3, 0, 64], dtype=np.float32) for name in kv}
            while len(result) < limit:
                step = np.array([ids], dtype=np.int64)
                pos = np.arange(offset, offset + len(ids), dtype=np.int64)[None]
                offset += len(ids)
                logits, *states = network.run(["logits", *kv.values()], {
                    **cache, "input_ids": step, "attention_mask": np.ones([1, offset], dtype=np.int64),
                    "position_ids": pos})
                check(np.isfinite(logits[0, -1]).all(), "invalid logits")
                next_id = int(logits[0, -1].argmax())
                result.append(next_id)
                if next_id == end:
                    break
                ids = [next_id]
                cache = dict(zip(kv, states, strict=True))
            cases.append(dict(idx=i, model=idx, prompt=initial, tokens=result, text=tokenizer.decode(result),
                              finish="stop" if result[-1] == end else "length"))
        results[case] = cases
    return results


if __name__ == "__main__":
    root, src, model_id = sys.argv[1:]
    request = json.loads(Path(src).read_bytes())
    print(json.dumps(dict(host=platform.system(), arch=platform.machine(), python=platform.python_version(),
                          ort=ort.__version__, numpy=np.__version__, tokenizers=tokenizers.__version__,
                          threads=3, model=int(model_id), answers=collect(Path(root), request, int(model_id))),
                     separators=(",", ":"), sort_keys=True))
