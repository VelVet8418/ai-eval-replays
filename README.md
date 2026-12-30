# AI evaluation replays

When can an automated run look successful while its result is missing or incomplete? Each study pins the source revision, changes one behavior and records what still goes wrong.

[Open the bilingual explorer](https://velvet8418.github.io/ai-eval-replays/) · [Download the offline explorer](https://github.com/VelVet8418/ai-eval-replays/raw/refs/heads/main/index.html) · [Run the checks](#check-the-records) · [中文摘要](#中文摘要) · [Patch manifest](patches.json) · [Sources and changes](NOTICE.md)

**Energy measurements** · [Explore 8,760 hours of simulated shading (中文)](https://velvet8418.github.io/ai-eval-replays/checks/energy/) · [Three reproducible checks](checks/energy/) · [Heat pump sizing and control tests](checks/energy/heat-pumps/)

Why would an east wall read the roof’s sunlight? Follow a misplaced CSV label, compare a heat pump with zero and blank availability, and replay the same wind-turbine fit across platforms.

**Same score, different answers** · [Try question 8](https://velvet8418.github.io/ai-eval-replays/checks/same-score/?lang=en&set=numeric&switch=0&q=8) · [Single-file download](https://github.com/VelVet8418/ai-eval-replays/raw/refs/heads/main/checks/same-score/index.html) · [Evidence and checks](checks/same-score/)

Two reports give 2/12. One credits questions 1 and 7. The other credits 8 and 9. Inspect the actual CPU replies, count the generations and follow the model IDs through an opt-in gbench reuse check.

**Same 40 questions** · [Try the comparison](https://velvet8418.github.io/ai-eval-replays/checks/same-forty/?lang=en&case=6.12.6.0) · [Single-file download](https://github.com/VelVet8418/ai-eval-replays/raw/refs/heads/main/checks/same-forty/index.html) · [Evidence and checks](checks/same-forty/)

A scored 34 out of 40, B scored 40. Change one unscored reply in a second group to an actual error. Neither group's primary scores move. Watch what happens to the verdict across 2,330 recorded comparisons with a local candidate.

**Boundary Notes** · [Open six experiments](https://velvet8418.github.io/ai-eval-replays/checks/boundary-notes/?lang=en) · [Single-file download](https://github.com/VelVet8418/ai-eval-replays/raw/refs/heads/main/checks/boundary-notes/index.html) · [Evidence and offline checks](checks/boundary-notes/)

A timestamp can be one day late. A row count can match while the list inside a row differs. Trace these and four more cases with a bilingual page, keyboard controls and downloadable observations.

**28 December** · [Run one check](FIRST_USE.md) · [Tests for portable signal handling](gbench/signals/) · [Replays of two merged Cookbook changes](checks/cookbook-merged/)

| Try the standalone study | What changes while the answer stays fixed? | Evidence |
|---|---|---|
| [One book or two?](https://velvet8418.github.io/ai-eval-replays/checks/drop-spans/?lang=en) | 559 of 9,536 reference-derived answers lose exact match. In a separate experiment, 24 different pairs of title lists produce identical comma-separated replies. | [DROP callbacks](checks/drop-spans/) · [144 synthetic prompts and responses](checks/drop-spans/titles/) |
| [Move a row](https://velvet8418.github.io/ai-eval-replays/checks/uw-order/?lang=en) | A prediction with both slices mislabeled earns full credit in 24 of 576 row orders on the base. Matching by ID and class fixes its score at 0.6. | [MLE-Bench #182](checks/uw-order/) |
| [Add a Hindi full stop](https://velvet8418.github.io/ai-eval-replays/checks/xquad-hi/?lang=en) | The base gives zero exact matches. The proposed Hindi scorer accepts all 1,190 transformed references. Empty and wrong controls stay at zero. | [XQuAD Hindi](checks/xquad-hi/) |
| [Look past the average](https://velvet8418.github.io/ai-eval-replays/checks/aime-tail/?lang=en) | The initial proposal swaps 48 gains for 48 losses. The share of problems solved in two tries can rise or fall. | [DeepInfer #437](checks/aime-tail/) |

[gbench #276](https://github.com/google-deepmind/gbench/pull/276) changes four test files. Seven Windows tests previously ended pytest. They now pass in ten different orders on each system. The [record](gbench/signals/) includes pre-existing failures, skips and a separate integration run. The other projects above credit the authors of the proposals. These comparisons do not estimate accuracy on unseen model outputs.

**Follow-up to DeepInfer #437** · [Does the draft still get credit?](https://velvet8418.github.io/ai-eval-replays/checks/aime-tail/revision/?lang=en) After the example above, danishbhi29 [revised the rule](https://github.com/deepseek-ai/DeepInfer/pull/437#issuecomment-8146834546). Draft credits fell from 432 to zero. The other 1,296 synthetic replies kept their predictions and grades. [Two versions on both hosts](checks/aime-tail/revision/)

**ONNX Runtime** · [Which inputs reach the extra position?](https://velvet8418.github.io/ai-eval-replays/checks/ort-output/?lang=en) Change ordinary padding from zero to one and the last reference value changes from zero to one. Select any output position to trace its contributions. [204 single-channel models on two CPUs](checks/ort-output/)

**DeepSeek 3FS** · [Can a second Python thread run during a wait?](https://velvet8418.github.io/ai-eval-replays/3fs/fsync/?lang=en) In a controlled binding test, a peer replied in 0 of 24 original calls and 24 of 24 calls with [nautaa’s #566](https://github.com/deepseek-ai/3FS/pull/566). A fresh build reproduced the result. [Two runs and instructions](3fs/fsync/) include hold and release controls. The wait is simulated, so these times cannot measure storage speed.

**27 December** · [Try the four-answer example](https://velvet8418.github.io/ai-eval-replays/gbench/v080/?lang=en) · [Save a standalone copy](https://github.com/VelVet8418/ai-eval-replays/raw/refs/heads/main/gbench/v080/index.html) · [Evidence and commands](gbench/v080/)

Two right out of four scores 50%. Lose a record while combining runs and the same answers can produce **33.33% or 66.67%**. [gbench #245](https://github.com/google-deepmind/gbench/pull/245) checks for missing traces. [#246](https://github.com/google-deepmind/gbench/pull/246) keeps the sources for every model and format. [#247](https://github.com/google-deepmind/gbench/pull/247) preserves drive letters in two test doubles. All three were submitted separately against v0.8.0.

[An independent check of himanshu748’s OpenAI Cookbook fix](checks/realtime-counts/) compares 1,088 CSV and summary pairs. [A separate reading exercise](checks/trace-reading/) reports every invalid response as well as the valid ones. [Four parser proposals on two hosts](checks/parser-replays/) cover a DeepInfer interaction, 192 corrected GPT-OSS scores and OCRBench aliases.

[Five reports provide nineteen complete rounds](mle/assembly/multiseed/). Try [removing one small report](https://velvet8418.github.io/ai-eval-replays/mle/assembly/multiseed/?lang=en) to see why file boundaries can change the interpretation of missing data. A separate [Inspect AI replay](checks/parser-replays/inspect/) reads back 144 saved grades per revision of the Kimi OCRBench scorer.

[When the same pass count hides 36 changes](checks/duplex-arguments/) follows a proposed Unicode correction through a tool grader. [Try moving an accent](https://velvet8418.github.io/ai-eval-replays/checks/duplex-arguments/?lang=en) between a generated argument, an execution record and a final state.

**25 December** · [Two gbench submissions and two independent checks](checks/dec25/). Two configurations could silently write one result. The proposed guard rejected 90 conflicting plans and preserved 30 controls. A separate Windows fixture fix passed 15 selected tests. The same report covers 3FS integration and a two-host replay of the OpenAI Agents JS fix by seratch.

For offline access to the seed matrix, ranking and routing pages, [download the complete ZIP](https://github.com/VelVet8418/ai-eval-replays/archive/refs/heads/main.zip) and extract it. The single HTML file contains the ten-study explorer only.

[Download the v0.4.0 release](https://github.com/VelVet8418/ai-eval-replays/releases/tag/v0.4.0) for the fixed snapshot, SHA-256 checksums, the Linux 3FS retry experiment and the two-host xAI SDK supplement.

**Six changes merged** · [gbench v0.8.0](gbench/v080/) includes [three earlier changes](gbench/merged/) to file bytes, histogram checks and timing tests, plus [two fixes](gbench/accepted/) for colliding output names and generated test paths. Google Gemini merged the [Live Translate error handling change](https://github.com/google-gemini/cookbook/pull/1700). The [gbench merge check](gbench/merged/) compares each PR with the files accepted on main.

**After v0.4.0** · The [Optax author](https://github.com/google-deepmind/optax/pull/1950#issuecomment-8035260274) changed the scheduler and added a regression test. [Replaying 448 cases](checks/plateau/revision/) on Windows and Linux confirmed that all 16 regressions from the earlier PR disappeared. A separate set of threshold probes shows where rounding still changes a learning rate decision.

**Independent verification** · Jass-pvt’s [gbench #145](checks/doctor/metadata/merged/) merged after the optional dependency fix. We reported the installed-wheel failure and checked the merged code on both systems. All 20 CLI diagnostics passed.

**Explore the evidence** · [Which of two groups leads when a report is missing?](https://velvet8418.github.io/ai-eval-replays/mle/assembly/ranking/) · [Two errors that cancel in DeepEP](https://velvet8418.github.io/ai-eval-replays/checks/deepep/orders/) · [GLM-V after the author’s update](checks/parsers/chart/revision/) · [A gbench timer diagnostic](gbench/clock/)

**December 24 update** · [Four submissions and eleven independent review notes with reproductions](checks/) · [Interactive MLE-Bench seed assembly](https://velvet8418.github.io/ai-eval-replays/mle/assembly/) · [gbench doctor before and after the author’s fix](checks/doctor/metadata/revision/) · [288 model replies in six answer formats](checks/answers/)

The [Kimi PR author updated the parser](https://github.com/MoonshotAI/Kimi-Vendor-Verifier/pull/40#issuecomment-8020482075) after a paired punctuation report. All 12,960 previous differences disappeared on [both hosts](checks/kimi-fix/). After [our installed-wheel report](https://github.com/google-deepmind/gbench/pull/145#issuecomment-8027025317), the [#145 author changed the dependency filter](https://github.com/google-deepmind/gbench/commit/c6740f09968238a8fd6b0b0f3042463a9e4f8e7e). The revised doctor exited 0 on both hosts without the optional package. A [project member acknowledged the example](https://github.com/google-deepmind/gbench/pull/145#issuecomment-8037207740). We separately checked [test isolation and the four documented diagnostic commands](checks/doctor/metadata/isolation/). After [the next revision](https://github.com/google-deepmind/gbench/pull/145#issuecomment-8038802860), the updated scanner passed with either edition of the guide. A [fellow contributor reproduced a GPT-OSS regression](https://github.com/openai/gpt-oss/pull/319#issuecomment-8021525454) where a final period changes an answer from D to A. [The author fixed it](https://github.com/openai/gpt-oss/pull/319#issuecomment-8029512162). On the [revised grader](checks/abcd/revision/), the 432 misses fell to zero. [An independent rerun](https://github.com/openai/gpt-oss/pull/319#issuecomment-8038013409) confirmed all 576 pairs and 32 focused tests. [A separate wording study](checks/abcd/revision/wording/) found zero changed decisions for 96 standard prompts and 96 prompts with free-form rejection. One prescribed format changed 89 of 96 decisions. [Compare the 55 matched pairs](https://velvet8418.github.io/ai-eval-replays/checks/abcd/revision/wording/).

[![DeepSeek 3FS, 14 structural pairs. Five false successes become reported failures. Seven valid matrices and two already reported failures are preserved.](3fs/placement.png)](3fs/)

**Start with [the five-node case](3fs/).** Every node can meet two peers, but the requested placement requires it to meet four. The original command tries twice, logs both failures and returns success without writing a matrix. The candidate propagates the last error. Two other cases genuinely recover on a third attempt.

The [interactive explorer](https://velvet8418.github.io/ai-eval-replays/) puts all ten studies side by side. Open a row to inspect the values behind it, or download the HTML to use it offline in English or Chinese.

**DeepSeek follow-ups** · [DeepEP logical counts](checks/deepep/) compare 131,072 routing cases and 768 controls on two CPU hosts. [Reordering one token](checks/deepep/orders/) exposed 2,952 cases where two errors cancelled. [DeepSpec integration](deepspec/merge-orders/) checks both merge orders and injects seven writer faults per converter variant. [Five original regression methods](deepspec/combined/) passed 1, 3, 3, 5 and 5 times across the base, two PRs and two complete local merges.

[DeepSpec Parquet limits](deepspec/parquet/) · A one-row request still converted 162 LBPP rows to Python objects. Slicing cut conversion time on small requests across both hosts. Full reads had mixed results. See the real partition, a synthetic scale test and the error behavior that changed.

## 3FS placement experiments

| Question | Result | Reproduce |
|---|---|---|
| [When is an EC layout first possible?](https://velvet8418.github.io/ai-eval-replays/3fs/intersections/retries/) | 374 cases in the first window, 61 in the second and 30 in the third. All 465 have explicit layouts. | [Witnesses and 121 earlier exclusions](3fs/intersections/retries/) |
| [What fits on 127 disks?](https://velvet8418.github.io/ai-eval-replays/3fs/scale/) | 889 five-disk groups cover all 8,001 pairs. Export 12 examples from 123 through 131 disks. | [Native checks and sizes](3fs/scale/) |
| Can an accepted layout violate rows of the returned model? | 91 of 465 supplied layouts had stale rows. The fitted-bound change clears 5,774 violations per formulation on each host. | [Examples and patch](3fs/bounds/) |
| [How long does validation take?](https://velvet8418.github.io/ai-eval-replays/3fs/traffic/) | About 73 s to 32 s for a supplied 127-disk placement. Two Linux runs had median paired ratios of 2.29× and 2.32×. No solver was timed. | [Raw data and patch](3fs/traffic/) |
| Do symmetry settings preserve a caller's disk and group IDs? | Across 1,800 distinct labeled inputs the returned memberships matched the supplied labels. The fixed cells can hold different values from a fresh model. | [Four labelings and 16 batch timings](3fs/compat/labels/) |

The two new patches are independent of the submitted exit-status fix. [Combined checks](3fs/compat/) test all six application orders and replay every layout on Linux and Windows.

**[Explore all 465 automatic 3FS first windows](https://velvet8418.github.io/ai-eval-replays/3fs/intersections/).** Inspect 374 explicit layouts, 72 rectangle contradictions and 19 additional exclusions. Both hosts checked all layouts against the original model in two formulations. In a [separate solver replay](3fs/intersections/) each host made 20 backend calls instead of 44, preserving all 20 successful pairs. [Offline page](3fs/intersections/index.html) · [CSV](3fs/intersections/classifications.csv)

**[Check a downloaded 3FS layout](3fs/intersections/FIRST_USE.md)** with the offline checker. From v0.2.1, use `--layout FILE` and confirm that the output says `"scope": "single"`. A bare filename now fails.

## Upstream work

**Five gbench contributions in v0.8.0** · [#142](https://github.com/google-deepmind/gbench/commit/e235c2c480257d83eafb92facbb4db668044b9b0) covers both LF and CRLF fixtures. [#165](https://github.com/google-deepmind/gbench/commit/b34e567e0cec461a46f2139594c7089b3dd08f31) rejects non-finite histogram counts and advances the stress ITL method to version 4. [#173](https://github.com/google-deepmind/gbench/commit/dcfbbc329e24d92ca7099812cf21c8e2f7ffe36e) independently checks the client timer and server bucket. [Reviews and checks for these three](gbench/merged/). [#217 and #218](gbench/accepted/) prevent silent file replacement and fix paths in generated ToolBench scripts.

| Contribution | What was tested |
|---|---|
| [DeepSeek DeepSpec #100](https://github.com/deepseek-ai/DeepSpec/pull/100) and [#101](https://github.com/deepseek-ai/DeepSpec/pull/101) | [Both merges](deepspec/combined/) produce the same 94-file Git tree and pass all five converter tests. The [writer fault replay](deepspec/merge-orders/) permits same-path retries after all seven simulated failures. |
| [DeepSeek 3FS #539](https://github.com/deepseek-ai/3FS/pull/539) | Report exhausted placement retries. [Two platforms](3fs/) reproduced the same CLI traces. [Bash stopped after both failures](3fs/shell/) even with a prior matrix still on disk. |
| [Gemini Cookbook #1700](https://github.com/google-gemini/cookbook/pull/1700) | Surface decoder errors and [six additional exception paths](gemini/review/). [34 audio fixtures](gemini/) agreed on PCM and CLI outcomes on both platforms. [Merged into main](https://github.com/google-gemini/cookbook/commit/ea5c6bda446263bdba48d19d499cb85cc98c47ff) after [human approval](https://github.com/google-gemini/cookbook/pull/1700#pullrequestreview-6494645842). A [project collaborator tested macOS](https://github.com/google-gemini/cookbook/pull/1700#issuecomment-8028792917). [Our controlled follow-up](gemini/receiver/) isolates receive errors and the unchanged notebook. |
| [DeepMind gbench #142](https://github.com/google-deepmind/gbench/pull/142) | Pin JSONL fixture bytes on Windows. The [98-test file](gbench/windows.md) covers explicit LF and CRLF. [Linux mutation check](gbench/jsonl-linux.md). [Merged](https://github.com/google-deepmind/gbench/commit/e235c2c480257d83eafb92facbb4db668044b9b0). |
| [Microsoft Qlib #2454](https://github.com/microsoft/qlib/pull/2454) | [Pair the peak with its date](checks/qlib/native/). On each host 5,647 wrong dates fell to zero in 23,390 synthetic checks. All 17,737 flags and magnitudes stayed unchanged. |
| [DeepMind gbench #173](https://github.com/google-deepmind/gbench/pull/173) | [Separate client timing from stub buckets](gbench/clock/END_TO_END.md). Four fault injections failed at the intended assertions. Only the test file changed. [Merged](https://github.com/google-deepmind/gbench/commit/dcfbbc329e24d92ca7099812cf21c8e2f7ffe36e). |
| [DeepMind gbench #165](https://github.com/google-deepmind/gbench/pull/165) | [Reject non-finite histogram counts](gbench/itl/). Four focused tests failed on the base and passed on the proposal. Both hosts passed all 216 focused tests on the candidate. [Merged](https://github.com/google-deepmind/gbench/commit/b34e567e0cec461a46f2139594c7089b3dd08f31). |
| [DeepSeek TileKernels #60](https://github.com/deepseek-ai/TileKernels/pull/60) | [Use the recorded timing in the warning](checks/tile/). Disagreements fell from 582 to zero in 2,688 threshold cases. Also verified in 66 pytest sessions per host with simulated accelerator imports. |
| [OpenAI MLE-Bench #169](https://github.com/openai/mle-bench/pull/169#issuecomment-8020162819) | [Initial review](https://github.com/openai/mle-bench/pull/169#issuecomment-7984185781) and [author's replication](https://github.com/openai/mle-bench/pull/169#issuecomment-8019405853). The [extended study](mle/assembly/) checks 21 public reports and all 531,441 synthetic matrices. |

The [earlier local compatibility check](gbench/compat/) combined #165 with the SpecDec changes in #168 and passed 48 selected tests on each host. Adding the two timing cases from #173 brought that to 50/50. The [later run on upstream main](gbench/merged/) covers four complete test files. The two experiments overlap. See [all eleven public observations](checks/) for the separate reviews and their scope.

## Beyond the submitted changes

- [Reading two rankings](mle/assembly/ranking/reading/) · 2,304 API completions on synthetic tasks across four display formats and two output limits. At the higher limit, raw rows scored 44/108 pairs in both orientations. Precomputed prefixes scored 61/108 and used 64.1% fewer holdout tokens.
- [Fresh confirmation](mle/assembly/ranking/reading/confirmation/) · On 108 new pairs, rows scored 25/108 and prefixes 69/108. The 95% paired interval for the difference was +29.63 to +50.93 percentage points. The exploratory bit strings scored 76/108 with 48.4% fewer total tokens than prefixes, with no clear difference in accuracy. [Explore both samples](https://velvet8418.github.io/ai-eval-replays/mle/assembly/ranking/reading/confirmation/). These are model responses to synthetic tables with preprocessing. A deterministic counter can solve the whole task.
- [AIME and GPQA sample counts](checks/gpt-sampling/) · 480 configurations across two open gpt-oss changes, with fake callbacks. A complete route can invoke six model configurations for one requested task.
- [DeepInfer image layouts](checks/parsers/rounding/) · The PR matched its stated scaling convention on 144,662 distinct inputs. Exact initial floors changed 278 layouts, all within budget.
- [DeepInfer measurement windows](checks/deepinfer-window/) · Three upstream examples and 108 local negative controls distinguish a common interval from per-request delivery.

- [3FS solver grid](3fs/grid/) · Two solvers, two hosts and 52 shared configurations. In 416 CLI invocations all 288 output matrices passed independent checks. Each solver showed the same seven silent failures on each host. The submitted fix surfaced all seven.
- [3FS arithmetic precheck](3fs/precheck/) · A **separate local experiment** after #539. On 20 deliberately selected pairs per host the number of real backend calls fell from 36 to 12. All 12 successful pairs still produced valid matrices. This is a count of calls, with no speed estimate.
- [MLE-Bench missing outcomes](mle/sensitivity/) · Of 21 group pairs, four nonzero differences could reverse if the 80 absent cells took arbitrary binary values. A fifth pair started tied and could move either way. Baseline scoring still assigns zero.

- [GPT-OSS CLI output paths](gpt-oss/CLI.md) · The native renderer got 72/72 controlled scores right. Two jobs can still write to the same path. [4,608 synthetic results](gpt-oss/integration/) compare the base, two existing PR snapshots and an independent reference. The reference retained all 1,152 evaluation, model and score associations across eight batches.
- [GPU allocation planning](hardware/BUDGET.md) · The pinned gbench planner and an independent calculation agreed on 1,512 simulated schedules. At a 30-minute certification budget, 196 of 504 cases met the two-endpoint rule. No GPU was used.

## Inspect the comparisons

| Study | Paired evidence | Where the evidence stops |
|---|---|---|
| [DeepSeek 3FS](3fs/) | [32 CLI runs](3fs/results.csv) with HiGHS. Five silent failures became visible in 14 structural pairs. Seven valid matrices per version passed independent checks. | Two additional time-limit probes depend on the host. Existing output files can survive a failed rerun. |
| [DeepSpec](deepspec/) | [24 cases in four variants](deepspec/cases.csv). [#100](https://github.com/deepseek-ai/DeepSpec/pull/100) cut input reads from 33 to 27 on six clean conversions. [#101](https://github.com/deepseek-ai/DeepSpec/pull/101) allowed four repaired inputs to retry in place. | All variants still request a first line when the limit is zero or negative. Shard lookups are local substitutes. |
| [DeepSeek DeepInfer](deepinfer/) | Among 17,600 paired integer decisions, normalizing the minus sign corrected 1,098 false accepts and 2 false rejects. No decision regressed on the grid. | The separate cutoff test still had 2 errors in 8 trials. The 8,800 distinct strings deliberately stress sign handling. |
| [OpenAI GPT-OSS](gpt-oss/) | [34 paired reports](gpt-oss/rows.jsonl). The candidate restored 12 missing scores, removed six spurious zeros and left the other 16 summaries unchanged. | The same display can still denote 0.0 or 0.0004. A custom metric named Score can still duplicate the main label. |
| [OpenAI MLE-Bench](mle/) | [21 pairs of experiment groups](mle/paired.csv) from 21 public reports. Drawing the same competitions for both sides gave a spread of 1.39–2.87 percentage points for the any-medal gap. Drawing independently gave 7.55–7.84 points. | Missing scores and the population of competitions matter. This conditional analysis cannot rank models or predict fresh runs. |
| [Google DeepMind gbench](gbench/) | [19,008 paired decisions](gbench/decisions.jsonl.gz) from 1,056 synthetic scrape pairs. Rejection of non-finite histograms rose from 576/864 to 864/864. Fallback changed 192 passes to failures and 384 failures to passes. | Both versions accepted 24 pairs with both overflow buckets missing. The merged fix changes the stress ITL method from version 3 to 4. |
| [Gemini Cookbook](gemini/) | [34 audio files](gemini/cases.csv) through real FFmpeg. All 28 valid inputs matched direct decoding byte for byte. Four decoder errors reached the CLI after the change. | Two damaged WAVs still returned zero from FFmpeg. The model session and audio device are simulated. |
| [Anthropic Skills](anthropic/) | The highlighted 4/4 winner can show 8/12 correct attempts next to 10/12 on a 3/4 runner-up. The rankings reverse on 504 of 32,640 [three-attempt combinations](anthropic/summary.csv). | The winner is correct. Count vectors are weighted equally. The patch labels units. No Claude calls. |
| [Z.ai GLM-V](glmv/) | Four eligible synthetic answers all received zero before a judge could run. The [template change](glmv/geoquest.patch) let all four reach an exact-prompt local judge. | One scripted score was also zero. The sample checks plumbing in the configured reward system. It does not measure judging quality. |
| [Moonshot AI Kimi](kimi/) | [35 paired BEAM schedules](kimi/runs.csv). On the 26 replacement schedules, 9 partial means were too high, 9 too low and 8 correct. The candidate matched the current-only mean in all 26. | The other 9 probe checkpoint edge cases. Both versions kept stale scores when a legacy checkpoint lacked completion IDs. The judge is a deterministic stub. |

[Single-GPU validation plan](hardware/) · [Replication records](replication.json) · [UTF-8 read-ahead experiment](deepspec/read-ahead/) · [Windows fixture check](gbench/windows.md) · [DSH developer trial and dispatch example](https://github.com/VelVet8418/dsh-verdict-lab/tree/main/first-use)

## Check the records

Download the source ZIP or clone the repository. From its root, use Python 3.11+ with Git 2.28+ on PATH. The gbench source reader uses the standard library’s `tomllib`. Python 3.12.4 was tested on Windows and Linux. [First-use checks and troubleshooting](FIRST_USE.md). Check `python --version` and `git --version` first. If needed, substitute your installed `py -3.12` on Windows or `python3.12` on Linux.

~~~sh
python -I -B -S -X utf8 verify.py
~~~

The audit works offline. It checks the extended solver grid and independently enumerates 120,610 small placements. It reconstructs the Skills comparison counts and checks both native GeoQuest records. It checks the Kimi schedules using exact fractions and exercises the proposed GPU evidence checker with synthetic data. It replays the DeepSpec cases, rebuilds gbench counts from all compressed rows, checks the 3FS traces, independently recomputes MLE-Bench distributions and verifies audio records and patch digests. It also checks the DeepInfer grid against closed-form counts and validates the GPT-OSS table rows. Each study explains how to repeat its full experiment. The original sources, solvers and FFmpeg are only needed for those separate reruns. To regenerate the explorer from the checked-in data, run `python -I -B -S build.py` in the root. Pin the original file bytes when testing the Gemini diff.

The root check also reconstructs the [3FS classification](3fs/intersections/), tests both cycle implementations for multi-cycle partitions, recomputes native shard sizes, checks the placement pages and paired timings, rebuilds the GPT-OSS path expectations and verifies the synthetic hardware schedules. The [written proofs](3fs/intersections/#every-automatic-first-window-through-32-disks), optional C++ sweep, Pyomo assignments and CLI integrations have separate instructions.

**Scope** · 24 December 2026. These are independent, AI-assisted engineering studies. The diagnostics target specific branches. The MLE-Bench analysis uses public grading reports. The [reading](mle/assembly/reading/) and [format](checks/answers/) experiments use synthetic prompts and record finite outcomes. Each scenario counts once across hosts. The results do not estimate incident rates, rank models or measure GPU speed. The two DeepSpec links point to existing contributions. Submitted proposals, observations on other authors' changes and local controls are identified separately. No upstream endorsement is implied.

## 中文摘要

**能源模拟复验**　[墙面读到了屋顶的日照](https://velvet8418.github.io/ai-eval-replays/checks/energy/)　[热泵、遮阳和风电偏航的实测与核验](checks/energy/#中文说明)

重名表头让东墙用上屋顶的受光比例，模拟室温最大相差 1.42 °C。逐时图可切换表头和程序版本，另附热泵零可用性与跨平台偏航拟合记录。

**两份 16.67%**　[从第 8 题开始](https://velvet8418.github.io/ai-eval-replays/checks/same-score/?lang=zh&set=numeric&switch=0&q=8)　[下载单文件](https://github.com/VelVet8418/ai-eval-replays/raw/refs/heads/main/checks/same-score/index.html)　[实测与离线核验](checks/same-score/#中文说明)

换了模型，两份报表都是 2/12，得分题却从 1、7 换成了 8、9。对照每题原文、生成请求数和实际记录的模型标识，再试试 Windows 和更长回答。

**同样的 40 题**　[试试第七道错答](https://velvet8418.github.io/ai-eval-replays/checks/same-forty/?lang=zh&case=6.12.6.0)　[下载单文件](https://github.com/VelVet8418/ai-eval-replays/raw/refs/heads/main/checks/same-forty/index.html)　[来源与离线核验](checks/same-forty/#中文说明)

目标组 A 答对 34 题，B 答对全部 40 题。在另一组里把一道未评分改为真实错答，两个组的主分析分数都不变。用 2,330 组固定回答看本地候选如何复核判决。

**交界处**　[打开六组实测](https://velvet8418.github.io/ai-eval-replays/checks/boundary-notes/?lang=zh)　[下载单文件](https://github.com/VelVet8418/ai-eval-replays/raw/refs/heads/main/checks/boundary-notes/index.html)　[来源与离线核验](checks/boundary-notes/#中文说明)

从跨午夜的浮标记录开始，切换日期处理方式，看看同一笔气压记录会落在哪一天。另有盲文回译、光伏温度、Parquet 回读、月份识别和数学盲文。

[同一个名字，为什么评分不同？](https://velvet8418.github.io/ai-eval-replays/checks/duplex-arguments/?lang=zh)　原版和作者补丁各通过 68 次，逐项检查却有 36 次改变。[核对 Unicode 和评分记录](checks/duplex-arguments/#中文摘要)

[五份报告能拼出几轮评测？](https://velvet8418.github.io/ai-eval-replays/mle/assembly/multiseed/?lang=zh)　[复算 1,554 条公开结果](mle/assembly/multiseed/#中文摘要)　[用 Inspect AI 回读 144 项评分](checks/parser-replays/inspect/#中文摘要)

**12 月 28 日**　[复跑一项](FIRST_USE.md)　[四份 gbench 补丁的组合验证](gbench/signals/)　[两份已合入的 Cookbook 修复复验](checks/cookbook-merged/)

- [一本书，还是两本书？](https://velvet8418.github.io/ai-eval-replays/checks/drop-spans/?lang=zh) 将验证集首个参考答案原样送回，切换评分器后有 559 条失分。另用 144 条合成书单问答比较不同格式能否保留书名边界。[记录与限制](checks/drop-spans/)
- [换一换提交行序](https://velvet8418.github.io/ai-eval-replays/checks/uw-order/?lang=zh) 两张合成切片的类别全错时，原版仍有 24 种行序得满分。按标识与类别配对后，576 种顺序都得 0.6。[实测](checks/uw-order/)
- [只加一个句号](https://velvet8418.github.io/ai-eval-replays/checks/xquad-hi/?lang=zh) 在印地语参考答案末尾追加句号后，原版 0 条精确匹配，提案 1,190 条匹配。[实测](checks/xquad-hi/)
- [平均分没变，哪些题改判了？](https://velvet8418.github.io/ai-eval-replays/checks/aime-tail/?lang=zh) 提案初稿每组 48 道得分、48 道失分，两次作答至少答对一次的比例可以向任一方向变动。[实测](checks/aime-tail/)

本人提交的 [gbench #276](https://github.com/google-deepmind/gbench/pull/276) 仅修改四个测试文件。原来会直接终止 Windows pytest 的 7 个测试已在两端各换序运行 10 轮，每轮全过。[原有失败和限制](gbench/signals/)均保留。其他项目的提案与合并归原作者。

**DeepInfer #437 后续**　[草稿还能得分吗？](https://velvet8418.github.io/ai-eval-replays/checks/aime-tail/revision/?lang=zh) danishbhi29 根据上面的例子调整了规则。432 次草稿误给分降到零，另 1,296 条对照逐条不变。[双端实测](checks/aime-tail/revision/)

**ONNX Runtime**　[末尾的数从哪里来？](https://velvet8418.github.io/ai-eval-replays/checks/ort-output/?lang=zh) 把普通填充从 0 改成 1，参考结果末位从 0 变为 1。选择任意位置就能查看它收到的输入贡献。[204 个一维小模型的 CPU 实测](checks/ort-output/)

**DeepSeek 3FS**　[一个线程在等，另一个能继续吗？](https://velvet8418.github.io/ai-eval-replays/3fs/fsync/?lang=zh) 在模拟等待结束前，原版的同伴线程有 0/24 次发出了确认，nautaa 的 #566 提案有 24/24 次。重新编译后结果一致。只测了绑定片段，没有测真实存储速度。[两轮记录与复跑方法](3fs/fsync/)

**12 月 27 日**　[四道题答对两题，为什么会得到 66.67%？](https://velvet8418.github.io/ai-eval-replays/gbench/v080/?lang=zh)　[下载离线演示](https://github.com/VelVet8418/ai-eval-replays/raw/refs/heads/main/gbench/v080/index.html)　[复验记录与限制](gbench/v080/#中文摘要)

这次向 gbench 分别提交了三份修改。[#245](https://github.com/google-deepmind/gbench/pull/245) 拦截缺失的答题记录，[#246](https://github.com/google-deepmind/gbench/pull/246) 保留多模型、多格式结果的来源，[#247](https://github.com/google-deepmind/gbench/pull/247) 修正测试替身读取 Windows 盘符的方式。另有 [OpenAI Cookbook #3849 独立复核](checks/realtime-counts/)、[248 次模型读表实验](checks/trace-reading/)和 [DeepInfer、GPT-OSS、Kimi 的独立复验](checks/parser-replays/#中文摘要)。

**12 月 25 日**　[两份 gbench 投稿与复验记录](checks/dec25/#中文摘要)。#217 在落盘前拦截 90 个冲突计划，30 个正常对照均保留。#218 处理 Windows 测试路径。另外核对了 3FS 目标分支更新和 seratch 已合入的 OpenAI Agents JS 修复。

**已合入 6 份 PR**　Google DeepMind gbench 的 [#142、#165、#173](gbench/merged/) 分别覆盖 Windows 换行、异常直方图计数和计时测试。[#217 和 #218](gbench/accepted/#中文摘要) 修复输出重名和生成脚本中的路径问题。五份均已进入 v0.8.0。Google Gemini Cookbook [#1700](https://github.com/google-gemini/cookbook/pull/1700) 修复音频命令的错误退出。另由 Jass-pvt 提交的 [gbench #145 已合入](checks/doctor/metadata/merged/)。我们提供了安装复现，合入后双端 20 次诊断均通过。项目成员已在评审中[确认安装包的复现案例](https://github.com/google-deepmind/gbench/pull/145#issuecomment-8037207740)。

[固定版 v0.4.0](https://github.com/VelVet8418/ai-eval-replays/releases/tag/v0.4.0) 包含主包、3FS 与 xAI 补充包和校验值。发布后新增的 [Optax 复验](checks/plateau/revision/)单独保存在主线。作者采纳建议，旧版新增的 16 个误判全部消除。另用 1,344 个阈值邻点检查了负数指标的舍入。

[Claude Agent SDK #1691](checks/timestamps/sdk/) 在 Windows 和 Linux 分别用四个代码版本做对照。修订版的两个测试文件在两端均通过 188/188。用同样的三项新增回归测试对比，通过数从 1 项增至 3 项。首条日期无效、下一条有效时，精简读取和内存摘要对创建时间的处理原本就有区别。

[GPT-OSS 否定句实测](checks/abcd/revision/wording/)中，普通提问和自由解释各 96 条，两版判定均无变化。指定排除句以 Answer 开头时，89 条判定变化。[逐一检查 55 个严格配对样例](https://velvet8418.github.io/ai-eval-replays/checks/abcd/revision/wording/)可区分题目得分和原答案保留率。[3FS 的 Bash 复验](3fs/shell/)另确认，即使旧矩阵还在，求解失败也能让后续命令停止。

[首次使用与验收记录](FIRST_USE.md)提供 Windows 和 Linux 复测命令，支持按固定版本下载并核对 GPT-OSS 与 DeepInfer 源码。新一轮 [DeepInfer #424 复验](checks/parsers/rounding/)中，144,662 组独立输入的最终缩放都符合作者测试采用的定义。改为精确初始上限后，278 组布局变化，两版均未超预算。

12 月 24 日更新了[四份投稿与十一条实测反馈](checks/)。DeepMind gbench #165 处理异常计数，DeepSeek TileKernels #60 让耗时警告与记录一致。[Qlib #2454](checks/qlib/native/) 把 5,647 个峰值日期错配降到 0，[gbench #173](gbench/clock/END_TO_END.md) 独立核对客户端计时与服务端分桶。[与 #168 的联合测试](gbench/compat/)在两端各通过 48 项，再加入 #173 的两项后各通过 50 项。[gbench #145 原作者修订后](checks/doctor/metadata/revision/)，核心安装不再误报缺少可选包。Kimi 作者已提交修复，[全角标点复测](checks/kimi-fix/)从 1,440 提高至 14,400 项正确。另一位贡献者也复现了 GPT-OSS 的句末标点问题。可在[交互页](https://velvet8418.github.io/ai-eval-replays/mle/assembly/)改变缺行位置，观察 MLE-Bench 均值和标准误，或查看[智谱 288 条实测](checks/answers/)中格式对评分的影响。

[在线查看十项研究](https://velvet8418.github.io/ai-eval-replays/)，也可[下载双语互动页](https://github.com/VelVet8418/ai-eval-replays/raw/refs/heads/main/index.html)，用浏览器在本地打开。单文件只含十项研究。离线访问缺行试算、排名和路由页面时，请[下载并解压完整仓库](https://github.com/VelVet8418/ai-eval-replays/archive/refs/heads/main.zip)。

**两次验证预处理的作用**　[交互查看](https://velvet8418.github.io/ai-eval-replays/mle/assembly/ranking/reading/confirmation/)两批独立的 108 对题目。每对左右对调后，两个方向均答对才得分。输出上限为 2,304 时，第一批从 44 对提高到 61 对，[第二批](mle/assembly/ranking/reading/confirmation/)从 25 对提高到 69 对。第二批预取前缀后少用 60.3% 的 token。紧凑位串为 76 对，尚无法确定比前缀更准。这只衡量特定模型读合成表格的表现。

**协助已有作者**　[GPT-OSS 作者修正了句末标点](https://github.com/openai/gpt-oss/pull/319#issuecomment-8029512162)。复验原有 576 对构造输入，误选 432 → 0。[另一位参与者复验](https://github.com/openai/gpt-oss/pull/319#issuecomment-8038013409)也得到 576 对全部正确、32 项测试全过。另有 48 条已收集的指定排版回复，字母提取正确数 0 → 48。对 [Answer 开头的否定句](checks/abcd/revision/)另列对照。DeepEP [原作者确认了全本地样例的作用](https://github.com/deepseek-ai/DeepEP/pull/864#issuecomment-8029397981)。

**DeepSeek 追加复验**　[DeepEP](checks/deepep/) 单个逻辑域关闭多重归约且忽略本地流量时，原计数仍可能多出一条跨域行。补丁在 131,072 组网格及 768 组额外对照上均符合参考值。[手动移动掩码](https://velvet8418.github.io/ai-eval-replays/checks/deepep/orders/)可观察开启多重归约时两种偏差如何相互抵消。[DeepSpec](deepspec/merge-orders/) 转换器的两种三方合并顺序得到相同源码，均通过 7 种模拟写入故障后的同路径重试。[完整工作树对照](deepspec/combined/)还确认两种合并均有 94 个文件，原始五项测试在基线、两份单独投稿和两种合并下依次通过 1、3、3、5、5 项。

[DeepSpec 读取 Parquet](deepspec/parquet/)　真实 LBPP Python 文件共 162 行。三种读取方式在每端各通过 167 个上限的输出检查。只取 1 或 16 行时，先读全表再切片在两端都更快。全量读取没有稳定提速，两个实验方案都会改变部分合成错误的触发条件。

**3FS 交互实验**　[最早可行窗口](https://velvet8418.github.io/ai-eval-replays/3fs/intersections/retries/)给出了 465 份布局，首轮、第二轮、第三轮各有 374、61、30 种首次可行。[123 至 131 盘](https://velvet8418.github.io/ai-eval-replays/3fs/scale/)可查任意盘对、下载分组及矩阵。[356 对计时](https://velvet8418.github.io/ai-eval-replays/3fs/traffic/)中，127 盘已有布局的完整校验在两轮 Linux 测量中由约 73 秒降至 32 秒，未测求解时间。

[约束修复](3fs/bounds/README.zh-CN.md)让样本中 91 份布局的 5,774 条过期约束全部恢复一致。[计时补丁](3fs/traffic/README.zh-CN.md)单独优化盘对统计。两份候选都没有提交上游。[组合实验](3fs/compat/)验证了它们与 #539 的全部六种应用顺序。[编号对照](3fs/compat/labels/README.zh-CN.md)检查 1,800 个不同的带编号矩阵，另列同一批工作在四种并行度下的 16 次计时。

**[3FS 分组交互页](https://velvet8418.github.io/ai-eval-replays/3fs/intersections/)**。逐一检查 3 到 32 盘的 465 种自动首轮参数，374 种有完整分组，72 种由矩形计数排除，另 19 种有单独证明。Windows、Linux 各核对 14,127,796 条原模型约束。[独立求解对照](3fs/intersections/)中每端 32 对运行，实际后端调用从 44 次减至 20 次，20 对有解结果全部保留。该预检未包含在 #539 中。

先看 [3FS 第 1 组](3fs/results.csv)。五个节点中，每个节点最多和两个同伴配对，却要求覆盖四个同伴。原命令两次求解都失败，没生成矩阵，退出码仍为 0。改动只在用尽重试机会后抛出最后一次错误。另两组直到第三次才找到解，改动前后都能正常输出。

- [3FS 扩测](3fs/grid/) 在两个平台各跑 208 次，两个求解器各有 7 组退出码从 0 改为 1。[独立预检](3fs/precheck/) 每端 20 对运行，求解器调用从 36 次降为 12 次，12 对有解用例全部保留。预检不在 #539 中，调用次数不能折算成加速比。
- [DeepSpec](deepspec/) 对照公开的两份 PR、共同基线和本地组合。一个避免越过正数上限继续读，另一个让失败后可以原地重试。
- [DeepInfer](deepinfer/) 对 8,800 条不同格式的整数各比对两个参考答案，纠正 1,098 次误收和 2 次误拒。另测的 8 条截断样例仍有 2 次误收。
- [OpenAI GPT-OSS](gpt-oss/) 在 34 组真实渲染对照中补回 12 处漏显的主分数，去掉 6 处把缺失值显示为零的情况，16 组保持不变。另测[命令行保存和汇总](gpt-oss/CLI.md)，72 次合成测评在写盘前都显示正确，仍有同名文件覆盖。[四版本对照](gpt-oss/integration/)共写入 4,608 条逻辑结果。
- [OpenAI MLE-Bench](mle/) 复算了 21 份公开评分报告。固定原有三次运行，比较两个实验时，是否抽到同一组比赛会显著影响估计的波动范围。缺失项按零计与只保留双方记录都齐全的比赛，最大差异为 6.01 个百分点。两种口径覆盖的比赛不同。[缺失值敏感性分析](mle/sensitivity/) 另给出固定 75 题时的界限。
- [gbench](gbench/) 在 Windows、Linux 各跑两轮，逐条结果摘要一致。错误的计数可能使判定偏严，也可能使它偏松。另有一份独立的[换行测试](gbench/windows.md)。[单卡预算推演](hardware/BUDGET.md)用合成时钟复核了 1,512 个排程，尚无 GPU 实测。
- [Gemini #1700 已经合入主线](https://github.com/google-gemini/cookbook/commit/ea5c6bda446263bdba48d19d499cb85cc98c47ff)。[脚本](gemini/)能把解码器报告的失败传给调用者。[追加修订](gemini/review/) 又让 6 条异常路径正确返回 1。只看退出码仍会漏掉两个截断的 WAV。[接收异常对照](gemini/receiver/)另测了 Notebook，测试使用模拟会话。[项目协作者的 macOS 结果](https://github.com/google-gemini/cookbook/pull/1700#issuecomment-8028792917)单独列出。我们的复验没有连接线上模型或物理音频设备。
- [Anthropic Skills](anthropic/) 按通过题数选优，表格按答对次数计分。每题三次时，四道题共有 32,640 对等权组合，其中 504 对排序反向。选优本身正确。
- [智谱 GLM-V](glmv/) 的 GeoQuest 提示词校验和格式化字段不一致。4 个合规答案都在调用裁判前变成零分。修正后都进入了本地模拟裁判，其中一次预设得分确实为零。
- [Kimi](kimi/) 的 26 组限量续跑中，原版 9 组均分偏高、9 组偏低、8 组相等。另 9 组诊断保留旧记录缺少标识时仍会混入过期分数的例子。

[Google DeepMind gbench #142](https://github.com/google-deepmind/gbench/pull/142) 已[合入主分支](https://github.com/google-deepmind/gbench/commit/e235c2c480257d83eafb92facbb4db668044b9b0)，修复 Windows 下测试文件换行与预期摘要不一致的问题。直方图实验单独记录。3FS、Gemini 的两份修改和 OpenAI MLE-Bench #169 的独立复核见[上游记录](#upstream-work)。[单卡计划](hardware/) 提议申请一张 80 GB 级 GPU，最多四个 GPU 小时。目前只用合成记录测过校验程序。

从 v0.2.1 起，[下载的单份布局](3fs/intersections/FIRST_USE.md)可用 `layouts.py --layout 文件名` 单独验证。输出中 scope 应为 single。初筛表的 open 只说明第一步没有排除该项，完整结论见[最终分类表](3fs/intersections/classifications.csv)。

上面的命令可离线核对数据。完整实跑方式见各项目目录。本轮聚焦 CPU 侧的结果可信度。这里的数字不能用来估算 GPU 性能或生产事故率。
