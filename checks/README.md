# Independent checks on open contributions

These CPU replays test code contributed by the authors of the linked pull requests. The comparisons use controls on Windows and Linux. The local clock examples document a difference between platforms. Count each case once across hosts.

| Study | What changed | What remained |
|---|---|---|
| [OpenAI GPT-OSS #319](abcd/) | Adding a period after a bold answer can select a letter already ruled out. | Allowing a terminal mark in a local control recovered all 576 pairs and retained 26 existing assertions. |
| [Google DeepMind Optax #1950](plateau/) | The candidate corrected 154 outcomes and lost 16 on a 448-case grid. | A positive float16 metric falling from 1 to 0 can halve the scale too early. |
| [Anthropic Claude Agent SDK #1691](timestamps/) | The PR handled eight real Windows conversion errors. None of the 13 Linux local results changed. | All 13 explicit UTC controls matched on both hosts. |
| [xAI Python SDK #279 and #286](stream/) | Both changes together preserved all 768 prefix reads in a synthetic stream test. | Whether a later chunk can omit its role in production remains open. |
| [ONNX Runtime #34820](gathernd/) | Symbolic shape matches rose from 360 to 600 out of 600 single-node models. | All CPU values matched NumPy. Only the Python shape method was swapped. |
| [DeepInfer #424](parsers/#deepinfer--where-an-integer-patch-disappears) | On a 49,152-case grid, layout differences from exact arithmetic dropped from 1,379 to 12. | A separate 3,042 × 1,083 boundary still loses a patch in the initial height bound. |
| [Kimi Vendor Verifier #40](parsers/#kimi-vendor-verifier--fullwidth-punctuation-in-a-repeated-answer) | 14,400 of 14,400 selected ASCII cases returned the expected option on the PR. | With corresponding fullwidth punctuation, 1,440 matched. All 720 bare letters passed. |
| [GLM-V #299](parsers/chart/) | Numeric strings now take the tolerance path. | 540 constructed underscore variants also received full credit. Whether to accept them is a format choice. |

The inputs target special cases. They give no estimate of production frequencies or model quality. The [platform record](platforms.json) uses SHA-256 over Python's default `json.dumps(value, sort_keys=True).encode()` for each parsed result, using just the row list for ONNX. The checker recounts saved cases and compares digests. Follow the linked studies for live replays.

```sh
python -I -B -S -X utf8 checks/verify.py
```

## 中文摘要

GPT-OSS 的问答评分和 Optax 的学习率判定各有一组新增回归。Claude 的本地时间转换在 Windows 和 Linux 表现不同。xAI 的合成分块实测依赖后续消息允许省略角色这一前提，服务端行为仍待确认。

ONNX Runtime 验证了正批维、默认值和显式零。DeepInfer 用整数等式定位了缩放前的独立取整边界。Kimi 与 GLM-V 各有一项输入格式需要项目自行决定。所有输入均为合成样例，计数按不同条件去重，不代表线上错误率。

Independent checks with AI assistance, December 24, 2026. [Attributions](../NOTICE.md).
