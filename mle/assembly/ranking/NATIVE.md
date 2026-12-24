# Checking pairwise ranks with the upstream seed builders

The two pinned MLE-Bench revisions produced identical integer score totals on Windows and Linux. Every joint frequency, rank category and report reversal agreed with the [exact calculation](README.md). In the report experiment the eight strict reversals occur only when the two groups can use different file orders. They compare **two treatments of missing rows**. Switching revisions did not reverse a comparison.

[Native script](native_rank.py) · [Linux receipt](linux.json) · [Windows receipt](windows.json) · [Expected distributions](result.json)

## What actually ran

Each host evaluated **531,441** three-file, four-task matrices. For each matrix, both pinned versions of `build_complete_seeds` ran twice with padding enabled. One call received only observations. The other received a zero report at every missing file position. This gives **2,125,764 builder calls per host**. The all-absent occurrence input raises the expected exception. Each call requests up to three positions at once. For every available prefix, the runner calls `select_seeds` and accumulates the gold indicator. A prefix enters the comparison only when both treatments supply it.

The runner records the joint frequency of the two totals after verifying agreement between revisions for each matrix. It orders the bins by occurrence total, compares each block against lower blocks and counts strictly larger file totals among those earlier blocks. Doubling this inversion count includes both pair orientations. Inside any bin of size *n*, there are *n × (n − 1)* ordered ties after removing self-pairs. Summing over joint bins gives ties under both rules. Subtracting those from the two marginal tie counts gives split and newly created ties. The remainder after ties and inversions is the unchanged strict order. This checks the 15, 35 and 13 joint bins without iterating over all pairs of matrices.

With the existing verified projections of 21 reports, each host also made **168** builder calls (7 groups × 6 file assignments × 2 treatments × 2 revisions). The runner used the upstream `calculate_metrics_for_a_seed` on selected seeds. It recovered each success count from the percentage, requiring distance from an integer below 1e-9. Both versions matched on 1,764 totals each (7 groups × 6 assignments × 2 treatments × 3 prefixes × 7 metrics). A separate table of score-difference signs checked all five outcomes and every flip witness in the [saved result](result.json). The 18,963 comparison positions include overlapping path, shared and independent assignments, across all three prefixes. They reuse the same reports.

This check uses the two seed builders, selection functions and metric functions directly. It does not rerun experiment discovery, model inference or the bootstrap. The [earlier entry-point replay](../NATIVE.md) covers the aggregation CLI separately.

## Reproduce

Keep this directory inside the repository. Follow the [parent instructions](../NATIVE.md) for the exact two aggregation scripts and Python dependencies. From this directory supply local paths. Both source hashes are verified before execution. The first command runs the full synthetic experiment. The second adds the report replay from a previously verified local projection.

~~~sh
python -B -X utf8 native_rank.py /path/to/base.py /path/to/head.py --workers 4
python -B -X utf8 native_rank.py /path/to/base.py /path/to/head.py --workers 4 --projection /path/to/projection.json
~~~

The projection format is documented in the [parent instructions](../NATIVE.md). The input reader checks the split, each projection digest and within-group path order against the [manifest](../../inputs.json). No projection is bundled. Without the original projection, [verify.py](verify.py) can still reproduce all report comparisons from the published [anonymous histograms](../patterns.csv) with the standard library. The native commands do not fetch, install or write data. The script prints a receipt after comparison. The `expected_sha256` field hashes the expected JSON bytes with CRLF normalized to LF.

## Recorded runs

| Host | Workers | Startup (s) | Grid (s) | Total (s) |
|---|---:|---:|---:|---:|
| Linux | 14 | 1.724 | 2.066 | 3.940 |
| Windows | 6 | 6.132 | 24.068 | 30.538 |

Both used CPython 3.12.4, NumPy 2.5.5 and SciPy 1.18.1 with BLAS and OpenMP thread counts set to one. Startup includes loading the pinned modules. Grid time includes worker creation, traversal and ranking checks. Total includes the report pass. Linux used fork and Windows used spawn. A Linux wrapper separately recorded 30.210 CPU seconds across the process tree. Worker counts, environments and hardware differ. These observations cannot isolate an operating system effect or estimate a speedup.

## 中文摘要

两端各对 531,441 个合成矩阵执行两种缺失处理和两版原生种子构建，共 2,125,764 次调用。每个矩阵只构建至多三轮，再按可用长度逐一取前缀。严格翻转由逆序计数求得，平局由边际与联合频数核对。另用 21 份既有报告投影重放 168 次构建，复核两版各 1,764 个总数及 8 个翻转实例。报告投影未随包提供，公开直方图足以离线核对排名统计。OpenAI Codex 协助编写独立复验代码和说明。
