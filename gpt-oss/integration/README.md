# Keep evaluation identity separate from file names

Reversing model order changed the number of fully correct summaries in the #258 snapshot from **76 to 54 out of 144**. The row count stayed at 96. Checking only the number of returned rows would miss this difference.

[Minimal collision example](../CLI.md) · [Captured batches](results.json) · [Offline reconstruction](verify.py)

Run `python -I -B -S verify.py` to reconstruct the expected file ownership and strict identity counts without any upstream checkout. Each synthetic result writes three files, giving 13,824 file writes over 4,608 results. Multiple writes can target the same path.

## Reproduce offline

Use Python 3.10+ and local copies of these openai/gpt-oss revisions. The runner verifies LF-normalized SHA-256 digests of the actual files it executes. It never modifies a checkout.

| Input | Commit | Required files in `gpt_oss/evals` |
| --- | --- | --- |
| BASE | `277020131d524f06bed5f66b694a92ed7f6e5224` | `__main__.py` |
| PR258 | `42c35813d48ecd82be3ef9f1bf4142c707e60628` | `__main__.py`, `summary.py` |
| PR353 | `fdef6ff977810e33b263dc6ac866c4f6e5daec45` | `__main__.py` |

Run from this directory with the checkout roots substituted for BASE, PR258 and PR353. The first command needs only the base tree. The second checks all saved measurements. Both use only the standard library.

```sh
python -I -B -S replay.py BASE
python -I -B -S replay.py BASE --pr258 PR258 --pr353 PR353 --check results.json
```

The native CLI parses the flags, constructs the model and evaluation maps, writes three files per request and reads the metrics back. A fixed clock and temporary directory isolate each batch. Samplers, evaluators and the HTML renderer are test doubles. Each input gets a unique numeric marker that stays constant when inputs are reordered. Half the cases use score alone. The other half include a distinct F1 value, including zero, which must take precedence. No model, weights, dataset or network connection is required.

## Results per batch

Each batch crosses 12 aliases, six evaluations and two reasoning efforts. Eight batches vary model order, evaluation order and debug mode independently. This makes 1,152 requests per variant and 4,608 across all four. The aliases deliberately stress collisions, so these rates say nothing about their frequency in production.

| Variant | Intact file sets | Summary rows | Distinct expected scores present | Exact identities | Exact identity and score, forward / reversed models |
| --- | ---: | ---: | ---: | ---: | ---: |
| Base | 88 | 88 | 88 | 0 | 0 / 0 |
| #258 | 88 | 96 | 88 | 84 | 76 / 54 |
| #353 | 144 | 144 | 144 | 0 | 0 / 0 |
| Independent reference | 144 | 144 | 144 | 144 | 144 / 144 |

An exact identity requires the full evaluation name and original model alias plus reasoning effort, e.g. `healthbench_hard` and `org/model-low`. The base and #353 include run metadata in the returned model field. This alone prevents exact identity matches even when every numeric score survives. Comparisons use multiset intersections so a missing row cannot shift later matches. The reference also checks output order.

In `results.json`, batch keys encode reversed models, reversed evaluations and debug mode in that order. A 1 enables the condition. Overwritten IDs are zero-based positions in the original model × effort × evaluation product, with evaluation varying fastest. Each ID identifies a request whose final file contents belong to a different request.

## Minimal reference

The `reference()` function edits the pinned base in memory. It records the original evaluation, model with effort and JSON path together. Only the file name uses slash escaping. A counter per complete timestamped stem adds a number before the debug suffix on reuse. Unnumbered stems all end in the same fixed-length timestamp in a batch. This keeps the first 88 paths unchanged and disambiguates the other 56.

For example, `healthbench_hard` with `alpha` and `healthbench` with `hard_alpha` share a stem. Separately, four spellings of `org/team/model` collapse under slash escaping. A tuple keyed by the escaped model can still lose rows even if the files are unique. This reference is independent of both proposals and changes the returned model field for consumers relying on file-derived labels.

The scope is one process and one invocation, with distinct ASCII aliases and valid effort values. File assignments can vary with input order. Existing files, concurrent invocations, case or Unicode normalization, path limits and duplicate input keys removed before the write loop remain outside this test.

## Optional native renderer check

With the neighboring `../cli_paths.py` and its dependencies installed (NumPy, Jinja2 and tqdm), run the following command.

```sh
python -I -B render_check.py BASE
```

This replays five smaller batches through the pinned evaluators and HTML renderer with synthetic input and sampler responses. It checks all 24 file sets, rendered scores and returned rows against the original requests. The smaller replay overlaps the synthetic matrix in purpose and is reported separately. Neither test measures model quality.
