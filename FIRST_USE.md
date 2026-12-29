# First run on Windows or Linux

Use a complete checkout or extracted source ZIP. Open PowerShell or a terminal in its root. The commands below use Python 3.12 with no site packages. They do not install dependencies, contact a model or fetch a PR.

First run `python --version`. The repository requires Python 3.11 or newer. A fresh Linux test machine had only Python 3.10 on its default path. If you have Python 3.12 installed, you can replace `python` with `python3.12` on Linux or `py -3.12` on Windows. Run `git --version` before the full repository check.

## Start with one result

| Question | Command from the repository root | What to look for |
|---|---|---|
| Can a CSV label change simulated temperature? | `python -I -B -S -X utf8 checks/energy/verify.py` | [Energy](checks/energy/) covers shading, heat pump availability and static yaw fits. |
| Can two equal scores hide different model replies? | `python -I -B -S -X utf8 checks/same-score/verify.py` | [CPU inference](checks/same-score/), with fixed-reply controls and per-question records. |
| Can a missing score change the verdict on a complete group? | `python -I -B -S -X utf8 checks/same-forty/verify.py` | [2,330 settings](checks/same-forty/), with 198 changes under a locally proposed rule. |
| Does a draft still score after the author’s edit? | `python -I -B -S -X utf8 checks/aime-tail/revision/check.py` | [432 draft credits removed](checks/aime-tail/revision/), with 1,296 controls unchanged. |
| Can an extra output position receive input? | `python -I -B -S -X utf8 checks/ort-output/verify.py` | [204 one-dimensional models](checks/ort-output/) checked offline without a runtime installation. |
| Can a Python peer run during the wait? | `python -I -B -S -X utf8 3fs/fsync/build.py --check` | [Two Linux builds of each configuration and 288 calls](3fs/fsync/). The offline check does not load native code. |
| Can the scorer recognize a reference it was given? | `python -I -B -S -X utf8 checks/drop-spans/verify.py` | [9,536 fixed inputs and 144 separate generated replies](checks/drop-spans/). No API calls. |
| Can row order change a perfect score? | `python -I -B -S -X utf8 checks/uw-order/verify.py` | [1,728 order pairs and 384 invalid submissions](checks/uw-order/). |
| Can a mark change a Hindi grade? | `python -I -B -S -X utf8 checks/xquad-hi/verify.py` | [1,190 references with ten treatments](checks/xquad-hi/). |
| Does unchanged Pass@1 imply an unchanged grade? | `python -I -B -S -X utf8 checks/aime-tail/verify.py` | [48 gains and 48 losses per layout](checks/aime-tail/). |
| Did a signal stop pytest? | `python -I -B -S -X utf8 gbench/signals/verify.py` | [Seven test IDs and ten orders per host](gbench/signals/). No signals are sent by the offline check. |
| What did the two Cookbook merges change? | `python -I -B -S -X utf8 checks/cookbook-merged/verify.py` | [CSV and Unicode tests against the merge parents](checks/cookbook-merged/). |
| What changed when the SDK handled local timestamp errors? | `python -I -B -S -X utf8 checks/timestamps/sdk/verify.py` | [Four source trees](checks/timestamps/sdk/) on two hosts, with 8 native Windows fallbacks and all 188 selected tests passing on the revised code. |
| Can one word change a parsed answer? | `python -I -B -S -X utf8 checks/abcd/revision/wording/verify.py --cross-check` | [Two scorers](checks/abcd/revision/wording/) agree on 384 replies and 55 matched pairs. |
| Did the next shell command run after the solver failed? | `python -I -B -S -X utf8 3fs/shell/verify.py` | [Nine archived outcomes](3fs/shell/) including three timeouts that left the old matrix intact. |
| When does an initial rounding decision change a layout? | `python -I -B -S -X utf8 checks/parsers/rounding/verify.py` | [278 layout changes](checks/parsers/rounding/) across 144,662 distinct geometries. Both policies respected the budget. |
| Which file order changes a ranking? | `python -I -B -S -X utf8 mle/assembly/ranking/verify.py` | [Eight reversals](mle/assembly/ranking/) for one pair and one metric when orders vary independently. The original paths give zero. |
| Can two counting errors cancel? | `python -I -B -S -X utf8 checks/deepep/orders/independent_oracle.py` | [2,952 cancellations](checks/deepep/orders/) across 24,576 positional permutations of 4,096 matrices. |
| How many calls would the CLI make? | `python -I -B -S -X utf8 checks/gpt-sampling/verify.py` | [384 configurations and 96 routes](checks/gpt-sampling/), with 12,736 fake calls in all. |
| Does the date belong to the largest step? | `python -I -B -S -X utf8 checks/qlib/native/verify.py` | [5,647 wrong dates to zero](checks/qlib/native/) with 17,737 flags preserved. |
| Does the doctor need an optional package? | `python -I -B -S -X utf8 checks/doctor/metadata/revision/verify.py` | [Both hosts pass](checks/doctor/metadata/revision/) with core dependencies after the PR author's update. |
| Did the fix survive the merge? | `python -I -B -S -X utf8 checks/doctor/metadata/merged/verify.py` | [The merged wheel](checks/doctor/metadata/merged/) passed all 20 diagnostics. The presets list 133 distinct names. |
| Do the two DeepSpec fixes work together? | `python -I -B -S -X utf8 deepspec/combined/verify.py` | [1, 3, 3, 5, 5 of five methods](deepspec/combined/) on the base, each PR and both local merges. Requires Git. |
| Does a one-row cap bound Python object conversion? | `python -I -B -S -X utf8 deepspec/parquet/verify.py` | [Three readers on LBPP](deepspec/parquet/) with 501 checks per host and 2,592 measured conversions. |
| Can the gbench changes be combined? | `python -I -B -S -X utf8 gbench/compat/verify.py` | [48 and 50 selected tests](gbench/compat/) on each host. |
| Does a receive exception stop the sender? | `python -I -B -S -X utf8 gemini/receiver/replay.py` | The [merged script](gemini/receiver/) sent one of four chunks under the controlled failure schedule. |

