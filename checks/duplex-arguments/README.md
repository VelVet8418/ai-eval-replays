# When the pass count hides 36 changed outcomes

[Try a different spelling](https://velvet8418.github.io/ai-eval-replays/checks/duplex-arguments/?lang=en) · [Save the single-file explorer](https://github.com/VelVet8418/ai-eval-replays/raw/refs/heads/main/checks/duplex-arguments/index.html) · [中文摘要](#中文摘要)

Both the base and the proposed matcher passed **68 of 128** constructed single-turn tasks. In a row-by-row comparison, **18 started passing and 18 stopped passing**. The headline count hides all 36 changes.

[gopichandchalla16 reported Cookbook #3888](https://github.com/openai/openai-cookbook/issues/3888) and wrote the [proposed fix and three new cases](https://github.com/gopichandchalla16/openai-cookbook/commit/829cee1ba7edbd71893ded11305e6148c49a451b). This independent check puts that matching file and the same test file into the [69070df voice evaluation tree](https://github.com/openai/openai-cookbook/tree/69070df1f175e70b402df43ce0de7c936c565351/examples/audio/duplex_voice_agent_evaluation). The original matcher is byte-identical to the file in the issue and the proposal's parent. The local control adds one normalization step before case folding. It is an experiment, with no upstream status.

## Three separate comparisons

| Per host, counting repeated inputs once | [Base](main.json) | [Proposal](proposal.json) | [Local control](control.json) |
|---|---:|---:|---:|
| Tests passed in the two selected files | 39 / 42 | 42 / 42 | 42 / 42 |
| Canonically equivalent pairs matched | 2,004 / 16,310 | 16,298 / 16,310 | 16,310 / 16,310 |
| Constructed mark contrasts distinguished | 0 / 60 | 60 / 60 | 60 / 60 |
| Single-turn tasks passed | 68 / 128 | 68 / 128 | 80 / 128 |

A higher task pass count can mean either fewer missed matches or more mistaken matches. The paired results below help distinguish them. These fixtures do not measure speech recognition or accuracy in production.

### One remaining example

Both strings in this extra example normalize to U+1FB4. The proposal folds the case first. That turns U+0345 into a letter before it can be reordered relative to the accent. The two folded strings normalize to different spellings.

~~~python
from unicodedata import normalize
from shared.grading.matching import expected_arguments_match

a, b = "\u03b1\u0345\u0301", "\u03b1\u0301\u0345"
assert normalize("NFC", a) == normalize("NFC", b) == "\u1fb4"
print(expected_arguments_match({"item": a}, {"item": b}))  # False on 829cee1
~~~

The [local control](rerun.py) uses `normalize("NFC", normalize("NFD", text).casefold())` before the proposed character filter. This directly checks preservation of canonical equivalence. It does not resolve the policy for every pair of different strings.

For a larger test, the [probe](probe.py) reads the first three columns of each of 19,074 rows in [Unicode 15.0 NormalizationTest.txt](https://www.unicode.org/Public/15.0.0/ucd/NormalizationTest.txt). It forms pairs within each row, omits identical strings and deduplicates unordered pairs. It checks both directions through a dictionary inside a list. All twelve misses on the proposal contain U+0345. The extra Greek example above is separate from that file. We did not use the compatibility columns as a requirement.

The 60 contrasting pairs use six base letters and five marks per letter, giving ten pairs per group. They remain distinct after canonical case folding. They are a mechanism check, without claiming that every combination is a word.

### Following a grade through the evaluator

In the [16 pairs](examples.json) the alternative can appear independently in a generated argument, an execution record or a final state. The other locations keep the original value. Row indices 0–7 use bits 4, 2 and 1 for those locations. Each result stores four flags in the order `[argument, execution, state, task]`.

| Placement of `CAFE\u0301!` for `Café` | Base | Proposal |
|---|---|---|
| Nowhere | 1 1 1 1 | 1 1 1 1 |
| Generated parameter only | 0 1 1 1 | 1 1 1 1 |
| Completed execution only | 1 0 1 0 | 1 1 1 1 |
| Final state only | 1 1 0 0 | 1 1 1 1 |
| All three | 0 0 0 0 | 1 1 1 1 |

The shared CRAWL and WALK scoring function ran once per combination. In these fixtures, execution and state determined the final strict task assessment. A parameter mismatch by itself could coexist with a passing task. The output came from the serialized result as well as the dimension grades. The assistant reply, completion timing, tool name and completed status stayed fixed.

Across the proposal and base, 50 tasks passed both times and 42 failed both times. Six pairs changed their matching result. The Latin, Hangul and Japanese examples gained six passes each. Telugu, Devanagari and Hebrew lost six each. The two additional Greek pairs account for twelve new passes under the control.

In a separate set of 32 RUN cases per version, the same observed argument was either required or prohibited. The records store `[initial pass, matched calls, prohibited calls, final pass]`. We ran `build_result`, `grade_procedure` and `apply_procedure_grade` with no required state, critical procedure or semantic judge. In that setup preferred tool matches affect counts, and all 16 final required-tool cases pass. Changing a prohibited match changes the final outcome. Do not generalize this behavior to tasks that require a particular application state.

## Reproduce

The standard-library check validates the ordered decision vectors, reconstructs the small comparison grid and verifies each stored transition. It uses the recorded digests for the large corpus. Recomputing those decisions requires the external source file. The negative controls include two order swaps that preserve totals.

~~~sh
python -I -B -S -X utf8 verify.py
python -I -B -S -X utf8 test_offline.py
python -I -B -S -X utf8 build.py --check
~~~

To rerun the sources, use a fresh Python 3.12.4 environment. Review third-party code before executing it. The dependency versions are from the upstream `uv.lock`. Both recorded installations checked wheel hashes from that file. [Source pins](inputs.json) and [host fingerprints](hosts.json) identify the inputs and observations.

~~~sh
python -m pip install --only-binary=:all: -r requirements.txt
python -I -B -X utf8 rerun.py --fetch
~~~

The helper checks 66 Git blobs and the Unicode file before running in temporary directories. It compares the resulting JSON byte for byte. Alternatively, use `--sources DIR` with `live/` and `proposal/` containing the pinned repository paths and `NormalizationTest-15.0.0.txt` alongside those two directories. Use `--site DIR` for a separate trusted package directory. No voice session, audio file, provider or semantic model was used. The probe raises on Python connection attempts. This check does not isolate third-party code at the OS level.

## 中文摘要

[打开演示](https://velvet8418.github.io/ai-eval-replays/checks/duplex-arguments/?lang=zh) 后先选「只改生成参数」。在这个单轮任务里，原版参数核对失败，执行记录和最终状态仍满足要求，任务判定通过。再勾选「实际执行」，原版任务才变为未过。16 组输入各放在 8 种位置，原版和作者补丁都通过 68 次，但有 18 次从通过变成未过，另有 18 次反过来。

gopichandchalla16 的补丁把 16,310 对等价写法的匹配数从 2,004 提到 16,298。剩下的 12 对都包含 U+0345。本地对照先按 NFD 分解并重排附加符号，再折叠大小写，补齐全部 12 对。另测的 60 对不同写法仍然能够区分。复验使用固定对话和合成工具记录，未调用真实音频或语义裁判。

Independent replay by VelVet8418 with OpenAI Codex, 27 December 2026. [Source acknowledgments](../../NOTICE.md)
