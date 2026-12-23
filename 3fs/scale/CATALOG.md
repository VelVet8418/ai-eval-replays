# Twelve 3FS placement examples for 123–131 nodes

[中文](CATALOG.zh-CN.md) · [Interactive view](https://velvet8418.github.io/ai-eval-replays/3fs/scale/) · [Offline page](index.html) · [CSV](catalog.csv) · [Model reader results](readback.json)

Run from this directory with Python 3.9+ and its standard library. Keep `basis.json`, `seeds.json` and `catalog.csv` beside the script. The first command rebuilds every example and compares the summary with the saved CSV. Use `list` to print a fresh CSV without comparison. Export accepts one or both formats and requires new paths.

```sh
python -I -B -S -X utf8 catalog.py
python -I -B -S -X utf8 catalog.py export 127 --json layout.json --matrix layout.txt
python -I -B -S -X utf8 catalog.py check --matrix layout.txt
python -I -B -S -X utf8 catalog.py check --json layout.json
python -I -B -S -X utf8 catalog.py export 127 --degree 30 --matrix r30.txt
python -I -B -S -X utf8 test_catalog.py
```

Each JSON object has integer fields `v` (nodes), `k` (five), `r` (groups per node) and a `groups` array of b = vr/5 distinct five-member groups. Node IDs start at zero. Matrix row i represents node i and column j represents group j. Each row contains b ASCII bits without separators. SHA-256 covers the matrix with LF after every row, including the last. CRLF is normalized on input. The checker verifies dimensions, membership, degrees and unordered pair counts in the floor/ceiling interval around 4r/(v−1). The checker supports just these 12 parameter combinations. At 125/31 the catalog requires [1,1] while the nominal first EC window is [0,1]. The fixed total forces every pair to occur once. A different valid layout can pass. Compare the digest to identify a specific matrix. Invalid files return 1 and argument errors return 2.

**Parameter selection.** Nine rows use the pinned EC default, the first r in 1–99 with 5 dividing vr and 4r ≥ v−1. At 127 nodes the default r = 35 gives 889 groups, 7,112 pairs occurring once and 889 twice. Manual r = 25 and 30 leave 1,651 and 381 pairs uncovered respectively. Manual r = 40 covers every pair. Only the automatic vnext CR parameter search requires r ≥ v−1, outside the range it scans here. The three manual examples were read back as EC. A separate [native check](receipt.json) with explicit r = 35 covers just one vnext CR case, at 127 nodes. No cluster, solver speed or recovery throughput was tested.

Most examples translate starters modulo v. At 125 nodes we enumerate affine lines over five elements using 31 directions and point IDs 25x + 5y + z. At 130 we translate starters scaled by 1, 81 and 61, then add ten-point subsystem blocks in each residue class modulo 13. The 127/35 starter set is shared with [the model check](SIZES.md).

## Optional upstream replay

With the [pinned source](https://github.com/deepseek-ai/3FS/tree/721c286b1c0ae99b7d2540bf40e2f954514ea707/deploy/data_placement) and model dependencies installed, run `python -B -X utf8 readback.py PATH_TO_SOURCE` from the full repository's scale directory. The script reuses `native.py` and `../precheck/source.json` to check source hashes. It compares every one-based entry from `load_incidence_matrix_from_txt` against a reference built from JSON by this script, calls `validate_shape` and checks the ordered peer histogram. The 12 cases total 10,262 groups, 51,310 memberships and 192,084 ordered pairs across cases. The reader consumes only the TXT matrix. These checks do not build or solve a Pyomo instance.
