# Can a model spot a missing answer?

The [gbench merge experiment](../../gbench/v080/) checks trace counts directly in software. This separate reading exercise asks whether a model can identify a missing trace in a short synthetic record. It has no role in scoring gbench, and no gbench run or private text was sent to a model.

## What changed

Each `1`, `0` or `X` represents a saved attempt. `X` is unscored. The task is to emit `C` when the trace list has its declared length and `M` otherwise. The reported accuracy is always correct for the scored items in the list. The deterministic rule `len(traces) == total` gets every label right.

| Input per request | Maximum output tokens | Raw traces | Saved count last | Saved count next to total |
|---|---:|---:|---:|---:|
| Six records, exploratory | 200 | 56 / 96 | 53 / 96 | — |
| One record, new lengths | 32 | 34 / 36 | 33 / 36 | 34 / 36 |
| Same single records, budget follow-up | 256 | 36 / 36 | 36 / 36 | 36 / 36 |

All 248 requests returned HTTP 200. The reported model was `glm-5.3-flash` with temperature 0.1 and thinking requested off. Counts in the table include invalid or truncated responses in the denominator.

**Six at once.** The [pilot](pilot.json) used 48 inputs twice in different orders. The two arms used the same batches. Of 16 requests per arm, three raw responses and one counted response failed the exact six-letter format. All six positions in each unusable response count as invalid. For raw / counted, the remaining errors were 8 / 13 missed losses and 14 / 24 false alarms. Of the 72 paired positions where both outputs were usable, 29 were both right, 21 only raw, 15 only counted and 7 neither. These positions are clustered in batches and include repeated items.

**One at a time.** The follow-up fixed 36 fresh records at six previously unused lengths, 7 to 17 in steps of two. Every length has one complete and one incomplete member of three families. A missing item can be a scored answer on a uniform shard, the unscored item on a mixed shard, or a scored answer alongside unscored items. Each record was shown in all three layouts, with requests shuffled once. The [design](design.py) was saved before the single-item calls. The primary comparison was the last-column-field layout minus the raw layout, a difference of −1 correct out of 36 at the initial cap.

**Output limits.** All seven unusable single-item responses at [32 tokens](cap-32.json) ended with `finish_reason=length`. Every completed single-letter answer was correct. The [256-token follow-up](cap-256.json) repeated the full schedule, including the successful items, after observing those length stops. It was a descriptive follow-up, without retries within either round. All three arms reached the ceiling. The calls are separate model samples with no fixed generation seed. These results do not isolate a causal effect of the cap, batch size or field position. The pilot and held-out tasks also differ in difficulty, instructions, lengths and class balance.

## Check offline

Run from this directory with Python 3.12 and the standard library.

```sh
python -I -B -S -X utf8 verify.py
python -I -B -S -X utf8 test_offline.py
python -I -B -S -X utf8 design.py > single-plan.json
```

The first command checks all request identities, recorded labels, presentation order, valid shard percentages, class balance and summary counts. The second exercises altered data. The third prints the initial single-item plan, including all prompts. For the supplemental schedule, change only the generation cap to 256. To reconstruct the exact saved plan fingerprint also change its descriptive `primary` field as shown in `verify.py`. Pilot prompts and configuration are in `pilot.json`. `tokens` records the provider's total, not just the generated count.

No keys, service identifiers, free-form explanations or reasoning traces are stored. Only exact final labels and limited response metadata were retained. For malformed answers the original text cannot be rescored under a different policy. Digests check the local records, not the provider or future model behavior.

## 中文摘要

第一轮每次读六条，原始记录和末尾加保存数分别答对 56/96 和 53/96。换成 36 条新样本、每次只读一条，三种排版在 32 个输出 token 的限制下答对 34、33、34 条，其余七次都触及长度上限。放宽到 256 后重跑全部 108 个请求，三种排版均为 36/36。两轮任务设置不同，这组数据无法证明增加保存数字会提高判断准确率。实际的记录完整性检查使用确定性的计数规则。
