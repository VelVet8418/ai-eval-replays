# Which any-medal gaps depend on missing outcomes?

On a fixed set of 75 competitions, **5 of 21 pairs can have either sign** if each absent result is allowed to be a medal or a non-medal. One more pair can tie but cannot reverse. The other 15 keep a strict direction under every such assignment. Of the five, four start with a nonzero gap and one starts tied.

[Seven group rates](groups.csv) · [All 21 signed gaps](gaps.csv) · [Input manifest](../inputs.json) · [Original paired analysis](../README.md)

## Three different questions

| Left minus right | Missing as zero | All attainable endpoints | Complete competitions only | Drop one report | Drop one competition |
|---|---:|---:|---:|---:|---:|
| E04 − E07 | +1.33 | −0.44 to +1.33 | +1.37 (73) | +0.67 to +2.67 | +0.45 to +2.25 |
| E03 − E07 | +1.78 | 0 to +1.78 | +1.83 (73) | +1.11 to +3.11 | +0.45 to +2.70 |
| E03 − E04 | +0.44 | +0.44 to +0.44 | +0.44 (75) | −0.22 to +1.11 | −0.90 to +1.80 |

All gaps are in percentage points. Each deletion column gives the minimum and maximum across separate deletions with missing outcomes scored zero.

1. **What would change the sign on these same 75 competitions?** E04 has 141 medal cells. E07 has 138 plus four missing. Three additional successes tie the two groups. A fourth reverses their gap. E03 has 142 successes, so even four can only tie E03. For E02 versus E03, E04 and E05, respectively, the minimum numbers of missing cells scored as successes to put E02 strictly ahead are 5, 4 and 8 out of 76. E02 and E07 start tied, so one success on either side can move the gap in that direction.
2. **What happens if we change the competition set?** Requiring all six reports retains 47 to 75 competitions per pair. Three complete-only gaps fall outside the fixed-75 bounds (E03, E04 and E05 each versus E07). For example, the same four-cell difference gives 100 × 4/219 = 1.83 points on 73 competitions and 100 × 4/225 = 1.78 on 75. The former cannot be obtained by filling in missing cells while keeping the latter denominator.
3. **Can one omission matter even at full coverage?** E03 and E04 have no missing results. They differ by one success in 225. Removing a single report from one side or a single common competition can each reverse this gap. Both deletion exercises allow both signs for just two pairs, E03 versus E04 and the initially tied E02 versus E07.

## Sample and interpretation

The [fixed public inputs](https://github.com/openai/mle-bench/tree/3f3a50b15ed3a7362562dd3153bae373dde8f4d5/runs) and [split](https://github.com/openai/mle-bench/blob/3f3a50b15ed3a7362562dd3153bae373dde8f4d5/experiments/splits/split75.txt) are the same as in the [aggregation replication](https://github.com/openai/mle-bench/pull/169#issuecomment-7984185781). This extension uses only published results. The manifest groups 21 reports into seven selected experiments of three runs each, ordered by smallest report digest. E01–E07 encode that order. A success is a bronze, silver or gold medal. Of 1,575 report–competition cells, 1,495 are present. E02 lacks 76 and E07 lacks four.

Zero padding remains the baseline scoring rule. The alternative assignments are a sensitivity exercise with unrestricted binary outcomes for absent rows. They do not imply that a missing result would have earned credit, or that such an outcome is operationally possible. No random missingness assumption or probability is assigned. The endpoints are sharp for each pair separately. Different pairs sharing a group may require conflicting assignments. These results provide neither confidence levels nor a ranking, a new-run prediction or evidence of model superiority.

## How to read the CSVs

Let S be observed successes and M missing cells. Each group can attain every integer total from S to S + M. Divide by 225 and multiply by 100 for percentages. The group maximum for E02 is 95.11%, compared with a padded 61.33%. This broad range reflects the deliberately permissive assumption.

For a pair let D = S(left) − S(right). The minimum numerator is D − M(right) and the maximum is D + M(left). Assigning all missing successes to just one side reaches each endpoint and every intervening integer. Each step is 100/225 points. The zero column distinguishes both signs, touching zero at an endpoint, and a fixed strict sign. The need_positive and need_negative columns give the fewest missing cells assigned one to reach a strictly positive or negative gap. Zero means the padded gap already qualifies. NA means the target is unreachable. Decisions use integer counts before rounding.

Each group has three single-report deletions. For a pair, delete one of six reports, retaining two on that side and three on the other. Recompute rates over 150 and 225 cells respectively. There is no assumed run matching. For each of 75 competition deletions, remove the same competition on both sides and divide the remaining difference by 222. These ranges report extrema only. Interior values need not occur. Neither deletion exercise varies missing scores at the same time.

## Reproduction

Run in this directory with Python 3.10+ and the standard library. All commands run offline.

~~~sh
python -I -B -S verify.py
~~~

The checker pins both parent tables and both new tables after normalizing line endings. It checks group and pair order, enumerates all possible counts of additional successes on both sides, verifies minimum counts, and recomputes complete-case and competition deletion results from the parent histograms. It infers a consistent set of three unordered run totals per group from the deletion endpoints to check every pair. The parent histograms alone cannot authenticate those run totals. Source-level validation requires the rebuild.

For a full rebuild, supply a local, non-bare OpenAI MLE-Bench checkout at the revision above. It must contain the split and the 21 manifest objects in the standard .git/lfs/objects store. A checkout containing only LFS pointers is insufficient. The script selects objects by digest without relying on run names or the experiment index.

~~~sh
python -I -B -S rebuild.py --source /path/to/mle-bench
~~~

The script checks the manifest, split, LFS object contents and pointer IDs, joins by competition ID, rejects duplicate or foreign keys, checks every aligned projection and compares both CSVs byte for byte after LF normalization. Add --write to regenerate them. Two independent input paths produced identical CSVs for all seven groups and 21 pairs. The --source run used the split and Git tree at the pinned revision, with the 21 original public Git LFS objects (1,006,888 bytes total) staged locally in the standard object layout. All 21 SHA-256 digests, pointer IDs and aligned projections matched. The --projection run used a previously verified cache of the same inputs. That alternative checks the aligned projections without reading raw LFS bytes. Neither reports nor the cache are distributed here. Upstream materials remain subject to [their own terms](https://github.com/openai/mle-bench/blob/3f3a50b15ed3a7362562dd3153bae373dde8f4d5/LICENSE).
