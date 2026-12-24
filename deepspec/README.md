# DeepSpec JSONL conversion · stopping and retrying

When the next record is outside the requested prefix, [PR #100](https://github.com/deepseek-ai/DeepSpec/pull/100) avoided all six failures in this replay. When the fault affects a required record, [PR #101](https://github.com/deepseek-ai/DeepSpec/pull/101) allowed all four repaired inputs to be retried at the same output path. The local combination preserved both behaviors.

| Measure | Base | #100 | #101 | Local combination |
|---|---:|---:|---:|---:|
| Input lines returned for 27 requested rows across 6 clean conversions | 33 | 27 | 33 | 27 |
| File iterator calls including EOF in those conversions | 45 | 36 | 45 | 36 |
| Local shard requests in those conversions | 18 | 15 | 18 | 15 |
| Initial success with a fault just past the limit | 0/6 | 6/6 | 0/6 | 6/6 |
| Required faults propagated | 4/4 | 4/4 | 4/4 | 4/4 |
| Same-path retry succeeded after required fault repaired | 0/4 | 0/4 | 4/4 | 4/4 |
| Zero or negative limits that avoided opening input | 0/4 | 0/4 | 0/4 | 0/4 |

**A remaining boundary.** With limits 0 and −1, every version requests the first shard and consumes one line. A valid first line produces an empty file. Malformed JSON raises before the converter reaches the limit check. A future change could decide nonpositive-limit semantics before starting iteration and test both inputs.

## Can both changes be used together?

[Run the five original tests](combined/) against all variants and both merge orders. Two complete local merges yielded the same 94-file Git tree. On Windows and Linux, the correct test discovery directory mattered even when both commands reported five tests.

## Does the Parquet reader stop at a requested prefix?

The [LBPP comparison](parquet/) measures how many rows reach Python when the converter writes only a prefix. For the real 162-row file, an experimental slice improved the one-row and 16-row cases. Both alternatives changed some synthetic error outcomes. Neither is included in the submitted PRs.

## A limit on logical reads

A [separate six-case probe](read-ahead/) shows a malformed UTF-8 byte at position 8,192 can stop even the first valid record from being returned. The same byte at 8,193 was outside the observed read-ahead buffer. With a cap of one, #100 and the combination then succeeded. Linux and Windows produced matching rows. Buffering can vary by runtime.

## Inputs and observations

The real LiveCodeBench JSONL reader, turn formatter, validator and output writer run against six temporary files with two synthetic user messages each. A local substitute for hf_hub_download records calls and returns paths. A wrapper counts calls to next on each real input text stream. A missing shard is requested but fails to open. These counters measure logical reads and requests. Buffering, transfer volume, remote caching and throughput are outside the experiment.

Each of four variants runs the same 24 scenarios. [cases.csv](cases.csv) contains 96 rows. Retries are recorded on the original row so variants that avoid a failure do not inflate retry denominators.

- Six clean caps of 1, 2, 3, 4, 7 and 10 sum to 27 output rows. Six matched cases corrupt the next line for odd caps or omit the next shard for even caps.
- Four required faults follow two good rows under a cap of five. They exercise malformed JSON, a missing second shard, an injected KeyboardInterrupt at its lookup, and an empty user turn. The runner repairs the inputs and retries with the same cap and destination, without deleting any output. The base and #100 leave two rows behind and reject the retry. Interrupts here unwind Python normally. Abrupt process termination is untested.
- Four nonpositive cases cross two limits with a valid or malformed first line. Three complete reads use no cap, 12 and 15. All variants return all 12 rows in each complete read and preserve a pre-existing sentinel without requesting any shard.
- The output columns give the number of parsed rows, absent for a missing destination or preserved for the untouched sentinel. Each output row is also compared with its exact expected content and order. Blank retry fields indicate no retry.

## Reproduce offline

Use Python 3.10+ and Git in a writable directory. Keep assertions enabled.

```sh
python -I -B -S replay.py > rerun.csv
```

The script builds each variant in a temporary folder, runs the grid twice, asserts identical results and emits one CSV. Windows CPython 3.12.4 and Linux CPython 3.10.12 produced the same SHA-256 after normalizing CSV line endings to LF, `dd1eb07099680f100f057ea83c26b4247d87e13470b9ab1b871475b84edd5b52`. Each scenario is counted once across platforms and repetitions. There is no dataset download, model inference or GPU work.

## Provenance

The [MIT notice](inputs/LICENSE) accompanies the [base converter](https://github.com/deepseek-ai/DeepSpec/blob/005e03b81cec38b7da6399833d609ee89a2587f2/eval_datasets/convert_eval_datasets_to_jsonl.py) and the converter-only changes from [#100 at 8515eddc](https://github.com/deepseek-ai/DeepSpec/blob/8515eddcdefc31f4dbdbd4cebd9a47266d029b4c/eval_datasets/convert_eval_datasets_to_jsonl.py) and [#101 at c033f0dd](https://github.com/deepseek-ai/DeepSpec/blob/c033f0dd0c322166133e2ba84c1816fcb510a232/eval_datasets/convert_eval_datasets_to_jsonl.py). The included diffs add standard file headers to the published hunks and omit upstream tests. The runner verifies all three Git blob IDs and creates the fourth variant with git merge-file using the shared base. That combination is an independent test artifact with no claim of upstream acceptance.
