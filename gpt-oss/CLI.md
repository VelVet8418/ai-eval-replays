# Does the merged score still belong to the right evaluation?

[Captured rows](cli_paths.json) · [Offline checker and replay](cli_paths.py)

The pinned GPT-OSS CLI rendered the expected score in all 72 synthetic evaluations before saving. In one four-result batch, **four correctly named summary rows pointed to just three sets of files** with PR #258. One row took its score from another evaluation. Reversing the model order reversed the error. This happens after rendering.

## Two distinct questions for review

1. Can the summary identify the evaluation? With six built-in evaluation names and two distinct model aliases, the [base CLI](https://github.com/openai/gpt-oss/blob/277020131d524f06bed5f66b694a92ed7f6e5224/gpt_oss/evals/__main__.py#L191-L207) splits a file stem at its first underscore. Both HealthBench subsets become healthbench. [PR #258](https://github.com/openai/gpt-oss/pull/258) keeps a tuple instead. Its [collector](https://github.com/openai/gpt-oss/blob/42c35813d48ecd82be3ef9f1bf4142c707e60628/gpt_oss/evals/summary.py) recovers the intended eval_name on 12/12 rows, up from 8/12.
2. Does every tuple still have its own file? [The writer in #258](https://github.com/openai/gpt-oss/blob/42c35813d48ecd82be3ef9f1bf4142c707e60628/gpt_oss/evals/__main__.py#L157-L194) joins both names with an underscore. [PR #353](https://github.com/openai/gpt-oss/pull/353) independently [adds a suffix when a stem is reused](https://github.com/openai/gpt-oss/blob/fdef6ff977810e33b263dc6ac866c4f6e5daec45/gpt_oss/evals/__main__.py#L156-L211). This preserves distinct files in the two collision tests. Its summary still splits at the first underscore.

Each column below uses one entry point in isolation. No combined patch was tested. The label check compares eval_name alone. On the base and #353 the model_name field also includes run metadata.

| Per batch | Base | #258 | #353 |
|---|---:|---:|---:|
| Correct evaluation names, separate paths | 8/12 | 12/12 | 8/12 |
| Distinct file sets, evaluation/model boundary | 3/4 | 3/4 | 4/4 |
| Returned rows, same boundary batch | 3/4 | 4/4 | 4/4 |
| Distinct file sets, slash substitution | 1/2 | 1/2 | 2/2 |
| Returned rows, same slash batch | 1/2 | 1/2 | 2/2 |

## A four-result regression case

Set the eval list to **healthbench,healthbench_hard** and the model list to **alpha,hard_alpha**. Each model runs both evaluations in one invocation. A scripted sampler produces score 0 for alpha and 1 for hard_alpha. These two pairs share the prefix **healthbench_hard_alpha-low** before temperature and timestamp.

| Order | Earlier pair | Rendered | Later pair | Final score at the shared path |
|---|---|---:|---|---:|
| alpha first | healthbench_hard × alpha | 0 | healthbench × hard_alpha | 1 |
| hard_alpha first | healthbench × hard_alpha | 1 | healthbench_hard × alpha | 0 |

With #258, the earlier pair still has a distinct summary key. It reads the later pair's score in both orders. A reviewer who checks only the row count and labels would miss this. The base drops one key. With #353 four file sets survive and the numeric sequence agrees with the render sequence, though the two subset labels still lose their suffix.

The second control uses BasicEval with **org/model** and **org__model**. Both become org__model before the tuple is built. The base and #258 return only the last value. Reversing their order changes it from 1 to 0. #353 preserves two file sets and two values. A useful integration test would check the original logical identities, unique output paths and each score together, in both orders.

## Where the HTML issue is reachable

All six selected CLI evaluators produced a top-line score and auxiliary metrics with the built-in statistics in these runs. The [generic aggregator](https://github.com/openai/gpt-oss/blob/277020131d524f06bed5f66b694a92ed7f6e5224/gpt_oss/evals/report.py#L46-L79) normally retains the score standard deviation. [HealthBench](https://github.com/openai/gpt-oss/blob/277020131d524f06bed5f66b694a92ed7f6e5224/gpt_oss/evals/healthbench_eval.py#L212-L243) uses a separate aggregator. Neither the missing score nor an invented zero appeared during these CLI renders.

The runner also captures the original two [BasicEval](https://github.com/openai/gpt-oss/blob/277020131d524f06bed5f66b694a92ed7f6e5224/gpt_oss/evals/basic_eval.py#L9-L37) samples from the base run in memory. It sends them individually through four library settings, without constructing a result object by hand. Defaults and mean-only statistics both retain the character metric and display each score correctly. Requesting counts alone leaves the top-line score absent, yet both reports display 0.0. Requesting only the score mean leaves the auxiliary map empty and both scores disappear. Those four discrepancies require customized statistics here. They support a narrowly scoped library test. They do not establish a default CLI display failure.

## Vary order and labels together

The [larger matrix](integration/) checks 32 batches across four variants. Each batch has 144 requests. The #258 snapshot retained 96 rows and 88 distinct file sets per batch. Reversing model order changed exact identity-plus-score matches from 76 to 54. The #353 snapshot kept 144 distinct sets, with run metadata still present in the returned model field. The independent reference retained all 144 associations in every batch.

## Reproduce offline

Use Python 3.10+ with assertions. The first command checks the recorded rows, filenames, score association, merged fields and eight reaggregations with the standard library. The second runs the pinned sources and compares every recorded field. The three arguments are local source roots containing gpt_oss/evals. The base supplies all shared files. Each PR root supplies its own entry point, plus summary.py for #258. No checkout is changed.

~~~sh
python -I -B -S cli_paths.py
python -I -B -X utf8 cli_paths.py --sources "$BASE" "$PR258" "$PR353"
~~~

The [records](cli_paths.json) give the three commit IDs. The runner verifies SHA-256 after LF normalization. It executes the native argument parser, six evaluator implementations, thread-pool mapping, aggregators, Jinja renderer, JSON writes and summary reads. The full replay used Python 3.12.4, Jinja2 3.1.6, NumPy 2.5.5 and tqdm 4.70.2. Data-frame and blob readers, samplers, grader replies, clock and output directory are local substitutes. Flags select debug mode, one example, low reasoning effort and one evaluation thread. Each invocation has a fresh temporary directory. All collisions occur inside one invocation, independent of the clock value.

There are five batches per variant. The separate batch has 12 evaluations, the two boundary batches have four each, and the two slash batches have two each. Each saved row records the value observed at rendering and the value found at its original path after the batch. One file set contains HTML, compact JSON and full JSON. The 72 renders reuse synthetic controls across versions. No service, real dataset, model quality, production frequency or upstream acceptance is measured.
