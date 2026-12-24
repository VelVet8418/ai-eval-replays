# 3FS placement exit status under Bash

On Linux, the baseline shell reached its next command after both a timeout with an old matrix on disk and an infeasible solve with a fresh path. [PR 539](https://github.com/deepseek-ai/3FS/pull/539) stopped the shell in both cases. The same outcomes held with the parser change from [PR 541](https://github.com/deepseek-ai/3FS/pull/541) overlaid. The old file remained byte-identical in every timeout case, so checking for its existence alone cannot establish success.

| Production sources | Success | Same-path timeout | Fresh infeasibility |
| --- | --- | --- | --- |
| vnext at 721c286b | 0, continued | 0, continued | 0, continued |
| + 539 at 484f3219 | 0, continued | 1, stopped | 1, stopped |
| + 539 and parser from 541 at 4bbaa37b | 0, continued | 1, stopped | 1, stopped |

Each cell gives the Bash exit status and whether a marker command ran. These are nine process invocations on one host, with a single seed. Each failure logged two unsuccessful windows. The two PRs were combined by overlaying only the changed production Python files, without merging branches. Explicit thread settings leave the new CPU default in 541 untested.

## What ran

The [demo script](https://github.com/deepseek-ai/3FS/blob/721c286b1c0ae99b7d2540bf40e2f954514ea707/deploy/data_placement/scripts/solve_demo.sh) uses Bash strict mode and invokes the placement script directly. We isolated this control flow using an existing Python environment with the placement project on PYTHONPATH. The next command only printed a marker.

~~~bash
set -euo pipefail
"$@"
printf "NEXT_STEP\\n"
~~~

For each variant the positional arguments supplied Python, src/model/data_placement.py and the placement options. Common options were `-solver appsi_highs -type EC -ub 0 -j 1 -par 1 -seed 1729 -relax`. The three rows in each results array have this order.

1. Solve `-v 6 -k 3 -r 2 -lb 1 -T 8` into a new directory. Record the matrix path and SHA-256.
2. Invoke the Python entry point again in that same output directory with `-T 0`. Confirm the time limit signal and compare the matrix bytes by digest.
3. Solve `-v 5 -k 2 -r 2 -lb 0 -T 8` in a different new directory. Check the infeasibility signal and absence of a matrix.

The demo accepts `--force` to bypass its cache guard. Here the harness called the solver twice directly, without passing `--force`. It did not run the full demo, its cache guard, uv locked environment setup, chain generation or a storage cluster. A zero-second limit is a deadline probe whose outcome can depend on solver version. The marker records control flow only. No downstream read of stale data was attempted.

## Check the archived observations offline

From the **repository root**, use Python 3.11 or newer. This path checks just the nine stored outcomes.

~~~sh
python -I -B -S -X utf8 3fs/shell/verify.py
~~~

Already in `3fs/shell`? Run `python -I -B -S -X utf8 verify.py` there. The root-level `verify.py` runs the entire collection.

The verifier checks the archive's SHA-256 after normalizing line endings and validates the records with the standard library. A new run supplied as an argument is checked for outcomes and within-pair preservation, allowing its file bytes to differ from the archive. The signals are substrings from the final 300 characters of each combined stdout and stderr capture. The failed-window count uses the full log. No pickle is deserialized. A byte digest checks preservation within each pair, without judging the mathematical validity of the saved matrix.

## Repeat on Linux

Start a fresh shell in the **repository root** of a disposable checkout, with Bash, Git and Python 3.12 available. The commands enter `3fs/shell` and create `.venv`, `upstream` and `repeat.json` there. Use a fresh copy if those names already exist. The following example pins the placement dependencies used by the companion Linux study. The replay wrapper extracts Python source from Git into a temporary directory and checks both overlaid files against the measured SHA-256 digests.

~~~bash
set -euo pipefail
cd 3fs/shell
python3.12 -m venv .venv
.venv/bin/python -m pip install highspy==1.14.0 pyomo==6.8.0 pulp==3.3.2 loguru==0.8.0 numpy==2.5.5 pandas==2.3.3 plotly==7.2.0 psutil==7.2.2
git init -q upstream
git -C upstream remote add origin https://github.com/deepseek-ai/3FS.git
git -C upstream fetch --depth=1 origin 721c286b1c0ae99b7d2540bf40e2f954514ea707 484f321937d1bb0f50d278e30967e8fb473f1c4f 4bbaa37b0230ededea26dc528a835805be16f5cc
.venv/bin/python -B replay.py upstream > repeat.json
python3.12 -I -B -S -X utf8 verify.py repeat.json
~~~

If an upstream commit is no longer fetchable, supply a local 3FS Git repository containing all three exact objects. The archive came from the isolated runner with pre-staged source. A second Linux run with Python 3.12.4 fetched the three exact commits and ran the portable wrapper from end to end. All nine normalized observations matched the archive, including the matrix paths and SHA-256 values. This rerun repeats the same cases and does not increase the number of distinct configurations.
