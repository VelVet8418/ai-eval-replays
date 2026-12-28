# Same score, different answers

[Explore question 8](https://velvet8418.github.io/ai-eval-replays/checks/same-score/?lang=en&set=numeric&switch=0&q=8) · [中文交互](https://velvet8418.github.io/ai-eval-replays/checks/same-score/?lang=zh&set=numeric&switch=0&q=8) · [中文说明](#中文说明) · [Download the single HTML file](https://github.com/VelVet8418/ai-eval-replays/raw/refs/heads/main/checks/same-score/index.html)

Both reports say **16.67%**. The first credits questions 1 and 7. The second credits 8 and 9.

Start with question 8, `What is 4 * 7?`. With reuse allowed after switching models, the stored reply includes `4 * 7 = 21`. The target made **zero** new answer generations. With reuse off, it replied `4 * 7 = 28`. On this Linux run all twelve texts changed, four credit decisions flipped, and the totals stayed equal.

Use the question buttons or arrow keys to compare the replies. Choose the Windows experiment, the longer generation limit or a control in the selectors. The last sections show metadata, prompts and generated token IDs. The page works from a single local file with no server. It loads no external assets or analytics.

## What was measured

This is a replay of the **unmodified** [gbench source at 2bbf4a3](https://github.com/google-deepmind/gbench/tree/2bbf4a36407b374f7ba1f4cb78e0c8f1129536ee). Two 135M instruct models ran through a local CPU service. We deliberately assigned them the test labels `smol-v1/mini` and `smol-v2/mini`. The common tail gives them the same short name. The service can also present the same ID in both runs.

Every setting used a separate results directory and three fresh CLI processes.

1. Run the first model with reuse off.
2. Run the target with `--skip-existing`. This is an opt-in flag.
3. Run the same target again with reuse off, keeping all other inputs the same.

With `--served-model-id shared`, the target’s metadata declared `sb_d5f67921` but the reused file still carried `sb_dc813b21`. The file name, run shape and scaffold matched. The short-name case also reused the earlier result. The full-ID control made fresh requests. The page counts generations, excluding model listings and tokenization.

For an independent check, compare the declared `subject_id` in `metadata.json` with the value in the suite result and check for `reused_from`. If the service may have changed, run without reuse or use a clean results directory. A matching label cannot establish that the underlying weights are unchanged.

### Same switch, different conditions

All rows below use the forward switch with one shared served ID. Questions are numbered from 1. The last column counts responses capped at the token limit for the first model and the freshly evaluated target.

| Environment and scoring rule | Reused credit | Fresh credit | Replies changed | Credit changed | Capped |
|---|---|---|---:|---:|---|
| Linux, numeric, 32 tokens | 1, 7 | 8, 9 | 12 | 4 | 12 / 3 |
| Windows, numeric, 32 tokens | 1, 7 | 7, 8, 9 | 12 | 3 | 11 / 4 |
| Linux, numeric, 128 tokens | 1, 7 | 4, 6, 8, 9 | 12 | 6 | 8 / 0 |
| Linux, exact, 32 tokens | none | none | 12 | 0 | 12 / 3 |
| Linux, two examples, exact, 32 tokens | none | none | 11 | 0 | 2 / 0 |

Numeric scoring can credit a matching number anywhere in a response. Exact scoring compares the trimmed reply to the reference. Some generated explanations were cut off. All questions had traces and no generation requests failed. The first model's runs had status `completed_with_errors`. For the second model, the fresh status was `success` on Linux and `completed_with_errors` on Windows. The recorded status on a reused result comes from the earlier run.

An exploratory exact-match run produced all zeros. The main experiment kept that setting and added exact matching after two examples, and numeric matching without examples. The initial exploratory run is excluded. Seeing truncation prompted the 128-token sensitivity check. A later direct replay on Windows prompted a Windows CLI run for numeric scoring at 32 tokens.

The three main settings ran in two Linux environments with six switch conditions each. The longer check used four conditions, omitting automatic short-name routing. Windows used six. Together the 150 CLI runs made 1,308 real generations. The three settings share the same twelve arithmetic problems. This targeted experiment cannot estimate how often reuse affects other datasets or rank model quality.

### Controls and reproducibility

- **Four fixed replies.** An independent local service first returns 100 through 103 for inputs 0 through 3. It then returns 0 for each. The served ID, short name, and unchanged-label controls cover another 54 CLI runs across Linux and Windows. No model inference is involved in these controls.
- **Local CPU.** Two Linux environments shared an x86-64 host. The CLI ran under Python 3.11.14 and 3.12.4. Windows used Python 3.12.4. Inference used Python 3.12.4, ONNX Runtime 1.23.2 CPU, tokenizers 0.22.1 and NumPy 2.2.6. Linux used one and two inference threads respectively, Windows used three. The adapter chose the highest logit at each step with an explicit system message.
- **Direct decoding.** A second script bypassed HTTP and gbench. It used three threads on each system. Linux matched the 72 reference replies. With identical prompt token IDs, 38 of 72 Windows replies differed from Linux. Windows matched its own 24 fresh 32-token numeric outputs. Hardware and software effects were not isolated. Compare against a fresh run on the same system.

## Verify offline

Use Python 3.11 or later from this directory. The following commands need only the standard library. They never start inference.

~~~sh
python -I -B -S -X utf8 verify.py
python -I -B -S -X utf8 test_records.py
python -I -B -S -X utf8 build.py --check
~~~

[observations.json](observations.json) stores the exact selected fields. Identical traces are shared after comparison. Each receipt covers the complete selected record before deduplication, including every prompt and generated token ID. The verifier reconstructs the records, checks their digests and reconciles the printed scores, request counts, recorded IDs and answers. Its small integer checker covers the observed strings only. It does not implement the whole gbench grading system.

The negative controls change 883 observations individually. The final command compares the page built in memory with the committed file. The JSON download should match `observations.json` byte for byte. Each CSV contains all three steps for the selected setting, with one row per question. `run_generations` and `csv_percent` are repeated run totals. `switch_index` is zero-based within the selected setting.

## Run the probes

For the fixed control, install the evaluation dependencies for the pinned gbench checkout. From its root run `python -B PACK/fixed_probe.py output.json`. Replace PACK with an absolute path to this directory and choose a new output file. The script starts a loopback server and the CLI subprocesses reject non-local network connections.

For the model runs, prepare two Python environments. Use the inference packages above in ORT and the gbench evaluation dependencies in CLI. Replace ORT and CLI below with the respective Python executable paths. From each linked model revision, put `tokenizer_config.json`, `tokenizer.json` and `onnx/model_int8.onnx` directly in `MODELS/<revision>/`, saving the last file as `model_int8.onnx`. Use absolute paths. The scripts check the file hashes. No model weights or tokenizer files are distributed here.

| Test name | HuggingFaceTB model | Revision |
|---|---|---|
| smol-v1/mini | [SmolLM-135M-Instruct](https://huggingface.co/HuggingFaceTB/SmolLM-135M-Instruct/tree/b5f4b394abe60fe0e4d666139e57bfce520302a9) | `b5f4b394abe60fe0e4d666139e57bfce520302a9` |
| smol-v2/mini | [SmolLM2-135M-Instruct](https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct/tree/12fd25f77366fa6b3b4b768ec3050bf629380bac) | `12fd25f77366fa6b3b4b768ec3050bf629380bac` |

From the clean gbench root, use the first two commands to print independent generations. The remaining commands start a loopback service and write new files. Use 2 instead of 1 for the second Linux configuration.

~~~sh
ORT -I -B PACK/direct.py MODELS PACK/direct-inputs.json 0
ORT -I -B PACK/direct.py MODELS PACK/direct-inputs.json 1
ORT -I -B PACK/mini_numeric_live.py numeric.json CLI MODELS full 1
ORT -I -B PACK/mini_live.py exact.json CLI MODELS full 1
ORT -I -B PACK/mini_demos_live.py demos.json CLI MODELS full 1
ORT -I -B PACK/mini_long_live.py longer.json CLI MODELS full 1
ORT -I -B PACK/mini_windows_live.py desktop.json CLI MODELS full 3
~~~

Use the last command on Windows. It keeps one graph in memory and can optionally use `GBENCH_EXTRA_SITES` to pass additional dependency folders. The other CLI drivers keep two graphs in memory. Synthetic prompts, local adapters, visualizations and verification code were prepared with assistance from OpenAI Codex. See the [source notes](../../NOTICE.md).

## 中文说明

[从第 8 题开始](https://velvet8418.github.io/ai-eval-replays/checks/same-score/?lang=zh&set=numeric&switch=0&q=8)。问题是 4 × 7。允许复用时，报告沿用一代模型写的 21。关掉复用，二代模型回答 28。Linux 上两次总分同为 16.67%，得分题号却从 1、7 换成了 8、9。切换到 Windows 或 128 词元补测，连总分也变了。

这是 gbench 在指定版本上的复验。两个模型的本地测试标签刻意共用短名，服务也可以公布相同名称。启用 `--skip-existing` 后，评测可能直接使用另一个模型的整套记录。这个选项默认关闭。要核实新模型，可先关掉复用或换空目录，并对照元数据与评测明细的 `subject_id`。同一标识背后换了权重，单靠标识无法辨认。

合成题只用来检查结果来自哪里。数字匹配在回答任意位置命中就可能给分，截断的回答也参与评分。主实验的 Linux 环境在同一台机器上。另用独立推理脚本跨系统核对，Windows 的 72 条输出中有 38 条和 Linux 不同。各平台的复用行为要和本机重跑结果比较。四条固定回答是另一组独立对照，未运行模型。

可以直接打开 `index.html`，点题号或按方向键切题。在页面下方查看完整输入和生成词元，或下载 CSV 与 JSON。上方三条离线检查命令分别核对原记录、逐项拒绝被改动的数据，并确认页面可按字节重建。只复验数据无需下载权重。
