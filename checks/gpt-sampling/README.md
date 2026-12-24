# AIME and GPQA sample budgets across two gpt-oss changes

In a six-row fixture, the order in which two proposed changes land affects what an explicit zero does. Applying [#295](https://github.com/openai/gpt-oss/pull/295) alone makes the ordinary CLI send **zero** prompts to a fake sampler for `--examples 0`. Adding [#293](https://github.com/openai/gpt-oss/pull/293) restores **48** calls per evaluator for that option. For a two-row smoke test, the combined code uses `--examples 2`.

Both changes are by sylvesterkaczmarek. [TheOutlandsDev's earlier replay](https://github.com/openai/gpt-oss/issues/298#issuecomment-7775735113) already established the CLI/direct distinction and 48 scheduled rows with earlier revisions. [The author confirmed the intended behavior](https://github.com/openai/gpt-oss/issues/298#issuecomment-7810116096). This independent check adds the two intermediate configurations, counts calls through the evaluator loop, and isolates the effect of compiling out assertions. No new upstream fix is claimed.

## Full CLI routing with fake samplers

[96 additional routes](routes.csv) run the complete pinned `main()` function with one task at a time, one worker and the default two models × three reasoning efforts. This extends the earlier #298 discussion from selected rows to actual fake calls. It does not establish a new reporting bug. Under the combined code, these counts apply to a single invocation with the six-row fixture.

| Combined CLI options | AIME25 calls across six configurations | GPQA calls across six configurations |
|---|---:|---:|
| Count omitted | 288 | 288 |
| `--examples 0` | 288 | 288 |
| `--examples 2` | 12 | 12 |
| `--debug` | 30 | 6 |
| `--debug --examples 0` | 30 | 30 |
| `--debug --examples 2` | 12 | 12 |

Under optimization level one, `--examples 2` on the base yields **96** calls per task across these defaults, versus **12** with #293. A regression test could count each sampler's calls, including the unused grader, to catch both accidental repeats and model fan-out. The CLI exposes no repeat-count flag in these snapshots. The direct-constructor checks below cover explicit and default repeats.

These 96 routes recorded 9,336 fake calls per host and four repeat assertions. The two hosts agreed after LF normalization. SHA-256 was `d170b42e4a2f8a165c9cd266812dff156d11491c2131321012257705a87579a4`. The route runner supplies fake sampler constructors and an in-memory file interface. The reports column counts returned summary entries. Scoring, templates and result aggregation are stubs.

## Ordinary execution

Each cell shows fake calls per evaluator for both AIME25 and GPQA. The six rows below represent 12 task/input cases per profile. Direct calls here set `n_repeats=1`.

| Entry | Count | Base | #293 only | #295 only | Pair |
|---|---:|---:|---:|---:|---:|
| CLI | omitted | 48 | 48 | 48 | 48 |
| CLI | 0 | 48 | 48 | 0 | 48 |
| CLI | 2 | assertion | 2 | assertion | 2 |
| Direct | omitted | 6 | 6 | 6 | 6 |
| Direct | 0 | 6 | 6 | 0 | 0 |
| Direct | 2 | 2 | 2 | 2 | 2 |

The pair also rejects negative non-debug counts before either dataset reader runs. An oversized request of seven still reaches the reader and fails in selection. GPQA debug mode without a count uses one designated row. With an explicit zero the pair instead selects five rows.

## Assertion sensitivity

Compiling the pinned excerpts with `optimize=1` removes the constructor assertion. For ordinary CLI `--examples 2`, base and #295 alone then make 16 calls each. #293 alone and the pair make two. When calling constructors directly with `num_examples=2` and leaving repeats at their defaults, all four configurations raise an assertion at optimization level zero. At level one, AIME makes 8 calls and GPQA makes 16. Explicitly setting one repeat gives two calls at either level. A focused regression could compare these counts under both compiler settings before changing any constructor policy.

## Reproduce

From the repository root, check the recorded CSVs offline with `python -I -S -B checks/gpt-sampling/verify.py`. This standalone checker derives expected fields from the sample rules, checks both digests and challenges each table with an altered call count, a missing row and a duplicate replacing another row. It makes no downloads. The two tables overlap in inputs and answer different questions.

For a fresh replay, use CPython 3.12.4 and its standard library. Run from this directory in PowerShell or a POSIX shell. If the nine public files named in [sources.json](sources.json) are already in `inputs`, run the following offline command.

```sh
python -I -B -S -X utf8 rerun.py inputs
```

If you need the inputs, use `python -I -B -S -X utf8 rerun.py inputs --fetch` instead. It downloads only missing files at the pinned commits, checks their SHA-256 values and runs both scripts. Existing files are never overwritten. The [runner](rerun.py) compares captured bytes after normalizing CRLF to LF, then checks the recorded counts and negative controls. A line-ending difference alone no longer causes a false mismatch on Windows.

Linux and Windows produced identical [CSV](results.csv) after LF normalization. SHA-256 was `17744f06985a9e560399138bdac66b414b7df83d4376f46484641ec1ae145aff`. For the single-configuration table, each platform ran 4 profiles × 2 compiler levels × 2 tasks × 4 entry modes × 6 counts = 384 cases with 3,400 fake calls. There were 240 completed evaluations, 42 assertion errors and 102 value errors. Exceptions are recorded outcomes. Blank input means omitted or None. Blank selected means construction failed. Reads count calls to in-memory readers.

## Scope and provenance

The common base is [2770201](https://github.com/openai/gpt-oss/commit/277020131d524f06bed5f66b694a92ed7f6e5224). [448aa30](https://github.com/openai/gpt-oss/commit/448aa30d0485c52fbab429e7740f1c6b9fe49a44) supplies the CLI and helpers. [d3dfa8a](https://github.com/openai/gpt-oss/commit/d3dfa8a936d81d096fd8f0c625621fc6078ed155) supplies the evaluators and mapper. The pair is a local composition of disjoint files. No merged revision is implied.

The single-configuration harness checks hashes before compiling selected syntax trees. It uses upstream argument definitions, the nested evaluation factory, evaluator classes, formatting helpers and progress mapper. It skips module initialization, model setup and CLI report writing. Six synthetic rows per task replace remote data. A fake sampler, simplified GPQA extraction, HTML stubs and a result counter isolate sampling from grading. Each case uses one model configuration and one worker. Compiler settings apply only to the extracted code. The measurements cover call budgets only. No API, dataset service, GPU or inference model was used in the replay.

This independent report and harness were prepared with AI assistance.

## 中文摘要

在本目录内运行 `python -I -B -S -X utf8 verify.py` 即可离线检查。若已备好九份源码，可用 `python -I -B -S -X utf8 rerun.py inputs` 重跑两条路径，缺少源码时可显式加 `--fetch`。Windows 与 Linux 共用相同命令，核对前统一换行。

[已有讨论 #298](https://github.com/openai/gpt-oss/issues/298#issuecomment-7775735113) 已验证命令行传 0 会选出 48 行，直接构造器传 0 会得到空集。两份修复均出自 sylvesterkaczmarek。本次增量是拆分两份改动的影响，测量优化级别和默认模型组合对模拟调用量的影响。

每个任务用 6 行合成数据。仅用 #295，普通命令行传 0 时每配置调用 0 次。叠加 #293 后回到 48 次。完整 `main()` 默认遍历两种模型和三档推理强度，因此每任务共 288 次。组合版本的 GPQA 单独传 `--debug` 共调用 6 次，再加 `--examples 0` 则是 30 次。优化级别为 1 时，基线传 `--examples 2` 共调用 96 次，加入 #293 后为 12 次。

Linux 和 Windows 各复验 384 组单配置用例及 96 组完整入口用例，两张表均跨平台一致。表中包含预期异常。仅读取固定版本的公开代码，用内存数据和模拟采样器计数，不衡量模型能力、吞吐、费用或真实 API 行为。两份改动的叠加是本地实验。报告与程序由 AI 辅助完成。