Keep the directory tree intact. The integration check reads its sibling directory `gbench/itl`. For example, the ranking verifier reads its parent’s `patterns.csv`. The DeepEP replay uses its parent’s `test_counts.py`. The [ranking page](mle/assembly/ranking/index.html) and [routing page](checks/deepep/orders/index.html) also work from disk.

For the full check, add Git 2.28+ to PATH and leave space in a writable temporary directory. Run `python -I -B -S -X utf8 verify.py`. The last line starts with `Recorded results agree.` Live inference, the full upstream suites and native dependency environments are separate experiments.

## Compare two upstream revisions

To check the saved data offline, run `python -I -B -S -X utf8 checks/abcd/revision/verify.py` or `python -I -B -S -X utf8 checks/parsers/rounding/verify.py`. To execute the relevant functions from the original source, [the optional helper](checks/rerun.py) retrieves five [GPT-OSS](checks/abcd/revision/) files or four [DeepInfer](checks/parsers/rounding/) files. The source files stay in a directory beside the checkout. Set another path if the parent directory is read-only.

~~~sh
python -I -B -S -X utf8 checks/rerun.py gpt-oss ../gpt-oss-inputs --fetch
python -I -B -S -X utf8 checks/rerun.py deepinfer ../deepinfer-inputs --fetch
~~~

Remove `--fetch` to run from local files only. Both runs verify SHA-256 before executing selected functions, keep existing files intact and compare the output with the full stored result. A missing file or digest mismatch stops the offline run. Neither experiment requires a model or a GPU. The helper's own tests use local stand-ins for HTTP.

The GPT-OSS source command also prepares the optional [wording replay](checks/abcd/revision/wording/). Run `python -I -B -S -X utf8 checks/abcd/revision/wording/verify.py --inputs ../gpt-oss-inputs` from the repository root. It checks the 222 reconstructible response formats. No model calls are made.

## Try an incorrect record

