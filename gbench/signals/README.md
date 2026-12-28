# Exercising a termination handler without ending pytest

[Submitted as gbench #276](https://github.com/google-deepmind/gbench/pull/276) · [Commit](https://github.com/VelVet8418/gbench/commit/d7c7230e1aef5daf5ded09e6c3671bae8cf6a599) · [Four-file patch](sigterm-handling.patch) · [Results by test ID](results.json) · [中文摘要](#中文摘要)

Seven tests send SIGTERM to their own process. With [Windows `os.kill`](https://docs.python.org/3.12/library/os.html#os.kill), each one ended its own isolated pytest process with exit code 15 before pytest wrote a result. The proposal uses `signal.raise_signal` to exercise the installed Python handler. All edits are in tests.

A first local change to the signal call alone exposed a race in the suite handoff test. The worker had set its ready event while `Thread.start` was still reacquiring a lock. Raising `SystemExit` there could produce `RuntimeError("release unlocked lock")`. The submitted version waits for the real start method to return and for the existing ready event, then raises the signal on the main thread. It still checks that the worker sees the stop and the run record is cleared. A separate test for a signal delivered to another thread stays unchanged.

## Standalone check of #276

Baseline [2bbf4a3](https://github.com/google-deepmind/gbench/tree/2bbf4a36407b374f7ba1f4cb78e0c8f1129536ee). The seven tests passed in **10 fresh processes per platform**, varying the order by rotation and reversal. On Linux they also passed on the base. The remaining tests in the same files had identical outcomes for every shared ID.

| Four files | Passed | Failed | Skipped | Additional process exits |
|---|---:|---:|---:|---:|
| Windows, base | 108 | 7 | 1 | 7 isolated exits |
| Windows, proposal | 115 | 7 | 1 | 0 |
| Linux, base | 120 | 3 | 0 | 0 |
| Linux, proposal | 120 | 3 | 0 | 0 |

Both hosts used CPython 3.12.4. Windows used pytest 9.2.0 and pytest-asyncio 1.5.0, Linux used 8.4.2 and 1.4.0. The dependency policy and Markdown link files passed 29/29 on both hosts. Local checks passed for the project's two Ruff selections, the edited tests, `check_no_leaks.sh`, the golden changelog and `git diff --check`.

<details>
<summary>All existing failures and skips for these four files</summary>

Both hosts failed the same three cases before and after.

- `test_a_listening_port_is_busy_and_a_closed_one_is_free`
- `test_the_dry_run_prints_the_server_plan_and_validates_the_gpus`
- `test_a_local_run_on_a_tpu_host_checks_its_chips_and_records_its_tpu`

Windows also failed these four cases.

- `test_the_inflight_command_is_the_last_input_without_output`
- `test_a_batch_runs_per_instance_logger_names_are_read`
- `test_a_long_command_with_a_heredoc_is_an_ordinary_long_command`
- `test_tab_stop_record_lists_every_tab_once_in_schedule_order`

Windows skipped `test_signal_delivered_to_non_main_thread_wakes_run_with_timeout` because `signal.pthread_kill` was unavailable. Linux had no skips in these four files.

</details>

This checks in-process delivery, using the existing doubles. No actual containers, GPUs or model servers ran. These tests do not establish how external process termination or Windows process groups behave.

## Separate integration check on the same revision

The earlier [#245, #246 and #247 experiments](../v080/) used v0.8.0. We applied those three patches together to 2bbf4a3. All six canonical observations of the trace, source and unequal-shard probes matched the earlier evidence on both systems. The two columns per platform below compare that unpatched revision with the three changes together. Counts are passed / failed / skipped. The selections overlap.

| Selection | Windows base | Windows +3 | Linux base | Linux +3 |
|---|---:|---:|---:|---:|
| Focus | 206 / 6 / 0 | 216 / 3 / 0 | 210 / 3 / 0 | 217 / 3 / 0 |
| Regression | 328 / 11 / 1 | 328 / 11 / 1 | 340 / 0 / 0 | 340 / 0 / 0 |
| Extended | 442 / 25 / 0 | 447 / 22 / 0 | 454 / 13 / 0 | 456 / 13 / 0 |
| Policy | 29 / 0 / 0 | 29 / 0 / 0 | 29 / 0 / 0 | 29 / 0 / 0 |

On Windows both focus runs excluded the single test in that selection that terminates the interpreter. With **all four patches** that test ran too. Both hosts then passed 217 and failed the same 3 of 220. The separate four-file selection matched the standalone #276 result on each host.

[Integration record](integration.json) stores each test under its selection. Read the four characters from left to right in the table's column order. `P` means passed, `F` failed, `S` skipped and `-` absent or excluded. The combined runs record SHA-256 over sorted compact JSON maps from test ID to outcome. The verifier reconstructs these maps from the recorded outcomes and compares all six earlier observations with the files in [v080/evidence](../v080/evidence/).

## Reproduce

From this directory, in a checkout containing the adjacent `v080` records, use Python 3.12 for the offline checks.

```sh
python -I -B -S -X utf8 verify.py
python -I -B -S -X utf8 test_offline.py
```

To check the submitted patch against the [pinned source ZIP](https://github.com/google-deepmind/gbench/archive/2bbf4a36407b374f7ba1f4cb78e0c8f1129536ee.zip), supply a local copy and Git. By default this checks all 1,342 source file fingerprints and verifies that the patch applies. The optional `--run` step executes only the seven patched tests in a disposable directory. Use a trusted Python environment with upstream test dependencies. Supply extra package paths with repeatable `--site DIR` arguments. Use `--rounds 1` for the first order only.

```sh
python -I -B -S -X utf8 rerun.py /path/to/gbench.zip
python -I -B -X utf8 rerun.py /path/to/gbench.zip --run
```

The helper does not send the original process-ending signals or rerun the broader suites. The wider local selections also used the MultiPL-E fixture and NLTK resources listed in [the earlier reproduction notes](../v080/#reproduction). The stored digests provide consistency checks. They do not authenticate a remote machine.

## 中文摘要

七个测试在 Windows 原版会直接结束 pytest。#276 仅修改四个测试文件，并消除一次换序复验中观察到的线程启动竞态。Windows 和 Linux 各换序运行十轮，每轮七项都通过。四文件内原有失败与跳过仍在，详见上表。另在新主线上把 #245、#246、#247 和 #276 一起运行，两端重点测试均为 217 项通过、3 项既有失败。没有运行真实容器、GPU 或模型服务。

[回到总览](../../README.md)
