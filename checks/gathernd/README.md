# GatherND symbolic shape replay

Independent check of [microsoft/onnxruntime#34820](https://github.com/microsoft/onnxruntime/pull/34820), 2026-12-24. AI assistance from OpenAI Codex was used to design, run and summarize the experiment. All inputs are synthetic.

## Results on Windows and Linux

All 600 records matched across Windows and Linux on CPython 3.12.4. Each environment ran the CPU models and compared the results with NumPy. The table counts each model once. The [cross-platform check](../platforms.json) records a shared digest of the rows.

| batch_dims | Models | Base exact shape | Candidate exact shape |
|---|---:|---:|---:|
| omitted | 180 | 180 | 180 |
| 0 | 180 | 180 | 180 |
| 1 | 120 | 0 | 120 |
| 2 | 72 | 0 | 72 |
| 3 | 36 | 0 | 36 |
| 4 | 12 | 0 | 12 |
| Total | 600 | 360 | 600 |

Every positive-batch baseline rank exceeded the CPU output rank by exactly the batch count. Among these 240 cases, 80 had no extra index grid, 120 indexed the entire non-batch suffix, and 60 retained symbolic data dimensions. These groups overlap. The 600 rows include 300 concrete and 300 symbolic declarations over the same concrete inputs. They cover two opsets and two ways to specify the default, so they do not represent 600 distinct input arrays.

One example at opset 13 uses data [D0,D1,D2,D3,D4], indices [D0,D1,D2,D3,1], batch_dims=4. The base produced [D0,D1,D2,D3,D1,D2,D3,D4], the candidate produced [D0,D1,D2,D3], and CPU returned [2,3,4,2].

## Reproduce

Python 3.12.4 was used. The stored Windows matrix can be verified offline with only the standard library.

~~~sh
python -I -B verify.py
~~~

Use an isolated environment for model execution. With the dependencies installed, all remaining steps work offline. To provision from local wheels, add --no-index --find-links PATH_TO_WHEELS to the installation command.

~~~sh
python -m pip install --only-binary=:all: -r requirements.txt
python -I -B -X utf8 gather.py
python -I -B verify.py
~~~

The runner writes onnxruntime-34820/results.json and leaves windows.json unchanged. The verifier checks all matrix coordinates and expected shapes and compares the replay rows with the saved evidence. The saved evidence includes output shapes and a boolean for each NumPy comparison. Run the model replay to check actual tensor values. Two Windows executions produced identical files.

## Scope

For each opset 12 and 13, data rank r=1..5, omitted or explicit batch count b=0..r−1, index width k=1..r−b, and grid [], [5] or [5,2], run concrete and symbolic declarations. Batch prefixes agree. Axis lengths repeat 2,3,4. GatherND output shapes are unspecified in the input model. The expected symbolic shape is indices[:-1] + data[b+k:]. Each prediction is checked against that shape and its substitution into concrete dimensions. Each model runs once on the released ORT 1.32.0 CPU provider. Direct NumPy indexing independently checks output shape, dtype and every value. CPU kernels are unchanged by the PR.

The Python symbolic inference driver is from the installed wheel. Only _infer_GatherND is substituted. The runner verifies SHA-256 of each snapshot and Python syntax-tree equivalence of the respective method, get_attribute, is_literal and _get_shape before inference. The snapshots are parsed as data and never imported. The test does not build either commit or cover invalid models, unknown index widths, accelerators or the entire upstream suite.

## Sources

The two text snapshots contain onnxruntime/python/tools/symbolic_shape_infer.py as published by Microsoft. The candidate method in gather.py is adapted from the same source. See ONNXRUNTIME-LICENSE for the MIT terms.

- [Base 974b114](https://github.com/microsoft/onnxruntime/blob/974b1145c1af2e551865b4d2bd71e6ff36edcd7e/onnxruntime/python/tools/symbolic_shape_infer.py)
- [Head d224863](https://github.com/microsoft/onnxruntime/blob/d2248639dff1f12ab875fb76f7ee858500eaa8ab/onnxruntime/python/tools/symbolic_shape_infer.py)
