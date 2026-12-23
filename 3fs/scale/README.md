# Five-disk groups for 123–131 nodes

[简体中文](README.zh-CN.md) · [Offline explorer](index.html) · [Export and file formats](CATALOG.md) · [All 12 layouts](catalog.csv) · [Model sizes](SIZES.md) · [3FS notice](../NOTICE-3FS.txt)

**127 nodes, 35 groups per disk.** The supplied layout has 889 groups. Of the 8,001 unordered disk pairs, 7,112 share one group and 889 share two. Open the local `index.html` in a browser and look up disks 0 and 2. They share groups 0 and 144. Switch to 30 groups per disk and look up disks 0 and 10. They never meet.

## Try it offline

Use Python 3.10+ and the standard library in this directory of the full repository. Keep [the source manifest](../precheck/source.json) in place. No server, Pyomo installation or solver is needed for these commands.

~~~sh
python -I -B -S -X utf8 verify.py
python -I -B -S -X utf8 catalog.py export 127 --json layout.json --matrix layout.txt
python -I -B -S -X utf8 catalog.py check --matrix layout.txt
~~~

The export requires unused filenames. Expect a CSV row beginning with `127,5,35,auto,889,1,2,8001,0,7112,889`. The checker accepts other valid layouts at the twelve listed parameter combinations. Compare the normalized matrix digest to identify this particular layout. The separate [CLI tests](test_catalog.py) run with `python -I -B -S -X utf8 test_catalog.py`.

## What the degree means

Each disk appears in exactly `r` groups of five. The nine **auto** rows match the pinned vnext EC default. It chooses the first degree from 1 to 99 for which 5 divides `v*r` and `4*r ≥ v−1`. The **manual** rows supply another degree to the EC constructor. The labels describe the degree even when you type the default explicitly.

| 127-node case | Groups | Pairs sharing no group | Pairs sharing one | Pairs sharing two |
|---|---:|---:|---:|---:|
| 25 manual | 635 | 1,651 | 6,350 | 0 |
| 30 manual | 762 | 381 | 7,620 | 0 |
| 35 auto | 889 | 0 | 7,112 | 889 |
| 40 manual | 1,016 | 0 | 5,842 | 2,159 |

All four use every allocated membership. Covering all disk pairs is a separate property. **Automatic vnext CR selection fails at all nine node counts.** Its search requires `r ≥ v−1` and still stops at 99. Supplying a degree bypasses that search. The only large vnext CR model checked here used an explicit 35 at 127 nodes.

## What gets verified

- [verify.py](verify.py) regenerates the catalog and page, reconstructs matrix rows, counts shared groups by intersecting disk memberships and checks file hashes. The twelve layouts total 10,262 groups, 51,310 memberships and 96,042 unordered pairs.
- [The recorded reader check](readback.json) covers 192,084 ordered pairs. The pinned 3FS reader loaded the text matrices with one-based indices. [readback.py](readback.py) parsed the zero-based JSON separately for comparison. This checks file compatibility, dimensions and traffic counts.
- [linear.py](linear.py) evaluates all 7,112,889 auxiliary products for the supplied 127/35 assignment and compares the five [product-model records](receipt.json), identical on Linux and Windows. In legacy CR the initial solution checker accepted the assignment even though **889 raw upper-bound constraints failed**. Raising the raw upper bound from one to two removes those violations. See [the model analysis](SIZES.md) for the scaling difference and the limits of comparison with issue 95.
- [Both hosts](checks.json) recorded counts for 440 small Pyomo models each. The offline audit recomputes those totals from formulas. The 21,355,685 constraint rows for the large linearized model are a pre-export count. The scalar check avoids constructing that full model.

The offline audit reads stored native results. To repeat the native checks, use the pinned [legacy](https://github.com/deepseek-ai/3FS/tree/8307bce16e4a4aaac4c76a9677746a5cc91b0fda/deploy/data_placement) and [vnext](https://github.com/deepseek-ai/3FS/tree/721c286b1c0ae99b7d2540bf40e2f954514ea707/deploy/data_placement) sources with model dependencies installed. The records used Python 3.12.4 and Pyomo 6.8.0. The large product models can require substantial memory. Replace the uppercase paths with checkout roots and run one command at a time.

~~~sh
python -B -X utf8 readback.py VNEXT
python -B -X utf8 native.py LEGACY legacy CR
python -B -X utf8 native.py LEGACY legacy CR --ub 1
python -B -X utf8 native.py LEGACY legacy EC
python -B -X utf8 native.py VNEXT vnext EC
python -B -X utf8 native.py VNEXT vnext CR
~~~

## What was timed

[bench.py](bench.py) expands stored starters or constructs affine lines, then validates the layouts and hashes their matrices. Each host ran one warm-up round followed by 15 measured rounds of 12 cases in shuffled order. The table shows median elapsed milliseconds. For each round, sum generation and validation times across the indicated cases before taking the median.

| Host | All 12 layouts per round | 127 nodes, r = 35 only |
|---|---:|---:|
| [Linux](bench-linux.json) | 68.401 | 4.528 |
| [Windows](bench-windows.json) | 187.722 | 13.744 |

Run `python -I -B -S -X utf8 bench.py --rounds 15` for fresh local observations. The timings include reading starter files where applicable. They exclude process startup, exporting layouts, native readback, model construction and solving. These static checks do not measure recovery throughput or cluster reliability.
