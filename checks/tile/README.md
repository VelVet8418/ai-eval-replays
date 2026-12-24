# TileKernels · match per-test latency warnings to the recorded result

At [370fc7f](https://github.com/deepseek-ai/TileKernels/blob/370fc7fcc09a6f7ea04679ee65c9a9f3b50f4a18/tile_kernels/testing/pytest/benchmark.py#L726-L782), the benchmark fixture stores latency rounded to two decimals but computes a warning using the original float. The [regression detector](https://github.com/deepseek-ai/TileKernels/blob/370fc7fcc09a6f7ea04679ee65c9a9f3b50f4a18/tile_kernels/testing/pytest/benchmark.py#L266-L304) uses the stored latency. With one matched result, default thresholds and an otherwise passing session in regression mode, these decisions can disagree in both directions.

| Baseline µs | Raw µs | Recorded µs | Original warning | Proposed warning | Session exit before and after |
|---:|---:|---:|---|---|---:|
| 20 | 21.004 | 21.00 | yes | no | 0 |
| 15 | 15.799 | 15.80 | no | yes | 1 |
| 20 | 21.000 | 21.00 | no | no | 0 |
| 20 | 21.010 | 21.01 | yes | yes | 1 |

The [candidate](warning.patch) uses the recorded latency in the warning calculation and its message. It preserves both thresholds, the strict relative comparison, the inclusive minimum delta and the stored record. This chooses consistency with the session outcome and existing JSONL precision. It leaves the rounding policy itself unchanged.

## Offline CPU comparison

For each integer baseline from 1 to 64 microseconds we sampled the larger of the two threshold increases, plus offsets from −0.010 to +0.010 µs in steps of 0.001 µs. Each row below represents 64 × 21 controlled points.

| Relative threshold / minimum increase | Warnings with exit 0 before | No warning with exit 1 before | Disagreements after | Identical recorded latency and exit |
|---|---:|---:|---:|---:|
| 5% / 0.8 µs | 252 | 36 | 0 | 1,344 / 1,344 |
| 10% / 0.5 µs | 274 | 20 | 0 | 1,344 / 1,344 |

The range concentrates on threshold effects. These are synthetic latencies. The counts cannot estimate the incidence of disagreements in real benchmarks.

Save [the original module](https://raw.githubusercontent.com/deepseek-ai/TileKernels/370fc7fcc09a6f7ea04679ee65c9a9f3b50f4a18/tile_kernels/testing/pytest/benchmark.py) as `base.py` next to this README in a disposable working directory. Use Git and CPython 3.12. Run from the same directory.

```sh
mkdir -p tile_kernels/testing/pytest
cp base.py tile_kernels/testing/pytest/benchmark.py
git apply --check warning.patch
git apply warning.patch
python -I -B -S replay.py base.py tile_kernels/testing/pytest/benchmark.py --check
```

The [checker](replay.py) validates both SHA-256 hashes after normalizing CRLF and selects the reviewed functions via Python's syntax tree. It calls the recorder, detector and session-finish hook with an in-memory baseline, a stand-in config, no refresh and no output file. The fixture decorator is stripped. It compares all aggregates and four examples with [the Windows result](windows.json). The checker does not load TileLang, run GPU kernels, write JSONL or launch a pytest process.

## Full benchmark plugin with real pytest sessions

Windows and Linux gave identical results for the grid above and for 66 additional pytest subprocesses per host. The [recorded sessions](sessions.json) use eight timing scenarios, four failure modes and both revisions. The last two processes run the four proposed regression tests before and after the change. They went from two failures and two passes to four passes on each host.

In the 32 paired CLI scenarios the original warning disagreed with the terminal regression classification eight times. The change removed all eight differences. The JSONL records, terminal classifications and exit codes were identical across revisions. Modes such as `none` deliberately allow a classified regression to exit successfully. An absent baseline checks the separate missing-data modes.

The [driver](sessions.py) loads the complete benchmark plugin, its common helper and the parameter formatting module. It uses real pytest fixtures, temporary baseline shards, JSONL files and exit statuses. It creates empty package initializers, disables automatic plugin loading and supplies two stand-ins for accelerator imports. Both stop if called. The repository's other plugins, root conftest and GPU execution are outside this check.

Use Python 3.12.4, Git and pytest 9.1.1. From this folder save the following three upstream files in a separate `inputs` directory using the displayed names.

- [tile_kernels_testing_pytest_benchmark.py.txt](https://raw.githubusercontent.com/deepseek-ai/TileKernels/370fc7fcc09a6f7ea04679ee65c9a9f3b50f4a18/tile_kernels/testing/pytest/benchmark.py)
- [tile_kernels_testing_pytest_common.py.txt](https://raw.githubusercontent.com/deepseek-ai/TileKernels/370fc7fcc09a6f7ea04679ee65c9a9f3b50f4a18/tile_kernels/testing/pytest/common.py)
- [tile_kernels_testing_bench.py.txt](https://raw.githubusercontent.com/deepseek-ai/TileKernels/370fc7fcc09a6f7ea04679ee65c9a9f3b50f4a18/tile_kernels/testing/bench.py)

```sh
python -I -B -X utf8 sessions.py inputs . --check
```

For the [standard library recount](verify.py) of the recorded results, run `python -I -B -S verify.py`. The recount uses no network, upstream source or third-party dependencies.

## Regression tests

[Four proposed tests](tests.patch) compare captured warnings with the existing detector. On Windows, pytest 9.1.1 using an isolated module made from the same reviewed functions and a real pytest fixture decorator gave two failures and two passes on the base, then four passes after the patch. Ruff 0.15.16 passed lint and format checks on both changed files using the upstream configuration. This was a targeted fixture check. An installed TileKernels development environment can run the proposed tests with the full plugin in a disposable checkout.

```sh
git apply /path/to/tests.patch
python -m pytest -q tests/testing/test_benchmark_warning.py
git apply /path/to/warning.patch
python -m pytest -q tests/testing/test_benchmark_warning.py
```

Original source © 2026 DeepSeek, [MIT license](TILEKERNELS-LICENSE). The local changes and replay were prepared with OpenAI Codex. This package records a candidate fix and makes no claim of upstream acceptance.
