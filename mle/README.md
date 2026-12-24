# MLE-Bench · Keep the competition paired

[Which report supplies the first result?](assembly/) Compare the sorted file paths with the digest order used in the manifest. Both reproduce the same three-run means. With two positions, the file order matters.

[Sensitivity to absent outcomes and single deletions](sensitivity/) · For four of 21 non-identical group comparisons a nonzero gap could reverse. A fifth pair started tied. These are arithmetic possibilities on the fixed competition set.

How much does the choice of resampling unit matter when comparing two sets of published grading reports? Across 21 pairs in this selected sample, the conditional bootstrap standard deviation of the **any-medal rate difference** was **1.39–2.87 percentage points** when both sides drew the same competitions. Drawing separate competitions for each side gave **7.55–7.84 points**. The smaller paired spread reflects shared variation across these competitions. It need not be smaller on another dataset.

[Summary](summary.json) · [Paired distributions](paired.csv) · [Marginal distributions](marginals.csv) · [Public input hashes](inputs.json)

## Scope and provenance

[My upstream replication note](https://github.com/openai/mle-bench/pull/169#issuecomment-7984185781) · [Reply from the PR author](https://github.com/openai/mle-bench/pull/169#issuecomment-7984509787)

On the same selected reports, a separate comparison of main and PR #169 reproduced all 224 existing numeric fields. For MARS, the any-medal mean was 56.00%, the seed SEM 1.54 points and the PR's competition SE 5.38 points. The closed form gave 5.34 points. Across 49 percentage estimates the largest absolute difference from 10,000 draws was 0.102 points. The offline code here checks the independent distributions. Rerunning the two upstream entry points requires their code and the original grading reports.

[OpenAI MLE-Bench PR #169](https://github.com/openai/mle-bench/pull/169) proposes a competition-level uncertainty estimate for each experiment separately. That contribution belongs to the PR author. This independent analysis adds paired differences, exact finite-distribution calculations and a missingness sensitivity check. It uses no PR code and makes no claim of upstream endorsement or a change in the official leaderboard.

The source is [21 public grading reports](https://github.com/openai/mle-bench/tree/3f3a50b15ed3a7362562dd3153bae373dde8f4d5/runs) and the [75-competition split](https://github.com/openai/mle-bench/blob/3f3a50b15ed3a7362562dd3153bae373dde8f4d5/experiments/splits/split75.txt) at a fixed upstream revision. The sample comprises seven selected experiment groups of three reports each. The manifest fixes group membership explicitly and bypasses the experiment index discussed in [#168](https://github.com/openai/mle-bench/issues/168). E01–E07 follow the ascending smallest report digest within each group. They do not denote rank. No run names, task content, individual scores or model outputs are bundled. Public file hashes permit source verification.

There are **1,495 present rows and 80 missing cells** among 1,575 possible report–competition combinations. E02 lacks 76 cells and E07 lacks four. Five groups have full coverage. All analyses hold the three reports fixed. They measure sensitivity to the sampled competitions, without estimating the variability of fresh model runs or proving differences in agent quality.

## One example

E01 and E02 have identical counts of successful reports on 69 of 75 competitions after zero padding. Of the remaining six, the E01 count trails by two on two competitions, trails by one on two, and leads by one on two. The resulting difference in any-medal rates is −1.78 points. Paired resampling gives a standard deviation of 1.53 points. Independent resampling gives 7.81. Pairing preserves the shared competition variation in each draw.

For E02 and E06 the signed gap changes from +5.33 points on all 75 competitions with zero padding to +11.35 on the 47 competitions where both sides have all three reports. The shift of 6.01 points was the largest absolute change in this sample. Restricting coverage also changes the population being summarized. This comparison cannot identify what the missing outcomes would have been.

## Reproduce without external packages

Run these commands from this folder. Python 3.10 or newer suffices for the offline check.

```sh
python -B verify.py
```

The checker reads the two CSV files, validates counts, means and standard deviations, rederives all 42 pairs of quantiles with integer powers, and prints the values in summary.json. The resulting summary agreed on Linux with Python 3.10.12 and Windows with Python 3.12.4. The checker cannot reconstruct competition identities from histograms.

To independently rebuild the CSVs from the upstream public files, run the following command with internet access.

```sh
python -B paired.py --official
```

This command was tested on Windows with CPython 3.12.4. It reads the public Git tree, split and 21 Git LFS objects into memory. It checks the original LFS pointer object IDs, SHA-256 digests, split membership, duplicate rows and binary projections. It then compares 49 marginal and 42 paired output rows byte for byte. No package installation, model call or competition dataset download is required. Access depends on GitHub availability and public request limits. Upstream materials remain subject to their [own terms](https://github.com/openai/mle-bench/blob/3f3a50b15ed3a7362562dd3153bae373dde8f4d5/LICENSE).

## What each statistic means

- **Marginal.** For each metric and competition, let x be the number of successes in its three reports. The four histogram bins count x = 0, 1, 2, 3. Any medal is the logical OR of bronze, silver and gold. Each absent row contributes zero. The rate is 100 × mean(x) / 3. The conditional competition bootstrap SD is 100 × population_sd(x) / (3√n), with n = 75. The comparison column cell_iid_sd_pp uses 100√(p(1−p)/(3n)), where p is the pooled fraction. This last quantity treats the 225 cells as independently resampled observations and discards clustering. Neither column is the standard error across three runs.
- **Paired.** For a common competition, d = x_left − x_right. The seven bins in paired.csv count d from −3 to +3. The signed gap and paired SD use the same formulas as above, substituting d for x. Independent_sd_pp combines the two marginal competition SDs in quadrature and drops their covariance. Left_bins and right_bins retain each side's histogram on that same set of competitions.
- **Missingness.** Padded uses all 75 competitions. Complete requires all six reports for that pair, retaining 47–75 competitions depending on the pair. The eligible subset is held fixed during resampling. No rows are shifted across competitions.
- **Exact distribution.** For counts h of d, one draw has probability h(d)/n. The n-fold convolution counts all nⁿ ordered draws with replacement. Divide the resampled sum by 3n and multiply by 100. The q025_pp and q975_pp columns are the first values at which the empirical bootstrap CDF reaches 2.5% and 97.5%. These describe conditional spread. They are not simultaneous confidence bounds or significance tests. No random seed is needed.

The full rebuild checks the convolution SD against the population moment formula, including a zero-spread self-comparison for each group. The offline checker independently packs coefficients into integer digits with a base larger than nⁿ. Integer exponentiation then gives every coefficient without carries. Both implementations use exact integer counts before rounding displayed statistics to eight decimal places.

The seven marginal metrics reproduce the means and analytic competition SDs from a separate offline review of [the PR snapshot](https://github.com/openai/mle-bench/blob/8d3d3a013f98d4d407fa8773fd29a737d2010786/experiments/aggregate_grading_reports.py#L170-L200). The largest absolute difference between those 49 analytic SDs and that earlier 10,000-draw PR replay was 0.1019 points. This last comparison is historical context. The scripts here reproduce the exact calculations only.
