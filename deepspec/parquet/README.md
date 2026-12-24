# DeepSpec · does a one-row cap limit Parquet conversion work?

**Only one row is written, but the existing reader converts 162 rows to Python objects.** The [two-PR converter](../combined/) stops asking for rows once a positive cap is met. Its LBPP iterator first calls `read_table(path).to_pylist()`. The [pinned Python partition](https://huggingface.co/datasets/CohereLabs/lbpp/blob/054f32b5c7a168003d230e34288f689955fd9866/python/test.parquet) has one row group and 162 rows. A batch size of 1,024 still covers the entire input.

We compared the local merge of [#100](https://github.com/deepseek-ai/DeepSpec/pull/100) and [#101](https://github.com/deepseek-ai/DeepSpec/pull/101) with two experimental changes to the Parquet iterator. Each implementation passed **167 output checks on each host**, including every integer limit from −1 through 163, no limit and 2⁸⁰. That gives 501 conversions per host and 163 distinct prefixes. The variants have different error behavior on synthetic inputs. Neither change was added to either PR.

| Reader | How it gets Python objects | One-row request on LBPP |
|---|---|---:|
| Whole | Read the table and convert all rows | 162 rows |
| Batch | Iterate over a ParquetFile in batches of up to 1,024 rows | 162 rows |
| Slice | Read the table, then slice before conversion when the cap is positive and smaller than the table | 1 row |

Slice still reads the table. All three paths load all columns. We checked the original single-file specification using a local path in place of the download. The independent expected output uses the physical instruction column alone, checks native JSONL bytes, then compares normalized LF digests. The complete LF output has 95,118 bytes. The partition, questions, answers and JSONL are excluded from this repository.

## Results from the second round

Times are medians in milliseconds. Each ratio is the **median of six paired whole/candidate time ratios**. The number in parentheses counts the pairs where the candidate was faster. Ratios may differ from dividing column medians. For example, the Windows 16-row Batch time has a lower column median, but its paired ratio is 0.98 and it wins three pairs.

| Input | Host | Rows written | Whole ms | Batch ms | Slice ms | Batch ratio | Slice ratio |
|---|---|---:|---:|---:|---:|---:|---:|
| LBPP | Windows | 1 | 29.68 | 26.35 | 23.14 | 1.13 (4) | **1.29 (6)** |
| LBPP | Linux | 1 | 3.10 | 2.61 | 1.56 | 1.18 (6) | **1.97 (6)** |
| LBPP | Windows | 16 | 31.32 | 30.23 | 23.72 | 0.98 (3) | **1.25 (6)** |
| LBPP | Linux | 16 | 3.25 | 2.76 | 1.89 | 1.18 (6) | **1.74 (6)** |
| LBPP | Windows | All 162 | 34.58 | 35.53 | 37.45 | 1.05 (4) | 0.97 (3) |
| LBPP | Linux | All 162 | 4.15 | 3.78 | 4.15 | 1.09 (6) | 0.99 (2) |
| Synthetic | Windows | 1 | 2,138.12 | 51.43 | 229.44 | 34.62 (6) | 9.34 (6) |
| Synthetic | Linux | 1 | 492.05 | 8.64 | 58.00 | 56.78 (6) | 8.55 (6) |
| Synthetic | Windows | 1,025 | 2,258.99 | 115.90 | 237.35 | 19.93 (6) | 8.88 (6) |
| Synthetic | Linux | 1,025 | 500.78 | 18.27 | 66.93 | 27.53 (6) | 7.48 (6) |
| Synthetic | Windows | All 65,536 | 2,787.84 | 2,731.30 | 2,854.74 | 1.00 (3) | 1.03 (3) |
| Synthetic | Linux | All 65,536 | 715.96 | 589.09 | 721.26 | 1.22 (6) | 0.99 (2) |

Slice won all six one-row and 16-row LBPP pairs on both systems in both rounds. For the full partition, its median ratio was above one in round one and below one in round two on both systems. There is no consistent full-read advantage. Different concurrency and machines make cross-host timing comparisons inappropriate.

**The large ratios belong to a synthetic scale control.** We generated four columns and 16 row groups, uncompressed, 58,625,676 bytes. With a one-row cap, median process peaks for Whole and Batch were 278.4 and 74.4 MiB on Windows, 283.2 and 85.5 MiB on Linux. On LBPP, those pairs were 71.9 and 72.1 MiB, 83.7 and 83.8 MiB. The actual partition shows no clear Batch memory saving.

## Behavior to settle before changing a reader

There were 15 additional controlled cases with three implementations per host. All hosts agreed. A number below is the count written, including zero. Each exception was checked for output removal.

| Constructed input | Cap | Whole | Batch | Slice |
|---|---:|---|---|---|
| Missing physical instruction column, supplied by Hive directory | 1 | 1 | KeyError | 1 |
| Auxiliary date outside Python range at row 1,024 | 1 | OverflowError | OverflowError | 1 |
| Same date at row 1,025 | 1 | OverflowError | 1 | 1 |
| Same date at row 1,025 | 0 | OverflowError | 0 | OverflowError |
| Same date at row 1,025 | 1,025 | OverflowError | OverflowError | OverflowError |

The directory and date examples are synthetic. They illustrate why a prefix should have a defined validation scope. Should a malformed value in an unused column beyond the requested prefix stop a conversion? Should a reader retain Hive partition inference? Those decisions affect compatibility even if all 167 caps agree on the public input.

## Recheck the evidence

Use the repository root. These commands use only the Python standard library. They recompute the summaries from captured measurements, check cross-host prefixes and controls, regenerate the synthetic output digests and reject 37 in-memory edits. They do not reread LBPP.

~~~sh
python -I -B -S -X utf8 deepspec/parquet/verify.py
python -I -B -S -X utf8 deepspec/parquet/test_offline.py
~~~

For a **native** replay, use CPython 3.12.4, PyArrow 19.0.1, Git 2.28+ and a writable temporary directory on Windows or Linux. Supply the [fixed file](https://huggingface.co/datasets/CohereLabs/lbpp/resolve/054f32b5c7a168003d230e34288f689955fd9866/python/test.parquet) as `test.parquet`. Its SHA-256 is `0627ff529d8467154fe38478ae009655f5fea1b097bc25914f586fe894a80b9d`. Both commands run the 501 checks and 45 controls locally. The optional second command also measures a fresh round and writes a new JSON file. Choose an unused output path. Timing values will vary.

~~~sh
python -I -B -X utf8 deepspec/parquet/native.py test.parquet
python -I -B -X utf8 deepspec/parquet/native.py test.parquet --timings fresh-timings.json
~~~

[Native runner](native.py) rebuilds the merged converter from the [MIT-licensed inputs](../inputs/LICENSE), checks the input hash and writes temporary copies of the [limits](drivers/limits.py.txt) and [second-round](drivers/confirmed.py.txt) drivers. The [first-round driver](drivers/initial.py.txt) is archived separately. All conversions run in temporary directories. No remote dataset requests, model calls or GPU work occur in these commands.

## How the measurements were taken

- [Both rounds](summary.json) include six workloads and all six orders of the three variants. Each order runs its variants serially in fresh processes. Up to three blocks run at a time on Windows and six on Linux. Arrow uses one compute thread and one I/O thread. Each LBPP process measures eleven conversions and contributes one median, each synthetic process measures one. Across both hosts and rounds that is 432 measurement processes and 2,592 timed conversions. Rechecks are excluded.
- The measured call covers local lookup, Parquet reading, Python conversion, formatting, serialization, output creation and close. Interpreter startup, warm-up, validation and output rereads fall outside the timer. Inputs can be cached. There is no forced flush to durable storage. The tests do not measure transfer volume, disk bytes or model performance. The fixed order schedule cannot remove all shared-host effects.
- **Memory correction.** The first Linux run inherited a high RSS floor from the parent. A 32 MiB allocation in a small child left the reported resource peak unchanged under a heavy parent. Its own VmHWM grew from 14,487,552 to 48,562,176 bytes. We repeated all workloads on both platforms. Round two uses Linux VmHWM with one additional small launcher per measured process and Windows PeakWorkingSetSize. Peak values include imports and warm-up. Later iterations can include an earlier output check. Only second-round memory is summarized.
- [Captured rows](records.json.gz) contain numeric timings, hashes, test labels, local freeze times and the memory control. The times are local records without third-party attestation. Timed output digests are the expected values checked in each worker. The original output files were temporary. No inference about physical read volume follows from Python object counts. Prepared with OpenAI Codex.

## 中文摘要

真实 LBPP Python 分片只有 162 行。取 1 行时，原版和 1,024 行分批版都会把 162 行转成 Python 对象。先读全表再按正上限切片，两端的 1 行和 16 行请求在两轮各 6 组中都更快。全量读取的优势没有稳定复现。三种实现在每端各 167 个上限下均得到预期输出。Hive 目录推断和辅助日期列的 45 次合成对照显示两种候选实现都存在行为差异。65,536 行压力测试的倍数仅适用于该合成表。两份上游投稿均未加入这些实验改动。
