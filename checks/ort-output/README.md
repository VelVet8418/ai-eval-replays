# Does output padding always add bias-only values?

An independent CPU check of [pyrelontech’s ONNX Runtime report #35042](https://github.com/microsoft/onnxruntime/issues/35042). The original example has ordinary padding zero. A one-parameter variation exposes a useful second test.

[Try the 204 models offline](index.html) · [Independent result on the issue](https://github.com/microsoft/onnxruntime/issues/35042#issuecomment-8147137882)

## Minimal comparison

Use one input channel, five ones, three unit weights and no bias. Keep stride 1 and dilation 2. An output position receives an input contribution when `y = i × stride + j × dilation − padding` for an input index `i` and kernel index `j` in range.

| Symmetric padding | Output padding | Reference vector | ORT 1.32.0 CPU on both hosts |
|---:|---:|---|---|
| 0 | 0 | `1 1 2 2 3 2 2 1 1` | Exact |
| 0 | 1 | `1 1 2 2 3 2 2 1 1 0` | Shape error |
| 1 | 0 | `1 2 2 3 2 2 1` | Exact |
| 1 | 1 | `1 2 2 3 2 2 1 1` | Shape error |

In row four, the last input and last kernel entry reach zero-based position `4 × 1 + 2 × 2 − 1 = 7`. The eighth value is 1. In row two, the last possible contribution is at index 8 and index 9 receives none. The final display position can therefore carry signal in the presence of ordinary padding.

## Scope and evidence

The Cartesian product uses strides 1–3, dilations 1–4, symmetric padding 0–2, and each integer output padding from 0 through `max(stride, dilation) − 1`. Inputs and kernels are all ones without bias or `[1,2,3,4,5]` and `[1,2,3]` with bias 7. All 204 models are single-node, one-dimensional, single-channel, batch 1, float32, ONNX opset 18, IR 9. No automatic padding or explicit output shape is used.

- The Windows builder generated graphs with ONNX 1.24.0 and checked each with `full_check=True`. PyTorch 2.6.0+cpu agreed exactly with the explicit sum in every case. The graphs were built with ONNX helpers, independently of the PyTorch call.
- Windows and Linux ran the same bytes with ONNX Runtime 1.32.0 CPU and CPython 3.12.4. NumPy versions were 2.5.5 and 1.26.4 respectively. Each run produced 144 exact matches with output padding below stride and 60 `InvalidArgument` shape rejections with output padding at least stride and below dilation.
- Of the 60 rejected cases, each of the 20 with ordinary padding 1 and each of the 20 with ordinary padding 2 has at least one new output position beyond the bias value. None of the 20 with zero ordinary padding does. Compare each reference with its matching zero-output-padding reference. These are constructed counts, with no inference about production frequency.
- Both runs were repeated with byte-identical graph and result files. PyTorch was used only on Windows. No GPU, older ONNX Runtime, training, exported application or patched runtime was tested. Results cover this grid only. This package ships no third-party wheels.

The stored rows use `[stride, dilation, symmetric padding, profile, output padding]` as their key. [models.json](models.json) contains serialized graphs, SHA-256 and the reference outputs, with host results in [windows.json](windows.json) and [linux.json](linux.json).

## Run from this directory

Python 3.11+ alone can check the stored data with a second, output-indexed sum. The negative check alters one field at a time in 1,020 copies.

```sh
python -I -B -S -X utf8 verify.py
python -I -B -S -X utf8 test_records.py
```

For a fresh runtime pass use a separate Python environment with NumPy and ONNX Runtime. Use a temporary output name. No download is made by these commands. The script reports matching outputs and the specific shape rejection. A newer runtime may accept more graphs.

```sh
python -I -B -X utf8 cpu.py --infile models.json --out fresh.json
```

Regenerating the graphs also needs ONNX and CPU PyTorch. Dependencies can be installed in the chosen environment or supplied via `--deps DIR`.

```sh
python -I -B -X utf8 fixture.py --out rebuilt.json
python -I -B -X utf8 cpu.py --infile rebuilt.json --out fresh-rebuilt.json
```

[ONNX operator definition](https://onnx.ai/onnx/operators/onnx__ConvTranspose.html) · [PyTorch ConvTranspose1d](https://docs.pytorch.org/docs/stable/generated/torch.nn.ConvTranspose1d.html)

## 中文摘要

pyrelontech 的例子把普通填充设为 0，新出现的位置确实为零。只将普通填充改为 1，末尾位置就能收到最后一个输入与最后一个卷积核权重的贡献。两端的 ONNX Runtime 1.32.0 CPU 都对这两种带额外输出位置的情况报形状错误。表中的向量来自直接求和，并在 Windows 逐项与 PyTorch 对过。记录核对不会调用模型或连接网络。OpenAI Codex 参与复验与整理。
