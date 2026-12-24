"""Recheck microsoft/onnxruntime#34820 without importing code from the PR."""
import ast
import hashlib
import inspect
import json
import os
import platform
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PR = ROOT / "onnxruntime-34820"
for key in list(os.environ):
    if key.upper() not in {"SYSTEMROOT", "WINDIR", "COMSPEC", "PROCESSOR_ARCHITECTURE"}:
        del os.environ[key]
(ROOT / "tmp").mkdir(exist_ok=True)
for name in ("TEMP", "TMP", "HOME", "APPDATA", "LOCALAPPDATA", "USERPROFILE"):
    os.environ[name] = str(ROOT / "tmp")

def offline(event, args):
    if event.startswith(("socket.connect", "socket.getaddrinfo", "subprocess.Popen", "os.system")):
        raise RuntimeError(event)

sys.addaudithook(offline)
sys.path.insert(0, str(ROOT / "deps"))
import numpy as np
import onnx
import onnxruntime as ort
import sympy
from onnx import TensorProto as T, helper
from onnxruntime.tools.symbolic_shape_infer import SymbolicShapeInference as SSI, get_attribute, is_literal


def _infer_GatherND(self, node):
    data_shape = self._get_shape(node, 0)
    data_rank = len(data_shape)
    indices_shape = self._get_shape(node, 1)
    batch_dims = get_attribute(node, "batch_dims", 0)
    last_index_dimension = indices_shape[-1]
    assert is_literal(last_index_dimension) and last_index_dimension <= data_rank - batch_dims
    new_shape = indices_shape[:-1] + data_shape[batch_dims + last_index_dimension :]
    vi = self.known_vi_[node.output[0]]
    vi.CopyFrom(
        helper.make_tensor_value_info(
            node.output[0],
            self.known_vi_[node.input[0]].type.tensor_type.elem_type,
            new_shape,
        )
    )


def check_sources():
    for name, digest, fn in [
        ("base", "51b589362dbfce682bfd16c73dddc6f8e207f75b3684ef2ae38083db07b1f1c9", SSI._infer_GatherND),
        ("head", "a58944b7461a8136c0e6be91944664724fdc0d8e637f4c21066d7d8bdf0fe046", _infer_GatherND),
    ]:
        data = (PR / (name + ".txt")).read_bytes()
        assert hashlib.sha256(data).hexdigest() == digest
        tree = ast.parse(data)
        for func in [fn, get_attribute, is_literal, SSI._get_shape]:
            method = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == func.__name__]
            assert len(method) == 1
            assert ast.dump(ast.parse(textwrap.dedent(inspect.getsource(func))).body[0]) == ast.dump(method[0]), func


def dims(vi):
    shape = vi.type.tensor_type
    assert shape.HasField("shape")
    return [d.dim_param or d.dim_value for d in shape.shape.dim]


def run():
    assert __debug__  # never run with -O
    check_sources()
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = opts.inter_op_num_threads = 1
    original = SSI._infer_GatherND
    for opset in (12, 13):
        for rank in range(1, 6):
            d = [2 + a % 3 for a in range(rank)]
            data = np.arange(np.prod(d), dtype=np.float32).reshape(d)
            for attr in [None, *range(rank)]:
                b = attr or 0
                for k in range(1, rank - b + 1):
                    for grid in ([], [5], [5, 2]):
                        i = d[:b] + grid + [k]
                        ids = np.arange(np.prod(i), dtype=np.int64).reshape(i) % d[b:b+k]
                        ref = np.array([data[p[:b] + tuple(ids[p])] for p in np.ndindex(*i[:-1])])
                        ref = ref.reshape(tuple(i[:-1]) + ref.shape[1:])
                        for symbolic in (False, True):
                            x = [f"D{n}" for n in range(rank)] if symbolic else d
                            y = x[:b] + [f"G{n}" for n in range(len(grid))] + [k] if symbolic else i
                            expected = y[:-1] + x[b+k:]
                            mapping = dict(zip(x+y, d+i))
                            node = helper.make_node("GatherND", ["x", "i"], ["o"],
                                                    **({} if attr is None else {"batch_dims": attr}))
                            graph = helper.make_graph([node], "g", [helper.make_tensor_value_info("x", T.FLOAT, x),
                                helper.make_tensor_value_info("i", T.INT64, y)], [helper.make_tensor_value_info("o", T.FLOAT, None)])
                            model = helper.make_model(graph, ir_version=8, opset_imports=[helper.make_opsetid("", opset)])
                            cpu = ort.InferenceSession(model.SerializeToString(), opts, providers=["CPUExecutionProvider"])
                            output = cpu.run(None, {"x": data, "i": ids})[0]
                            np.testing.assert_array_equal(output, ref, strict=True)
                            assert [mapping[v] for v in expected] == list(output.shape)
                            predictions = []
                            try:
                                for func in [original, _infer_GatherND]:
                                    SSI._infer_GatherND = func
                                    result = SSI.infer_shapes(onnx.load_from_string(model.SerializeToString()))
                                    predictions.append(dims(result.graph.output[0]))
                            finally:
                                SSI._infer_GatherND = original
                            baseline, head = predictions
                            assert head == expected and len(baseline) - len(head) == b
                            assert (baseline == expected) == (b == 0)
                            yield dict(opset=opset, batch_dims=attr, k=k, grid=grid, symbolic=symbolic, data=x, indices=y,
                                       expected=expected, base=baseline, head=head, cpu=list(output.shape), numpy_equal=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Require assertions")
    rows = list(run())
    groups = {}
    for row in rows:
        key = str(row["batch_dims"])
        counts = groups.setdefault(key, [0,0,0])
        counts[0] += 1
        counts[1] += row["base"] == row["expected"]
        counts[2] += row["head"] == row["expected"]
    report = dict(python=platform.python_version(), os=platform.system(), onnx=onnx.__version__, ort=ort.__version__,
                  numpy=np.__version__, sympy=sympy.__version__, total=len(rows), cases_basepass_headpass=groups)
    print(json.dumps(report, indent=2))
    (PR / "results.json").write_text(json.dumps(dict(report=report, rows=rows), indent=1), encoding="utf8")
