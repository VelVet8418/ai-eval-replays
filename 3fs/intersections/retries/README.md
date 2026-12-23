# Which 3FS placement window works first?

[简体中文](README.zh-CN.md) · [Live explorer](https://velvet8418.github.io/ai-eval-replays/3fs/intersections/retries/) · [Offline explorer](index.html) · [All 465 results](earliest.csv) · [3FS notice](../../NOTICE-3FS.txt)

**15 disks, 5 per group.** Each disk belongs to four of the twelve groups. If every pair must share at least one group, raising the maximum from two to three still leaves no solution. Lowering the minimum to zero admits a layout. In that layout, 20 of the 105 disk pairs never meet.

## Check a layout offline

1. Open the local `index.html` in a browser. On GitHub, download the raw file first. The page includes the data and needs no server.
2. Select 15 disks and a group width of 5. Click **Download layout JSON**. Put `layout-15-5.json` beside [verify.py](verify.py).
3. From that folder run the following command with Python 3.10 or newer. Only these two files and the standard library are needed.

~~~sh
python -I -B -S -X utf8 verify.py --layout layout-15-5.json
~~~

Expect `attempt=2`, `L=0`, `U=3` and `also_fits=[]`. The histogram counts **unordered disk pairs** by the number of groups they share.

| Shared groups | 0 | 1 | 2 | 3 |
|---|---:|---:|---:|---:|
| Disk pairs | 20 | 55 | 25 | 5 |

To try your own file, save this example as UTF-8 JSON and replace the filename in the command.

~~~json
{"v":3,"k":2,"attempt":0,"groups":[[0,1],[0,2],[1,2]]}
~~~

Use exactly these four fields. Disk IDs are integers from 0 through `v-1`. Each of the `b` groups contains `k` distinct IDs. Separate groups may have identical memberships. Each disk must occur in exactly `r` groups. The checker counts every pair, including those with zero shared groups. It exits with 0 on success, 1 for a file or layout error and 2 for a command-line error.

**What does `also_fits` mean?** It lists earlier attempts that accept this same layout. Change the small example to `attempt=1` to get `[0]`. An empty list still leaves open whether a different layout fits earlier. Establishing the earliest window requires the exclusions below.

For example, `{"v":4,"k":2,"attempt":1,"groups":[[0,1],[0,1],[2,3],[2,3],[1,2],[0,3]]}` passes with `also_fits=[]`. Distinct columns can contain identical groups. Two disk pairs never meet, two meet once and two meet twice. Replacing those six groups with all six distinct pairs satisfies attempt 0. A disk may occur only once within any given group.

## How to read the results

The grid covers `3 ≤ v ≤ 32` disks and `2 ≤ k < v`. Choose the smallest positive degree `r` with `k` dividing `v*r` and `r*(k-1) ≥ v-1`. Then `b = v*r/k` and `q = ceil(r*(k-1)/(v-1))`. With the lower bound enabled, each pair count lies in the inclusive interval from `L = max(0,q-lb)` to `U = min(r,q+ub)`.

| Attempt | (lb, ub) | Range for (15, 5) | First feasible here |
|---:|---:|---:|---:|
| 0 | (1, 0) | 1–2 | 374 |
| 1 | (1, 1) | 1–3 | 61 |
| 2 | (2, 1) | 0–3 | 30 |

The checker accepts only these three indices within the source's `2*q` schedule. For `q=1` only 0 and 1 are scheduled. In the CSV, `layout` identifies a witness and `unused` makes no claim about a later window. For the 48 rows with `q=1`, the third column of window outcomes is `unused` because attempt 2 is never scheduled.

The [initial analysis](../README.md) gives [374 layouts](../layouts.jsonl) and 91 exclusions. [The new layouts](later.jsonl) cover those 91 cases. For the 30 that reach attempt 2, the second window is ruled out by [24 counting and enumeration arguments](SECOND.md), [four further cases](DOUBLE.md) and [two ten-group searches](TEN.md). See the [independent checks](AUDIT.md) and the [additional counts](TAIL.md) for 22 and 29 disks and the optional graph audit. For (15, 5), the [doubled rectangle count](../PROOF.md) must be at least 48 from the group side, yet at most 30 and 45 from the disk side in the first two windows respectively.

## Reproduce the checks

From `3fs/intersections/retries` in the full repository, run either command offline with assertions enabled.

~~~sh
python -I -B -S -X utf8 cli_test.py
python -I -B -S -X utf8 verify.py
~~~

The fast tests exercise the standalone CLI and independently recount all 465 histograms in process. The second command audits the archive, including 121 earlier exclusions, generated tables and page, recorded native totals and file hashes. It regenerates the graph list and checks archived search counts. [TEN.md](TEN.md) explains how to rerun the 68 negative branches and one positive control with C++17. Written proof steps still require review.

### Optional native replay

Use a checkout of the [pinned 3FS #539 head](https://github.com/deepseek-ai/3FS/tree/484f321937d1bb0f50d278e30967e8fb473f1c4f/deploy/data_placement) with its placement dependencies installed. Replace `PATH_TO_CHECKOUT` with the checkout root. The script checks the [source manifest](../../precheck/source.json) and uses a temporary directory.

~~~sh
python -B -X utf8 trace.py PATH_TO_CHECKOUT
~~~

[Recorded runs](trace.json) on Linux and Windows used Python 3.12.4 and Pyomo 6.8.0. On each host, each of the product and linearized models visited 212 windows for the 91 later layouts. Together they checked 1,307,640 active constraints per host.

The replay uses fully occupied binary EC feasibility models with automatic degree, `auto_relax=True` and `parallel_windows=1`. It runs the native scheduler and output writer. A scripted solve callback signals earlier failures and seeds the known layout after relabeling to satisfy fixed cells. The exclusions come from the separate arguments above. These runs measure neither solver discovery nor speed. The classification does not cover manually chosen degrees, heuristic widening, parallel selection or objective quality.
