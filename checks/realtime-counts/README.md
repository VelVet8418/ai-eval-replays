# Do realtime evaluation summaries agree with the CSV?

This is an independent check of [himanshu748's proposed fix](https://github.com/himanshu748/openai-cookbook/commit/a080155e44e5a26996ad5067968e9001b1029dc6) for [OpenAI Cookbook #3849](https://github.com/openai/openai-cookbook/issues/3849#issuecomment-8110081477). The issue, implementation and seven new regression cases are the author's work. The extra four-row experiment and the two-host measurements are separate. [Verification note on the issue](https://github.com/openai/openai-cookbook/issues/3849#issuecomment-8113758960).

When two turns fail in the same simulation, the failure count should increase by one. Changing a single summary count can leave both files individually readable while the two disagree. I tested the project's validator on disk with synthetic `results.csv` and `summary.json` pairs.

| Selection per host | [Upstream a2efbb4](https://github.com/openai/openai-cookbook/tree/a2efbb4add694afd60d1aaa1f76ec50ca2db1168/examples/evals/realtime_evals) | [Proposal a080155](https://github.com/himanshu748/openai-cookbook/tree/a080155e44e5a26996ad5067968e9001b1029dc6/examples/evals/realtime_evals) |
|---|---:|---:|
| Original integer tests | 135 passed | 135 passed |
| Author's seven additional tests | 7 failed | 7 passed |
| Matching summaries accepted | 320 / 320 | 320 / 320 |
| Mismatches rejected with field name and CSV reference | 0 / 768 | 768 / 768 |

The Windows and Linux records matched. With Python 3.12.4, pandas 3.1.2, NumPy 2.5.5 and pytest 9.2.0, the NUL-byte turn-index case passed on both revisions. The author reported a different result on pandas 2.2.3. This experiment did not isolate the cause of that difference. I used the relevant dependencies from the upstream lock in an isolated directory with plugin autoload disabled. I did not run the full project suite, generate audio or call a model.

## Design

The three files under test match between the [proposal parent b8df473](https://github.com/openai/openai-cookbook/commit/b8df473364e29052fd38a94fcae00576f98f6295) and the pinned upstream revision. The lockfile has a separate blob ID. [snapshot.json](snapshot.json) records the source IDs, test nodes, dependency versions, and the digests of the two observations per host.

- Crawl and walk use four distinct example IDs. Run uses four layouts with one to four unique simulation IDs. Literal IDs include `01`, `1`, `NA` and `null`.
- Each layout covers all 16 failure masks, integer and decimal-string counts, and a matching summary or one wrong field. Run includes legacy summaries without `total_simulations`.
- The 768 changes cover total examples (64), failed examples (64), total rows (256), total simulations (128) and failed simulations (256).
- Of the 1,088 cases, 22 call `main()` with local arguments and the rest call `validate_output()`. These are in-process calls. The grid covers single-field differences on small fixtures, with no malformed files or concurrency.

## Verify or replay

The first two commands use only Python 3.12's standard library. They recalculate the expected counts and compare every record, including the regression results. The two JSON files contain the actual observations from [upstream](head-probe.json) and the [proposal](proposal-probe.json).

```sh
python -I -B -S -X utf8 verify.py
python -I -B -S -X utf8 test_offline.py
```

For an optional live replay of the **validator**, prepare both source revisions above and install [the selected versions](requirements.txt) in a disposable Python 3.12 environment. Point the second argument at the corresponding `examples/evals/realtime_evals` directory. From this directory run the following commands, substituting the two local paths.

```sh
python -I -B -X utf8 rerun.py head /path/to/upstream/examples/evals/realtime_evals
python -I -B -X utf8 rerun.py proposal /path/to/proposal/examples/evals/realtime_evals
```

`--site /path/to/installed/packages` can supply a trusted package directory when using `-S`. The script verifies both source blobs, copies the two required files to a temporary tree and blocks socket calls before importing them. It replays the grid only. For the integer suite, run `python -m pytest -q tests/test_output_integers.py` inside each source directory. The red comparison uses the proposal's test file with the original implementation in an isolated copy.

## 中文摘要

原问题和补丁来自 himanshu748。我在 Windows 和 Linux 上独立复验了作者的改动。使用锁定的 pandas 3.1.2 后，两端均通过 142 个整数测试，包括作者提到的 NUL 字符用例。另造 1,088 组文件对照，320 组正确汇总全部保留，原来漏掉的 768 组不一致全部被识别。这里只验证本地文件校验器，没有运行音频或在线服务。
