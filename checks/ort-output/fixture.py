"""Generate small 1D ConvTranspose models for a numerical comparison on CPU."""

import argparse
import base64
import hashlib
import itertools
import json
import sys
from pathlib import Path


def rows():
    for stride, dilation, padding, profile in itertools.product(
        range(1, 4), range(1, 5), range(3), ("ones", "distinct")
    ):
        for extra in range(max(stride, dilation)):
            yield stride, dilation, padding, profile, extra


def values(profile):
    if profile == "ones":
        return [1] * 5, [1] * 3, 0
    if profile == "distinct":
        return [1, 2, 3, 4, 5], [1, 2, 3], 7
    raise ValueError(profile)


def reference(key):
    stride, dilation, padding, profile, extra = key
    x, w, b = values(profile)
    n = (len(x) - 1) * stride - 2 * padding + dilation * (len(w) - 1) + extra + 1
    result = [b] * n
    for i, t in enumerate(x):
        for j, u in enumerate(w):
            pos = i * stride + j * dilation - padding
            if 0 <= pos < n:
                result[pos] += t * u
    return result


def tensor(key):
    import torch

    stride, dilation, padding, profile, extra = key
    x, w, b = values(profile)

    def v(z):
        return torch.tensor(z, dtype=torch.float32).reshape(1, 1, -1)

    with torch.no_grad():
        y = torch.nn.functional.conv_transpose1d(
            v(x),
            v(w),
            None if profile == "ones" else torch.tensor([b], dtype=torch.float32),
            stride=stride,
            padding=padding,
            output_padding=extra,
            dilation=dilation,
        )
        return y.reshape(-1).tolist()


def build(key):
    import onnx
    from onnx import TensorProto as T
    from onnx import helper as h

    stride, dilation, padding, profile, extra = key
    x, w, b = values(profile)
    init = [h.make_tensor("w", T.FLOAT, [1, 1, len(w)], w)]
    if profile != "ones":
        init.append(h.make_tensor("b", T.FLOAT, [1], [b]))
    node = h.make_node(
        "ConvTranspose",
        ["x"] + [z.name for z in init],
        ["y"],
        kernel_shape=[len(w)],
        strides=[stride],
        pads=[padding, padding],
        dilations=[dilation],
        output_padding=[extra],
    )
    graph = h.make_graph(
        [node],
        "one-dimensional",
        [h.make_tensor_value_info("x", T.FLOAT, [1, 1, len(x)])],
        [h.make_tensor_value_info("y", T.FLOAT, [1, 1, "length"])],
        init,
    )
    proto = h.make_model(
        graph,
        opset_imports=[h.make_opsetid("", 18)],
        ir_version=9,
        producer_name="cpu-shape-check",
    )
    onnx.checker.check_model(proto, full_check=True)
    return proto.SerializeToString(deterministic=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deps", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.deps:
        sys.path.insert(0, str(args.deps.resolve()))
    import onnx
    import torch

    torch.set_num_threads(1)
    print(torch.__version__, onnx.__version__, flush=True)
    output = []
    for key in rows():
        model = build(key)
        expected = reference(key)
        if tensor(key) != expected:
            raise ValueError(key)
        output.append(
            {
                "key": key,
                "expect": expected,
                "sha256": hashlib.sha256(model).hexdigest(),
                "model": base64.b64encode(model).decode(),
            }
        )
    result = {"onnx": onnx.__version__, "torch": torch.__version__, "rows": output}
    args.out.write_text(
        json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n",
        "utf8",
        newline="\n",
    )
    print(
        len(output),
        "PyTorch CPU results equal the direct sum. All generated graphs passed the ONNX checker.",
    )


if __name__ == "__main__":
    main()
