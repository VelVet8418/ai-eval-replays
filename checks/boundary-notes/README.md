# Boundary Notes · 交界处

[English](https://velvet8418.github.io/ai-eval-replays/checks/boundary-notes/?lang=en) · [中文](https://velvet8418.github.io/ai-eval-replays/checks/boundary-notes/?lang=zh) · [Download the single HTML file](https://github.com/VelVet8418/ai-eval-replays/raw/refs/heads/main/checks/boundary-notes/index.html)

Six experiments ask what a successful-looking output can hide. Start with a report just after midnight. The clock on the left belongs to a measurement without a date. Switch between reusing the report date and finding the matching minute in the preceding hour.

Open `index.html` locally. Use the arrow keys, Home and End on the chapters, then Tab to reach the controls. Each chapter has a data table and a JSON export. The page works without a server and makes no network requests. The observations and project statuses are a snapshot from 28 December 2026 UTC.

## Check the recorded data

Run these commands here with Python 3.11 or later. Only the standard library is needed.

```text
python -I -B -S verify.py
python -I -B -S test_records.py
python -I -B -S build.py --check
```

The first command checks relationships in [the recorded data](measurements.json). The second rejects 1,429 deliberately changed records, including four extra single-file and partitioned runs outside the main selectors. The last rebuilds the HTML in memory and compares every byte. Omit `--check` to write a new page from the local template, CSS, JavaScript and data.

| Chapter | Choices | What to inspect |
| --- | ---: | --- |
| [Buoys](https://velvet8418.github.io/ai-eval-replays/checks/boundary-notes/?lang=en#coast) | 18 | A 23:56 pressure minimum reported at 00:00 belongs four minutes before the report. |
| [Braille](https://velvet8418.github.io/ai-eval-replays/checks/boundary-notes/?lang=en#louis) | 240 | Switch grades, then compare Greek μ with the micro sign µ in back-translation. |
| [Solar](https://velvet8418.github.io/ai-eval-replays/checks/boundary-notes/?lang=en#solar) | 648 | Move across hour 25. The temperature can be missing while AC power reads zero. |
| [Parquet](https://velvet8418.github.io/ai-eval-replays/checks/boundary-notes/?lang=en#arrow) | 24 | Hold the row-group target fixed and change the input chunking. |
| [Dates](https://velvet8418.github.io/ai-eval-replays/checks/boundary-notes/?lang=en#dates) | 485 | Compare two interpretations of the same formatted date. |
| [Math](https://velvet8418.github.io/ai-eval-replays/checks/boundary-notes/?lang=en#nemeth) | 10 | Compare adjoining vertical bars, a single norm and explicit products. |

The 1,425 choices are selectable states. Several states reuse the same inputs. The offline checks examine the saved observations and aggregates. They do not install or rerun the upstream libraries. Use the sources and conditions below to distinguish experiments, controls and open questions.

## Sources and limits

- **UTC dates.** The public [NDBC descriptions](https://www.ndbc.noaa.gov/measdes.shtml) explain the timing fields. Four [current station files](https://www.ndbc.noaa.gov/data/realtime2/) were captured on 28 December 2026 UTC. The live files change. Two older examples are from [Siphon fixtures](https://github.com/Unidata/siphon/tree/676d4907b01683fbe04945c5553225657110fe15/tests/fixtures). Across six streams, 268 rows contained 386 misdated fields. The candidate only moves an event to the previous date when that date places it within the reporting hour. The real parsers consumed saved text on Windows and Linux. The file includes one rollover per field and source, per-field totals, and separate synthetic totals. The field data are not a new archive of raw station observations.
- **English braille.** [BhavJain07’s report and follow-up](https://github.com/liblouis/liblouis/issues/2279#issuecomment-8152504028) motivated these 24 × 5 pairs. Liblouis 3.40.0 used `unicode-without-blank.dis` with `en-ueb-g1.ctb` or `en-ueb-g2.ctb`. Windows and Linux agreed through the CLI and the C interface. The finite mapping in the checker covers these test strings only. This comparison says nothing about preferred readings.
- **Photovoltaics.** [mohammedalghassab55’s report](https://github.com/pvlib/pvlib-python/issues/3057) concerns single-axis tracking and Fuentes temperatures. The three synthetic sites use [pvlib at 23eedb2](https://github.com/pvlib/pvlib-python/tree/23eedb2175b29a98ab0917549c508a6e0c6679a5), clear skies, 30 °C air and 2 m/s wind. Nighttime missing total plane-of-array irradiance was set to zero before selecting the windows. Only the 25th hourly value of that field changes. Direct and diffuse inputs are held fixed. This isolates a model response and is not a policy for filling missing measurements. Stored irradiances, cell temperatures and AC powers are integers in 0.0001 W/m², 0.0001 °C and 0.0001 W units. JSON null means missing.
- **Parquet.** [martinstuder’s report and full-scale replay](https://github.com/apache/arrow/issues/45765#issuecomment-8153414732). Each list is a permutation of 100,000 int64 values. Write a dataset with seven partitions, read by ID and compare the full lists. The original 16 runs, four row-group controls and eight follow-up chunking runs have separate records. A second read method on the same files is a cross-check. The follow-up does not isolate a root cause. The row-count checks in the script are for these measured sizes only.
- **Dates.** [pyrelontech’s examples](https://github.com/scrapinghub/dateparser/issues/1706), [codemaster844’s earlier report](https://github.com/scrapinghub/dateparser/issues/1675) and [the proposed fix](https://github.com/scrapinghub/dateparser/pull/1708). The 485 changed results span 333 distinct language-ID and text pairs. Unchanged cases are counted in the summary and omitted from the selectors. Each example stores the language ID, format, target ISO date, input text and original timestamp. Every corrected result was the target date at midnight. The run used explicit language hints, Babel 2.17.0 and a fixed relative base of 2026-06-15 12:00.
- **Mathematical braille.** [rbeezer’s report](https://github.com/Speech-Rule-Engine/speech-rule-engine/issues/932) references [BANA Nemeth Code 2022](https://www.brailleauthority.org/nemeth-code), §24.1(i), Examples 24-19 and 24-20. The local candidate was tested with [SRE at b7fd932](https://github.com/Speech-Rule-Engine/speech-rule-engine/tree/b7fd932ba945ae2a39456f0ada5811fd82e60c17) and Node 22.14.0. The default action and unit suites contain 323,391 passing tests after adding seven. The separately enabled Nemeth action suite still has 664 failures out of 12,511. One saved expectation was updated for a product of two absolute values. These are software outputs. A tactile display was not tested.

Source reports and upstream work belong to their respective authors. OpenAI Codex assisted with experiments, code and presentation. Zhipu GLM suggested some synthetic test ideas. Neither model supplied the reported measurements.

## 中文说明

下载单个 HTML 文件就能离线操作。六章共 1,425 个可选状态，包含同一输入在不同条件下的对照。用方向键切换章节，用 Tab 进入控件。每章下方有实测表和 JSON 下载入口。

上面的三个命令分别核对结果、测试 1,429 处人为改错、按字节核对页面重建。核验只需要 Python 标准库。页面存放实测记录和汇总，未附上游库、原始气象文件或大型 Parquet 数据。两个本地补丁仍属候选，不能当作上游已经合入的修复。
