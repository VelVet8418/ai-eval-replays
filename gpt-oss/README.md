# GPT-OSS reports · missing scores and real zeros

[Follow the result from rendering to disk](CLI.md) · [Check 4,608 synthetic writes](integration/)

The 34 cases below exercise custom aggregate fields. A separate run through the pinned built-in evaluation paths rendered all 72 controlled scores correctly. The follow-up studies reproduce an independent issue in file naming and aggregation. They use synthetic samplers and compare two existing proposals in isolation.

In **34 paired reports**, the baseline hid a real top-line score 12 times and displayed a zero for an absent score six times. The [candidate](oss.patch) matched the expected summary rows in all 34 cases. The other 16 summaries had identical rows. These are synthetic coverage cases, with no claim about prevalence in published evaluations.

| Example | Baseline | Candidate |
|---|---|---|
| Scores −0.5 and +0.5, only their mean requested | No table | Score 0.0 |
| Scores 0, missing and 0.5, mean only | No table | Score 0.25 |
| Two lengths and one available score, counts only | Score 0.0 plus two counts | Two counts only |
| No samples | No table | No table |

The original template uses the presence of auxiliary metrics to decide whether to show the entire table. Within that table, it always renders the score through a numeric conversion that turns an absent value into zero. The candidate tests for the score and the auxiliary metrics separately. This changes display behavior. It leaves the aggregate objects and rendered examples unchanged in both recorded passes.

**Two limits remain.** With a populated metric map, 0.0004 and 0.0 both display as 0.0 after three-decimal rounding. A custom metric named Score produces two rows with the same visible label when the top-line score is also present. The template bolds the top-line label. These are preserved behaviors. No numeric precision or naming change was tested.

## Inspect or verify

[rows.jsonl](rows.jsonl) stores one input and its two ordered lists of rendered table cells per line. Each cell group gives the row kind, label and visible value. A top row has an emphasized label. An empty list denotes no summary table. The file SHA-256 with LF endings is `5fac7e12ab21798d03ae91698035fb63455834a271b2d6c87993b22b4612d1d5`.

Use Python 3.10+ with assertions enabled. The first command checks the captured rows offline with the standard library. It does not render HTML.

~~~sh
python -I -B -S study.py
~~~

The independent expectations in [study.py](study.py) specify which fields are present and their expected text. They use literal rounding examples and hand-computed summaries, with no Jinja filters or NumPy functions in the checker. The grid has 24 direct cases crossing six score states with four metric maps, nine calls to the real aggregator and one duplicate-label control. For aggregate inputs each sample holds a score and a length, with null denoting an omitted field. The fixtures include mixed missingness, cancellation to zero, per-field overrides, counts, extrema and population standard deviations.

## Rebuild the comparison

Use the pinned [report.py](https://github.com/openai/gpt-oss/blob/277020131d524f06bed5f66b694a92ed7f6e5224/gpt_oss/evals/report.py) and [types.py](https://github.com/openai/gpt-oss/blob/277020131d524f06bed5f66b694a92ed7f6e5224/gpt_oss/evals/types.py) from OpenAI GPT-OSS commit `277020131d524f06bed5f66b694a92ed7f6e5224`. Supply both files locally. The Windows and Linux runs used CPython 3.12.4, Jinja2 3.1.6, NumPy 2.5.5, tqdm 4.70.2 and Git. Each host rebuilt the HTML twice and matched the same 34 [recorded pairs](../replication.json). Run from this directory with the paths to those source files.

~~~sh
python -I -B study.py /path/to/report.py /path/to/types.py oss.patch
~~~

The script verifies SHA-256 pins for both files, the patch and the patched report after CRLF normalization. It applies only the report change in a temporary directory. It executes both complete report modules with the pinned result classes and real Jinja environment, calls make_report and parses the actual HTML table before the Examples heading. It checks table presence, headings, example counts, equality of example sections and aggregate results, and compares the parsed rows to the saved data twice. The standard-library check alone cannot establish those HTML properties.

No model, evaluator service or external data is used. The study does not measure answer quality, change stored scores, run a full evaluation suite or imply upstream acceptance.
