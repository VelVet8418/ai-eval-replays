# Cross-check the two aggregation entry points

The [recorded result](native_result.json) covers **504 calls** to the two upstream `main()` functions. The 8,064 existing numeric outputs matched between revisions. All 8,820 percentage fields checked against a separate calculation also matched, including the proposed competition standard error.

The tests vary report order and the handling of missing rows. They bypass the experiment index, invoke no agents and make no claim about a leaderboard position.

## Run the replay

Use Python with NumPy and SciPy. The Windows test used CPython 3.12.4, NumPy 2.5.5 and SciPy 1.18.1. Save the original aggregation script bytes from the [base revision](https://raw.githubusercontent.com/openai/mle-bench/3f3a50b15ed3a7362562dd3153bae373dde8f4d5/experiments/aggregate_grading_reports.py) and [PR revision](https://raw.githubusercontent.com/openai/mle-bench/8d3d3a013f98d4d407fa8773fd29a737d2010786/experiments/aggregate_grading_reports.py) as `base.py` and `head.py`. Preserve LF endings. Review both files before executing them. The runner verifies both SHA-256 digests against [the pins](native_grid.py) before loading either script.

From this directory, fetch the public inputs and compare the aggregate output with the recorded JSON.

```sh
python -I -B native_reports.py base.py head.py --official --check
```

The [input reader](../inputs.py) checks the split, file and pointer hashes, projected rows and file ordering against the [manifest](../inputs.json). The online run depends on the GitHub API and public Git LFS downloads.

If the public GitHub tree API is rate-limited, use a local MLE-Bench Git repository containing the base commit, its tree and split file. The reader uses Git to locate the original LFS pointers. It still downloads the 21 public report objects over HTTPS. A directory of downloaded LFS objects alone is insufficient.

To prepare a temporary copy without checking out the dataset, use a fresh directory named `mle-bench`. Skip the first three commands if you have a suitable copy. Git may download the split file on first access.

```sh
git init mle-bench
git -C mle-bench remote add origin https://github.com/openai/mle-bench.git
git -C mle-bench fetch --depth=1 --no-tags --filter=blob:none origin 3f3a50b15ed3a7362562dd3153bae373dde8f4d5
python -I -B native_reports.py base.py head.py --repo mle-bench --check
```

For a fully offline replay, supply an existing verified projection.

```sh
python -I -B native_reports.py base.py head.py --projection projection.json --check
```

The local projection is optional and is not bundled. It must contain `split` with the 75 competition IDs and `reports` with 21 objects. Each object contains the source `sha256`, original `path`, a `verified_lfs` flag from prior verification and `rows`. Each row needs `competition_id` and the six indicators listed in [inputs.py](../inputs.py). This mode rechecks the projections and order without downloading the original files.

## Reading the output

Both revisions sort report paths. The runner preserves the original task order using anonymous labels and places each group's three reports under ordered temporary file names. It reverses the argument list for the PR revision to check that the results still agree. Six assignments of reports to names include the original path order. Each is evaluated at three prefix lengths, with and without explicit zeros for absent rows, always using `pad_missing=True`.

The following counts compare **occurrence order against per-file zero filling**. Each row counts differences across seven groups and seven percentage metrics. A group can contribute more than one metric. The six-order sweep includes the original order.

| File assignment | Prefix length | Comparisons | Mean changes | Seed SEM changes | Competition SD changes |
|---|---:|---:|---:|---:|---:|
| Original | 1 | 49 | 4 | 0 | 4 |
| Original | 2 | 49 | 4 | 4 | 4 |
| Original | 3 | 49 | 0 | 2 | 0 |
| All six | 1 | 294 | 22 | 0 | 22 |
| All six | 2 | 294 | 26 | 28 | 26 |
| All six | 3 | 294 | 0 | 19 | 0 |

In the JSON, the arrays `path_order` and `all_orders` index prefix lengths 1, 2 and 3 in that order. The repeated assignments use the same reports. With all three positions, both methods count the same successes within each competition. They can assign a success to different positions and change the seed SEM. At one position the upstream script reports a seed SEM of zero by convention.

The [original discussion](https://github.com/openai/mle-bench/pull/169#issuecomment-8011881157) uses a smaller synthetic example. Treating one file as one run is a sensitivity check here. The [upstream design](https://github.com/openai/mle-bench/pull/104) supports runs split across files and multiple runs per file.

## What the checks measure

- **504 calls** come from 7 groups × 6 assignments × 3 prefix lengths × 2 treatments × 2 revisions.
- **8,064 exact matches** compare 252 paired calls × 8 metrics × 4 existing fields, including the competition count.
- **8,820 reference checks** compare 252 settings × 7 percentage metrics × 5 fields with absolute tolerance 1e-9 percentage points. The [runner](native_reports.py) uses 75-bit masks to assign each observed success by rank. It reconstructs the mean, seed SEM and both interval endpoints. For the fifth field it uses the PR's seeded NumPy draws and a separate frequency matrix calculation of the sample SD. These are the same draws, so agreement checks the calculation while holding the random sample fixed.
- **2,646 change checks** cover 882 paired settings × 3 statistics. For the competition SD, exact conditional change indicators agreed with the sampled ones on this set. That agreement is data-dependent. The maximum absolute difference between the 10,000-draw and exact estimates was 0.10863091 percentage points over the expanded sweep. The [earlier analysis](../README.md) covered only 49 estimates in the original path order with all three positions.

## 中文摘要

两版上游聚合入口合计调用 504 次，旧有 8,064 个数值逐项一致。独立复算的 8,820 个百分比相关字段也全部通过。固定原始路径、取满三次时，49 个均值和按比赛计算的标准误都不变，两项运行间标准误随补零方式改变。另五种文件排列仅用于敏感性分析。上游允许跨文件组织运行，因此按文件补零需要明确适用前提。
