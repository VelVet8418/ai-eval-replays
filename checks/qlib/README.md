# Qlib data health checker peak-date replay

[Submitted fix #2454](https://github.com/microsoft/qlib/pull/2454) · [Complete-script recheck and four tests](native/). The original 1,100 comparisons below are a separate, earlier study. The submitted patch selects the first peak by position.

Independent, offline comparison for the checker discussed in [microsoft/qlib #854](https://github.com/microsoft/qlib/issues/854). OpenAI Codex assisted with the local patch, synthetic fixtures, tests and analysis. No provider, model, market data, trading simulation or network call is involved.

## Finding

Given three consecutive values 1, 2 and 8, the absolute fractional changes are 1 and 3. With a threshold of 0.5 the source reports 3 on the second day, although that change occurred on the third. The checker selects the first threshold crossing for the date and the maximum for the value. This happens both on main and on the inspected head of [#2388](https://github.com/microsoft/qlib/pull/2388). The latter addresses other CSV and missing-field behavior.

The local variants compute the maximum once, preserve the strict threshold test and select the first occurrence of that maximum. A tie therefore retains the earliest row in input order.

| Method | Correct date and magnitude or correct absence | Flagged | Wrong dates |
|---|---:|---:|---:|
| Main 8a16503 | 816 / 1,100 | 936 | 284 |
| Main with local change | 1,100 / 1,100 | 936 | 0 |
| PR 566c039 | 816 / 1,100 | 936 | 284 |
| PR with local change | 1,100 / 1,100 | 936 | 0 |

The same 936 sample and column pairs were flagged with identical peak magnitudes throughout. Each of the four fields using threshold 0.5 had 71 date mismatches. The volume field uses threshold 3 and had none in this matrix. The 1,100 rows represent 220 short sequences repeated across five fields. These are deterministic test cases, not independent statistical samples.

## Replay

All 1,100 saved rows matched across Windows and Linux using Python 3.12.4, pandas 2.3.3 and NumPy 2.2.6. Verify the saved data with only the standard library.

~~~sh
python -I -B verify.py
~~~

To rerun in a clean Python environment, use the following commands. For offline installation, add --no-index and --find-links with a local wheel directory. The test itself works offline.

~~~sh
python -m pip install --only-binary=:all: -r requirements.txt
python -I -B run.py
python -I -B verify.py
~~~

The runner loads only the reviewed, SHA-256-pinned check_large_step_changes excerpts, using pandas MultiIndex frames and a no-op logger. The 216 factor triples use 0.25, 1, 1.5, 2, 4 and 8, with four extra null or decreasing cases. It compares every output to a scalar reference, including classification, date, magnitude and absence of duplicates. The separate verifier checks the saved digest and reconstructs changes directly from adjacent values. Two Windows runs yielded identical records.

## Sources and limitations

The four text files are dedented excerpts and local modifications of Microsoft Qlib code. See QLIB-LICENSE for the MIT terms.

- [Main source](https://github.com/microsoft/qlib/blob/8a165037314818e6d6b93dc165841e5582063a74/scripts/check_data_health.py#L136-L165)
- [PR source](https://github.com/microsoft/qlib/blob/566c0394bb4f1bd879ef1074691bb5679f63fae7/scripts/check_data_health.py#L136-L170)

Only the grouping and peak-date logic was exercised. The full Qlib pipeline, directory loading, CSV parser, ordering validation, duplicate timestamps and investment applications were outside the scope. The two local variants are independent alternatives against their respective source versions.