Run `python -I -B -S -X utf8 test_replays.py` from the same directory. It creates disposable copies and verifies 15 clean commands and 28 deliberately altered records across eleven studies. Every negative control checks the diagnostic as well as the exit code. Some changes are rejected by a pinned digest, others by recomputing a count. The two checks have different purposes. This script leaves the source records intact.

## What first-use testing changed

A Codex agent tried four studies in a separate Windows copy under a path with spaces and Chinese characters. It checked 26 local documentation targets and exercised the two interactive pages in both languages at 320 and 1,280 pixels. That agent had also worked on the sampling harness. This was an internal first-use exercise.

- A POSIX-only download example and a missing `cmp` command blocked a native rerun in PowerShell. The [new runner](checks/gpt-sampling/rerun.py) works in either shell. In `checks/gpt-sampling`, run `python -I -B -S -X utf8 rerun.py inputs --fetch` to download nine pinned public source files. Omit `--fetch` if they are already present. The network step is optional.
- A raw byte comparison on Windows added one carriage return per row including the header, 385 and 97 bytes respectively. The runner normalizes CRLF to LF before comparing the CSVs. Fresh downloads on both hosts reproduced the original tables. The [table checker](checks/gpt-sampling/verify.py) separately rejects altered counts, missing rows and duplicate substitutions.
- The ranking page now has keyboard-accessible links to the study, exact counts, verifier and reading experiment. Its [browser test](mle/assembly/ranking/accept.py) checked 15,876 cells and nine summaries in Chromium, Firefox and WebKit, in both languages at eight widths without HTTP requests.
- The sampling notes now show all four multiplication signs in the 384-case design.

A second exercise found four altered records that passed individual checks. Two altered timing traces and a swap of two response times could preserve summary checks. The standalone verifiers now also check the full decompressed data. The doctor checker also distinguishes JSON `false` from integer `0`. The [Qlib native recipe](checks/qlib/native/#reproduce) now stops on a failed replay. Eight simulated shell outcomes covered success and failures during installation, patching, replay or pytest. This shell check tests error handling only.

## 中文使用说明

[能源复验](checks/energy/#中文说明)提供全年遮阳逐时图、热泵日程和风机偏航数据。运行 `python -I -B -S -X utf8 checks/energy/verify.py` 可离线复算。

[两份 16.67%](checks/same-score/#中文说明)展示真实 CPU 推理和四题固定回答。打开 `checks/same-score/index.html`，或在仓库根目录运行 `python -I -B -S -X utf8 checks/same-score/verify.py` 核对逐题记录。

[同样的 40 题](checks/same-forty/#中文说明)可直接在浏览器打开 `checks/same-forty/index.html`。在仓库根目录运行 `python -I -B -S -X utf8 checks/same-forty/verify.py`，能重算 2,330 组比较结果。

先完整解压，在根目录打开终端。运行 `python --version` 确认版本至少为 3.11。若系统默认版本偏低，可将命令中的 `python` 换成已安装的 Windows `py -3.12` 或 Linux `python3.12`。首表按问题列出各项复验命令。核对 DeepSpec 两份修复的组合还需要 Git，其余入口可按左栏的问题直接选用。想看错误数据会不会被拦住，可运行 `python -I -B -S -X utf8 test_replays.py`。它会在临时目录重放 15 条正常命令，逐一修改 28 份记录，核对拒绝原因。完整核验另需 Git，执行 `python -I -B -S -X utf8 verify.py`。

上方 [GPT-OSS](checks/abcd/revision/) 与 [DeepInfer](checks/parsers/rounding/) 两条带 `--fetch` 的命令会下载固定版本的 5 个或 4 个缺失文件，并校验每份文件的 SHA-256。去掉这个选项后即可离线复测。GPT-OSS 应显示 A → D 和 0 → 48。DeepInfer 应显示 1,379 → 12 和 278 个布局差异。修改过的输入会触发报错，工具不会覆盖已有文件。

独立智能体验收检查了首次使用和错误数据。首次体验促成了跨平台重跑命令、CSV 换行处理、证据链接和乱码修正。第二次补齐了单独运行时对原始记录、布尔值类型及命令失败的检查。原生重跑、离线重算与模拟错误分别记录，不能替代上游评审。
