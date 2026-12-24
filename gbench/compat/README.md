# Can the ITL and SpecDec changes coexist?

**All 48 selected cases passed on each host with #165 and #168 together.** Adding the two client timing cases from #173 brought the total to 50/50 on each host. The original 48 cases appear in both runs. Six application orders produced identical Python files. Each test selection ran once per host, using one order.

This repository's contributor proposed [#165](https://github.com/google-deepmind/gbench/pull/165) for non-finite inter-token latency (ITL) histogram counts and [#173](https://github.com/google-deepmind/gbench/pull/173) for stub timing assertions. The separate [#168 contributor](https://github.com/google-deepmind/gbench/pull/168) supplied the SpecDec cache isolation, method versioning and associated tests. This AI-assisted integration check uses their work at the [pinned revisions](sources.json). It makes no claim about upstream approval or merge status.

| Selected pytest cases | Pair on each host | With #173 on each host |
|---|---:|---:|
| Performance method | 33 | 33 |
| Scaffold version changes | 4 | 4 |
| SpecDec cache behavior | 11 | 11 |
| Client timing against the local stub | — | 2 |

[Windows record](windows.json) · [Linux record](linux.json) · [ITL controls](../itl/) · [Timing controls](../clock/END_TO_END.md)

## What changed together

- Stress changed only its ITL component from 3 to 4. SpecDec carried `specdec_payload=2` and `tpot_metric=2`. Serving kept the same component map. These checks cover the version boundaries as well as the test names.
- The cache cases cover concurrency order, warmup separation, endpoints without vLLM identification, isolated managed-run stubs, missing counters and metric edges. The timing cases check elapsed client gaps separately from the stub's configured server bucket.
- The same 1,056 synthetic histogram pairs yielded the same 19,008 decision records in three comparisons. These compare base against #165, #168 against the pair, and #168 against all three changes. The non-finite subset contained 864 pairs. Rejections rose from 576 to 864. Among downstream decisions, 192 changed from pass to fail and 384 from fail to pass. Each comparison reuses the inputs. No sample counts are pooled.

## Check the records offline

From the repository root, run `python -I -B -S gbench/compat/verify.py` with Python 3.12. The standard-library checker compares the complete case lists and per-file counts, component maps, pinned source manifest, every order digest, and all group counts and decision digests with the corresponding records in `gbench/itl`. The adjacent replay script is checked as bytes. The checker neither fetches patches nor executes upstream code. The saved digests identify what was tested. Independent source validation requires obtaining the pinned inputs.

## Repeat the native tests

Use disposable, reviewed checkouts of [gbench at 40cbfde8](https://github.com/google-deepmind/gbench/commit/40cbfde81db9009ffd22c18804799c86faefae25). For each entry in [sources.json](sources.json), derive the change from the base to the recorded head and apply only the listed Python files with LF endings. Exclude the two documentation files in #168. For each of the six orders, concatenate the seven distinct modified Python files in sorted repository-relative path order and compare the SHA-256 with the corresponding `orders` value.

Start with #165 then #168. From the checkout root, use the test node IDs in `pair.cases` in either host record. Each row maps to `tests/<first column>.py::<second column>`. Repeat after adding #173 with `triple.cases`. With the recorded JSON copied to the checkout as `record.json`, the following Python snippet runs one selection in the active test environment.

```python
import json
import os
import subprocess
import sys

selection = "pair"  # change to "triple" after applying #173
with open("record.json", encoding="utf-8") as stream:
    cases = json.load(stream)[selection]["cases"]
ids = [f"tests/{module}.py::{name}" for module, name, _ in cases]
env = dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", HF_HUB_OFFLINE="1",
           GBENCH_SANDBOX="required", NO_PROXY="*")
subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider",
                "-p", "pytest_asyncio.plugin", "-o", "asyncio_default_fixture_loop_scope=function",
                *ids], env=env, check=True)
```

Use the project's test dependencies and restrict networking to loopback. Recorded package strings give CPython, pytest, NumPy and aiohttp versions in order. Both hosts used PyArrow 27.0.0. The initial Linux collection lacked PyArrow and was rerun after adding its CPU wheel in an isolated directory. No test imports were removed.

The supplemental histogram run reused the [paired experiment](../itl/replay.py) with its fixed seed and the same stress decision method, substituting the corresponding reviewed method sources for each comparison. Its standalone launcher pins only the original base/ITL pair. The public records contain grouped observations and decision hashes. The example above reruns pytest only.

These CPU runs used local HTTP stubs. They do not establish GPU performance, production cache behavior, timing stability under other loads or compatibility with the entire upstream suite.
