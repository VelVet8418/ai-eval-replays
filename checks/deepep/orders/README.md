# When two wrong counts add up to the right number

[Move the mask in the browser](https://velvet8418.github.io/ai-eval-replays/checks/deepep/orders/) · [Offline page](index.html) · [Recorded rows](observations.jsonl.gz) · [Original grid](../)

The input below should produce three reduction reads. **The old counter gives three too, but moving the mask by one position changes its answer to two.** The non-masked experts, ranks and token boundaries stay the same. The [author's patch for DeepEP #864](https://github.com/deepseek-ai/DeepEP/pull/864) returns three in either order.

| First token | Second token | Distinct ranks by token | Base | Filter masks only | Fix grouping only | Full patch |
|---|---|---|---:|---:|---:|---:|
| `[-1, 1, 98]` | `[0, 1, 2]` | 2 + 1 | 3 | 2 | 4 | 3 |
| `[1, -1, 98]` | `[0, 1, 2]` | 2 + 1 | 2 | 2 | 3 | 3 |

For this setting, the counter should read once per distinct rank in each token. The base groups by a single logical domain, losing one read here. A leading mask introduces one extra key across the entire call. The errors cancel only in the first row of the table. A regression test checking just that row would pass on both versions.

## What the two changes do

We kept EP8, 256 experts, 32 experts per rank, one domain, compact layout, hybrid mode and multiple reduction enabled. Local traffic is included. This experiment varies **reduction reads**. The [unmasked scale-out counterexample](../README.md) instead disables multiple reduction and excludes local traffic.

| Counter | Too few | Equal | Too many | Matrices sensitive to order |
|---|---:|---:|---:|---:|
| Base 009ee50 | 18,720 | 4,536 | 1,320 | 2,304 |
| Filter masks only | 21,672 | 2,904 | 0 | 0 |
| Fix grouping only | 0 | 18,432 | 6,144 | 2,304 |
| Author's 3667e3c | 0 | 24,576 | 0 | 0 |

- The first three columns count **24,576 positional permutations** per version. There are 22,528 distinct ordered pairs of expert rows because some masks repeat. The last column counts **4,096 original matrices** and asks whether their six permutations ever give different answers.
- In **2,952** permutations the original matched the reference while both partial changes missed it. This still happens in **2,700 of 23,814** permutations after excluding every token with no valid expert. Mask filtering removes the order effect, but also exposes the grouping error.
- The two middle rows are experimental controls. They use the pinned base and head functions and exchange only the grouping condition. Neither intermediate version is a proposed fix.
- These are transformations of the earlier grid. They are not additional independent samples. No GPU, communication, timing or incident-rate claim follows from these counts.

## Check a raw row

CPython 3.12.4 with PyTorch 2.10.0+cpu on Windows and Linux produced identical gzip files. The uncompressed JSON Lines SHA-256 is `dac59c20e69a87312f714945d0629585457513ff77535c8f6a5dab10aeee20c1`. Each line contains the zero-based matrix index, permutation of the first token's slots, reordered first token, unchanged second token, reference reads and the four counts in table order. Matrix 405, permutation 0/1/2, is the first example above.

~~~json
[405,[0,1,2],[-1,1,98],[0,1,2],3,3,2,4,3]
~~~

Keep [the parent driver](../test_counts.py) alongside this directory. From this directory, the default command uses the standard library. It reconstructs every routing input, compares each observation with the expected effects and checks the [recorded summary](expected.json). A second [combinatorial calculation](independent_oracle.py) counts how many rows have each possible number of distinct ranks, with and without a leading mask. It uses inclusion-exclusion and never reads a saved record or enumerates matrices.

~~~sh
python -I -B -S -X utf8 replay.py
python -I -B -S -X utf8 independent_oracle.py
~~~

For a native CPU rerun, use the environment and two checksummed source files in the [parent instructions](../README.md). Run from this directory with both text files in its INPUTS subdirectory, or pass an absolute path. The first command compares a fresh run with the recorded digest. The second exports a **new** file and refuses to overwrite one.

~~~sh
python -I -B -X utf8 replay.py --sources INPUTS
python -I -B -X utf8 replay.py --sources INPUTS --save fresh.jsonl.gz
~~~

The upstream author made the correction. OpenAI Codex assisted with the independent replay, controls and presentation. [Source attribution](../../../NOTICE.md).

## 中文摘要

固定两个 token 的专家选择，枚举第一个 token 的全部六种位置排列。首例只交换了掩码和一个有效专家。原计数在 4,096 个矩阵中有 2,304 个会随顺序改变。在 24,576 个位置排列里，有 2,952 次原版恰好算对，但单独修任一处都算错。过滤掉有空 token 的输入后，仍有 2,700 次抵消。作者的完整补丁全部符合按 token 去重的 rank 计数。以上为 CPU 逻辑实验，未测通信和 GPU。
