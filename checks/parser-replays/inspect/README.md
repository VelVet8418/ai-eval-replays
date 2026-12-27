# Do the OCRBench scores survive a real Inspect AI run?

**Yes for this fixed grid.** The registered scorer produced exactly the [earlier 1,440 decisions](../#kimi-vendor-verifier-ocrbench) on each revision. The two versions disagreed on 735 rows. A separate run through the task and saved log confirmed all 144 selected grades per revision, including 58 that lost credit. These are constructed inputs, so the proportions say nothing about a model's accuracy.

The fix and five tests are [cdzdd’s work in Kimi Vendor Verifier #48](https://github.com/MoonshotAI/Kimi-Vendor-Verifier/pull/48). This follow-up runs them on [2839935](https://github.com/MoonshotAI/Kimi-Vendor-Verifier/tree/28399351e21dfb5ed94d509c7fb1874b1fea7d20) and [cd55f9f](https://github.com/cdzdd/Kimi-Vendor-Verifier/tree/cd55f9f0a2dfaa9963c2e13b66f694e64ab9d20c). Windows and Linux produced the same ordered records. All counts below are per revision per host.

| Measurement | [Base](base.json) | [Proposal](head.json) |
|---|---:|---:|
| Author's test cases passed | 0 / 5 | 5 / 5 |
| Correct marks from the registered scorer | 847 / 1,440 | 112 / 1,440 |
| Correct marks read back from the Inspect log | 98 / 144 | 40 / 144 |

## What ran

[The probe](probe.py) imports the full upstream module and its unchanged utility module with their decorators. It creates an 8 × 8 solid-color image in memory. Each record passes through `record_to_sample`, JPEG conversion and the actual `Sample`, `Target`, `TaskState`, `ModelOutput` and `Score` types. On one branch, the probe removes the `answers` metadata field after conversion to exercise fallback to the serialized target. Normal records keep this field.

For the **144-row subset**, the upstream task, solver wrapper, Inspect AI generation step, registered scorer, metrics, log writer and log reader all ran. The two substitutions were an in-memory dataset in place of the Hugging Face read and a fixed Inspect `mockllm` response selected by sample ID. No real image model, provider, downloaded OCR dataset or leaderboard run was involved. The temporary `.eval` file was read back, checked and discarded. The saved JSON retains IDs, grades and the aggregate. No model was asked to read the image.

The subset takes six reference and prediction pairs across two categories, six alias layouts and two input paths. Each method sees the same IDs. **52** changed grades involved empty or blank aliases and **6** involved a scalar metadata string. Another 40 received credit on both versions and 46 on neither. The subset is already in the direct grid. Adding 144 to 1,440 would double-count these rows.

## What the fallback cannot distinguish

A separate 48 calls per revision tried twelve extra pairs in both categories through both paths. Text that looks like a list has two possible meanings. The scorer still uses substring matching, so `42` can match `1420`.

| Scalar with punctuation | Prediction | Proposed metadata path | Proposed target-only path |
|---|---|---|---|
| `[]` | `[]` | Correct | Incorrect |
| `['red']` | `red` | Incorrect | Correct |

The metadata path keeps the literal string. On fallback, the same serialized text can parse as a list. These cases illustrate a representation ambiguity outside the prompt examples. They do not establish that such rows occur in the benchmark.

## Reproduce

Use only the standard library for the stored comparisons. The [verifier](verify.py) checks the parent study and reconstructs the 144 IDs from the input grid, then checks every recorded grade, both aggregates and the extra controls. [Negative tests](test_offline.py) alter 710 decoded observations.

~~~sh
python -I -B -S -X utf8 verify.py
python -I -B -S -X utf8 test_offline.py
~~~

For a source run, use a clean Python 3.12.4 environment separate from the parent study. The [dependency list](requirements.txt) is the subset needed by Inspect AI 0.3.158, Pillow 12.1.0 and pytest 9.1.1 from the [upstream lock](https://github.com/MoonshotAI/Kimi-Vendor-Verifier/blob/28399351e21dfb5ed94d509c7fb1874b1fea7d20/uv.lock). Both recorded installations used wheel digests from that lock. The helper checks installed versions, source blob IDs and the saved outputs. Review upstream code before executing it.

~~~sh
python -m pip install --only-binary=:all: -r requirements.txt
python -I -B -X utf8 rerun.py --fetch
~~~

Alternatively supply `--sources DIRECTORY` with `base/` and `head/` under it. The required files are the two `ocr_bench.py` files, the base `uv.lock`, `utils.py` and `pyproject.toml`, and the head test file in [inputs.json](inputs.json). The optional `--site DIRECTORY` points to a trusted package directory. The setup excludes unrelated pytest plugins and project conftests. The first Windows attempt blocked the socket pair used by the event loop. The final run permits loopback and raises on external Python connection attempts. The recorded runs saw no such attempts. This diagnostic runs inside Python and provides no process isolation.

## 中文摘要

在锁定版本的 Inspect AI 中，cdzdd 的五项测试由全失败变为全通过。原评分器的 1,440 个判定和[先前轻量复验](../#中文摘要)逐项吻合。另选其中 144 行走完整任务和日志回读，52 行因空白别名改判，6 行因单个字符串按字符匹配改判，86 行不变。两台机器的同一份输入只计一次。

图片、数据集和回答均在本地构造。额外 48 次调用还发现，像 `[]` 的字面文本会在目标回退路径中被解释为空列表。这是输入表示的差异，未验证它在真实数据集中的发生率。

[Host fingerprints](hosts.json) · [Parent study](../) · [Source notes](../../../NOTICE.md)

Independent verification with OpenAI Codex, 27 December 2026.
