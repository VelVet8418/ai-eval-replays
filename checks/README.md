# Reproducing changes across Windows and Linux

**27 December, voice grading** · [Cookbook #3888, from spelling to task verdicts](duplex-arguments/) · [Compare 16 pairs in eight placements](https://velvet8418.github.io/ai-eval-replays/checks/duplex-arguments/?lang=en)

**27 December follow-up** · [Five multi-seed reports](../mle/assembly/multiseed/) · [Inspect AI verification](parser-replays/inspect/) · [DeepInfer question](https://github.com/deepseek-ai/DeepInfer/pull/436#issuecomment-8114505270) · [AIME score comparison](https://github.com/openai/gpt-oss/pull/369#issuecomment-8114507822)

**27 December** · [Three separate gbench PRs and a bilingual explorer](../gbench/v080/) · [Cookbook #3849 CSV counts](realtime-counts/) · [A controlled reading exercise](trace-reading/) · [DeepInfer, GPT-OSS and Kimi scoring checks](parser-replays/)

**24 December archive** · Four submitted changes and eleven independent review notes have a public record below. **The Kimi PR author [confirmed the example and updated the parser](https://github.com/MoonshotAI/Kimi-Vendor-Verifier/pull/40#issuecomment-8020482075).** On the author's new revision, [all 14,400 fullwidth answers](kimi-fix/) matched the intended letter, up from 1,440. A [second participant reproduced the GPT-OSS example](https://github.com/openai/gpt-oss/pull/319#issuecomment-8021525454) despite all 25 focused tests passing.

The [checks verifier](verify.py) includes the updated GLM-V parser. The [repository verifier](../verify.py) also runs the DeepEP counter and permutation studies. Preserve the parent directories for those checks.

## Submitted patches

Two of these four changes have merged. [Compare the three accepted gbench patches](../gbench/merged/), including the earlier Windows fixture change.

| Upstream proposal | Reproduction and limits |
|---|---|
| [Microsoft Qlib #2454](https://github.com/microsoft/qlib/pull/2454) | [23,390 checks](qlib/native/) on the full checker script. Date errors fell from 5,647 to 0. Alert counts and magnitudes stayed unchanged. |
| [Google DeepMind gbench #173](https://github.com/google-deepmind/gbench/pull/173) | [Separate client and server checks](../gbench/clock/END_TO_END.md). The revised test caught four injected faults on each host, with no production diff. [Merged](https://github.com/google-deepmind/gbench/commit/dcfbbc329e24d92ca7099812cf21c8e2f7ffe36e). |
| [Google DeepMind gbench #165](https://github.com/google-deepmind/gbench/pull/165) | [1,056 pairs of scrapes](../gbench/itl/) gave 19,008 decisions. Rejecting non-finite counts switched 192 passes to failures and 384 failures to passes. The [merged fix](https://github.com/google-deepmind/gbench/commit/b34e567e0cec461a46f2139594c7089b3dd08f31) advances the stress ITL method to version 4. |
| [DeepSeek TileKernels #60](https://github.com/deepseek-ai/TileKernels/pull/60) | [2,688 synthetic timings](tile/) reproduced 582 warning mismatches near the thresholds. The proposed change removed all 582 without changing recorded values or exits. Each host also ran 66 pytest sessions with accelerator imports stubbed. |

## Standalone reproductions

These additional studies have no new upstream submission here. [Testing #165 with #168 and #173](../gbench/compat/) reproduced the 19,008 decisions across three comparisons on each host. [GPT-OSS sample counts](gpt-sampling/) follows both individual changes through a local composition. [DeepInfer window accounting](deepinfer-window/) checks a proposed measurement against per-request receipts. [Reading rankings](../mle/assembly/ranking/reading/) uses synthetic pairs to isolate presentation and truncation effects.

## Independent checks on other contributors' PRs

| Published observation | Evidence and remaining questions |
|---|---|
| [OpenAI MLE-Bench #169](https://github.com/openai/mle-bench/pull/169#issuecomment-8020162819) | [21 public reports](../mle/assembly/) give two E02 results depending on file order. With the original paths both treatments give 62%. The [interactive matrix](https://velvet8418.github.io/ai-eval-replays/mle/assembly/) explores a missing row versus a recorded failure. |
| [OpenAI GPT-OSS #319](https://github.com/openai/gpt-oss/pull/319#issuecomment-8020857349) | [432 of 576 pairs](abcd/) switched to a rejected letter after a terminal mark. [The author revised the pattern](https://github.com/openai/gpt-oss/pull/319#issuecomment-8029512162). [Both hosts reproduced the fix](abcd/revision/) for all 432 cases. [Another contributor](https://github.com/openai/gpt-oss/pull/319#issuecomment-8038013409) reproduced the revised 576/576 result. [384 new responses](abcd/revision/wording/) show a difference under one prescribed rejection layout. Standard and free-worded prompts each had zero changed decisions. |
| [Google DeepMind gbench #145](https://github.com/google-deepmind/gbench/pull/145#issuecomment-8027025317) | [Full wheel installs](doctor/metadata/WHOLE.md) passed `uv pip check` on both hosts. The doctor exited 1 when an optional extra was absent and 0 after adding that one package. A compound marker made the installed check select 11 requirements for a 10-dependency core. [After the PR author’s fix](doctor/metadata/revision/), the core-only CLI returned 0 on both hosts. [The reviewer credited the report](https://github.com/google-deepmind/gbench/pull/145#issuecomment-8037207740). [Test isolation and four CLI checks](doctor/metadata/isolation/). |
| [Google DeepMind Optax #1950](https://github.com/google-deepmind/optax/pull/1950#issuecomment-8020857192) | [The initial check](plateau/) found 154 corrections and 16 regressions. [The author revised the threshold](https://github.com/google-deepmind/optax/pull/1950#issuecomment-8035260274). The [replay of b93a252](plateau/revision/) retained all 154 corrections and fixed those 16. A separate sweep isolates rounding when the metric is negative. |
| [Anthropic Claude Agent SDK #1691](https://github.com/anthropics/claude-agent-sdk-python/pull/1691#issuecomment-8020857367) | The PR handled [eight real Windows conversion errors](timestamps/). All 13 Linux local results and 13 explicit UTC controls on each host stayed unchanged. [The SDK and its two session test files](timestamps/sdk/) passed 188/188 at the PR revision on each host. The same three new tests went from 1/3 to 3/3. |
| [Microsoft ONNX Runtime #34820](https://github.com/microsoft/onnxruntime/pull/34820#issuecomment-8020420260) | [Symbolic shape matches](gathernd/) rose from 360 to 600 out of 600 models. All CPU values matched NumPy. Only the Python shape method was swapped. |
| [Microsoft Qlib #2388](https://github.com/microsoft/qlib/pull/2388#issuecomment-8022046407) | [284 of 1,100 cases](qlib/) paired a peak with an earlier date on both main and the PR. A separate control kept the 936 flags and magnitudes. This predates the PR. |
| [DeepSeek DeepEP #864](https://github.com/deepseek-ai/DeepEP/pull/864#issuecomment-8022933357) | [131,072 CPU comparisons](deepep/) found 60,464 mismatches on the base and zero on the head. With multiple reduction off, ignoring local traffic could add a row in a single domain even without masks. [The author acknowledged the all-local example](https://github.com/deepseek-ai/DeepEP/pull/864#issuecomment-8029397981). [Reordering tests](deepep/orders/) isolate the other path. No bandwidth measurement. |
| [DeepSeek DeepInfer #424](https://github.com/deepseek-ai/DeepInfer/pull/424#issuecomment-8020422874) | On a [49,152-case grid](parsers/), layout differences from exact arithmetic dropped from 1,379 to 12. [Separating the two rounding steps](parsers/rounding/) confirmed the PR follows the convention in its tests. Using exact initial floors changed 278 of 144,662 distinct layouts within budget. |
| [Kimi Vendor Verifier #40](https://github.com/MoonshotAI/Kimi-Vendor-Verifier/pull/40#issuecomment-8020425172) | [ASCII and fullwidth pairs](parsers/) diverged on 12,960 cases. The [author's fix](kimi-fix/) closed that gap. All 720 bare-letter controls still passed. |
| [Z.ai GLM-V #299](https://github.com/zai-org/GLM-V/pull/299#issuecomment-8020857207) | All [540 malformed comparisons](parsers/chart/) switched from direct full credit to fallback on the [author's revision](parsers/chart/revision/). Two identical strings still short-circuit. |

## Additional experiments

- [A single set of 288 GLM-5.3-Flash replies](answers/) tested how six parsers handle six answer layouts. 287 matched the requested layout, 286 selected the right letter and 284 filled every field correctly. Preserving a stated letter and choosing a correct answer are different tests.
- [xAI Python SDK #279 and #286](stream/) together preserved 768 synthetic prefix reads. The [144-prefix control](stream/recovery.py) isolates role recovery. It remains unclear whether later chunks can omit the role in production.
- [Gemini Cookbook #1646](audio/) retained the expected bytes in all 252 synthetic queue traces. A single dequeue can deliver up to eight times the data of the comparison example. This test used the real SDK message type and no playback device.
- [An earlier gbench doctor snapshot](doctor/) reached later checks in 28 of 36 simulated import scenarios. A local control continued in all 36.

## Recheck the evidence

From the repository root, run the following offline check. The root [verify.py](../verify.py) also covers gbench and MLE-Bench. Python 3.12.4 was used on both platforms.

~~~sh
python -I -B -S -X utf8 checks/verify.py
python -I -B -S -X utf8 checks/plateau/revision/verify.py
~~~

[Platform records](platforms.json) and [additional comparisons](independent.json) identify matching observations and documented OS differences. Hashes cover parsed JSON serialized with Python's default `json.dumps(value, sort_keys=True).encode()`, or the exact bytes for doctor and Qlib. Each script identifies its input. Use separate environments for native reruns because the pinned dependencies differ. Recounting saved observations does not call a model or re-run the entire upstream test suite.

Count a fixture once across hosts. The synthetic cases target specific branches. They do not estimate production frequencies or model quality. These independent checks used OpenAI Codex. [Sources and changes](../NOTICE.md).

## 中文摘要

12 月 27 日另有 [gbench 三份独立投稿和交互演示](../gbench/v080/#中文摘要)、[OpenAI Cookbook 原作者补丁复验](realtime-counts/)、[模型读表实验](trace-reading/)和[四份解析改动的复验](parser-replays/#中文摘要)。

[Optax 作者采纳了正数用例](https://github.com/google-deepmind/optax/pull/1950#issuecomment-8035260274)，并在修订中补了回归测试。两端的[固定样例与阈值邻点](plateau/revision/)分开复核。原先的 16 个新增误判全部消除，另有一组负数输入揭示了中间舍入的问题。

四份独立改动已提交，另有十一处在其他作者的 PR 下提供实测。Kimi 作者根据反馈更新了解析器，双端复验的全角差异从 12,960 降至 0。GPT-OSS 的句号问题已获另一位参与者独立复现。智谱 GLM-V 作者更新下划线规则后，双端复验的原有 540 对输入都转入回退分支。Qlib 的日期问题在主线已经存在，已在 #2454 独立提交修复。[gbench #165 和 #173 均已合入](../gbench/merged/)，后者只改测试。[#145 的完整安装对照](doctor/metadata/WHOLE.md)显示，旧版在未启用可选功能时多选了一项。[原作者修改后](doctor/metadata/revision/)，两端都只选中 10 项，诊断通过。另附[测试隔离和文档诊断复验](doctor/metadata/isolation/)。讨论中的复现、作者修复和主线合并分别记录。

288 条模型输出在两台机器上复评，同一份回答只计一次。另有 xAI 分块、Gemini 音频队列和 gbench 环境检查三项探索，适用条件见各目录。
