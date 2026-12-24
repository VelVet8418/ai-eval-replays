# Which strings count as numeric chart answers?

**Update.** The [author's revision](revision/) sends all 540 malformed pairs below to the fallback branch on both CPU hosts. The older results below describe `c354254`. The updated study covers 842 distinct inputs and both valid and malformed separators.

[GLM-V #299](https://github.com/zai-org/GLM-V/pull/299) restores numeric comparisons for string inputs in ChartVerifier. A second effect is easy to miss. Python's Decimal constructor removes underscores before parsing, including repeated ones. At [c354254](https://github.com/zai-org/GLM-V/blob/c354254d02d579fda6a8d047d97bfab06c51e93c/glmv_reward/src/glmv_reward/verifiers/chart_verifier.py#L77-L118), `1__0` receives full credit against `10`.

For each integer from 10 through 99, we tried a leading underscore, a trailing underscore and two consecutive underscores between digits. We swapped prediction and reference for each pair. All **540** cases reached the fallback on the base revision and scored **1.0** directly on the earlier revision. These synthetic examples say nothing about prevalence in chart datasets.

## Ten controls

Each row uses a null question unless indicated. Tolerance was set explicitly to 0.025. The fallback is a local marker recording the branch taken. Actual model scores are unknown.

| Prediction | Reference | Base | PR |
|---|---|---|---|
| 10 | 10 | 1 | 1 |
| 10.0 | 10 | fallback | 1 |
| 98 | 100 | fallback | 1 |
| 97 | 100 | fallback | 0 |
| 2023 (question supplied) | 2024 | fallback | 0 |
| 2023 | 2024 | fallback | 1 |
| 1_000 | 1000 | fallback | 1 |
| 2+8 | 10 | fallback | fallback |
| group_10 | 10 | fallback | fallback |
| NaN | 10 | fallback | fallback |

## Reproduce

Use a Python environment with `sympy==1.13.1`. Download the original [base module](https://raw.githubusercontent.com/zai-org/GLM-V/e584620b056a03545f3038cb7e7f8d83fc67fc14/glmv_reward/src/glmv_reward/verifiers/chart_verifier.py) and [PR module](https://raw.githubusercontent.com/zai-org/GLM-V/c354254d02d579fda6a8d047d97bfab06c51e93c/glmv_reward/src/glmv_reward/verifiers/chart_verifier.py) without changing bytes. From this folder, supply their paths in that order.

```sh
python -I -B verify.py chart-base.py chart-pr.py --check
```

The [script](verify.py) verifies both SHA-256 hashes, extracts the reviewed judge methods and compares the aggregate counts against [result.json](result.json). No upstream package initialization, chart extraction, credentials or network calls are required. The source files belong to GLM-V contributors and are available under the [Apache License 2.0](https://github.com/zai-org/GLM-V/blob/e584620b056a03545f3038cb7e7f8d83fc67fc14/LICENSE). Upstream files are excluded. This independent replay and documentation were prepared with OpenAI Codex.
