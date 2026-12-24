# DeepEP #864 · can a single logical domain have a remote destination?

**A single logical domain has no other domain to send to.** The [original counter](https://github.com/deepseek-ai/DeepEP/blob/009ee50ae7f076c2e73a15318a4429a442971c5f/tests/ep/test_ep.py#L306-L352) can still report **one** scale-out row when multiple reduction is off and local traffic is ignored. This happens even with a fully unmasked input. The [author's change](https://github.com/deepseek-ai/DeepEP/pull/864) returns zero in both layouts. The reduction still has work to do.

Use EP8 with 256 experts and one token routed to `[0, 1, 32, 33, 64, 65]`. Set `--allow-multiple-reduction 0 --ignore-local-traffic`. Only the logical source domain and layout change below. Keep hybrid mode enabled.

| Domains × ranks | Source | Layout | Scale-out rows before → after | Reduction inputs before → after |
|---|---:|---|---:|---:|
| 1 × 8 | 0 | Compact | 1 → 0 | 3 → 3 |
| 1 × 8 | 0 | Expanded | 1 → 0 | 6 → 6 |
| 2 × 4 | 0 | Compact | 1 → 0 | 3 → 3 |
| 2 × 4 | 0 | Expanded | 1 → 0 | 6 → 6 |
| 2 × 4 | 1 | Compact | 3 → 3 | 3 → 3 |
| 2 × 4 | 1 | Expanded | 6 → 6 | 6 → 6 |

The original implementation replaces ignored destinations with a copy of the first key. When **all** destinations are local, that leaves one unique key for the whole call. For batches of 1, 2, 32 and 4,096 tokens, we kept the first row fixed and cyclically shifted each subsequent row by its index. The single-domain discrepancy remained one row per call. Including local traffic instead reaches the existing explicit zero. Multiple reduction uses the unchanged dispatch input to count scale-out rows.

**A separate test of reduction reads.** With multiple reduction switched on, [moving the mask](orders/) can expose two errors that previously cancelled. Keeping all expert choices fixed, the original count changed on 2,304 of 4,096 matrices. [Try the example online](https://velvet8418.github.io/ai-eval-replays/checks/deepep/orders/).

## Paired CPU replay

Windows and Linux used CPython 3.12.4 and PyTorch 2.10.0+cpu. Both independently executed the pinned `get_combine_bytes` functions on the same inputs. Every pair compares **scale-out rows and reduction reads** with a separate set count per token. The unit multiplier is one. The receive-side scale-up input is a placeholder and its output is excluded. With multiple reduction enabled the harness supplies the logical dispatch count from the reference, so only the read count exercises new logic on that path. These tests do not run NCCL, kernels, timers or a distributed benchmark.

| Experiment | Comparisons | Base differs on either count | PR differs on either count |
|---|---:|---:|---:|
| Two tokens × three choices | 131,072 | 60,464 | 0 |
| Unmasked six-choice controls | 768 | 240 | 0 |

On the first grid the base overcounted scale-out rows in 30,720 cases. It read too many reduction inputs in 29,552 and too few in 12,480. The error categories overlap. The aggregate counts are deliberately concentrated around masking, domain boundaries and grouping. They cannot estimate workload frequency, bandwidth or speed.

- Each of six cells chooses a mask or rank 0, 3 or 4. The expert is 32 × rank plus the zero-based position in its token, so repeated ranks always use distinct valid experts. This yields 4,096 int64 matrices. Exactly one is entirely masked. We test that matrix only as counter input.
- Four logical configurations use one domain with hybrid off or on, or two domains with hybrid on and source domain 0 or 1. The grid crosses multiple reduction, local exclusion and expanded layout on or off. There are 32 configurations per matrix. [The communication context](https://github.com/deepseek-ai/DeepEP/blob/3667e3cefd9c254194394987fd2d98eaf209cbbc/csrc/kernels/comm/context.cpp#L179-L184) collapses the logical topology when hybrid is disabled. [The upstream reference](https://github.com/deepseek-ai/DeepEP/blob/3667e3cefd9c254194394987fd2d98eaf209cbbc/tests/ep/test_ep.py#L124-L134) groups multiple reductions by domain only with more than one such domain.
- Controls use three fixed six-choice rows, four token counts, int32 and int64, and the same 32 configurations. The boundary row `[126, 127, 128, 129, 130, 131]` has four remote experts from domain 0 and two from domain 1. Both compact counts are one.
- [Saved data](expected.json) groups grid results by the six digits domains, source, hybrid, multiple, ignore and expand. Control rows give input name, integer type, those six values, then before and after pairs in scale-out/read order. Both hosts produced SHA-256 `8770911a7438c4703d18982158bc3812c997284669cb5cb2394ee2f4c2f46b57` for the complete file. The inner digest covers ordered observations including the grid.

## Reproduce

From this directory, run `python -I -B -S -X utf8 test_counts.py` to reconstruct the grid, independent set counts and expected baseline effects using only the standard library. This compares with the saved records without executing PyTorch.

For a fresh helper replay, use a separate Python 3.12 environment with the CPU build of PyTorch 2.10.0. Save these two files as raw bytes in INPUTS, named exactly as linked.

- [009ee50.txt](https://raw.githubusercontent.com/deepseek-ai/DeepEP/009ee50ae7f076c2e73a15318a4429a442971c5f/tests/ep/test_ep.py)
- [3667e3c.txt](https://raw.githubusercontent.com/deepseek-ai/DeepEP/3667e3cefd9c254194394987fd2d98eaf209cbbc/tests/ep/test_ep.py)

~~~sh
python -I -B -X utf8 test_counts.py --sources INPUTS
~~~

The script checks each source SHA-256 before extracting the single reviewed function by syntax tree. All upstream modules remain external. Credit to the author of [#864](https://github.com/deepseek-ai/DeepEP/pull/864) for the diagnosis and correction. Independent replay developed with OpenAI Codex. [Upstream MIT license](https://github.com/deepseek-ai/DeepEP/blob/3667e3cefd9c254194394987fd2d98eaf209cbbc/LICENSE).
