# Can a second Python thread run during force_fsync?

[Try the two runs](https://velvet8418.github.io/ai-eval-replays/3fs/fsync/?lang=en) · [Standalone HTML](index.html) · [Source pins](inputs.json) · [First run](record.json) · [Fresh build](repeat.json) · [中文摘要](#中文摘要)

[nautaa’s 3FS #566](https://github.com/deepseek-ai/3FS/pull/566) reports timings on a real mount. This independent experiment asks whether a peer can get back into Python and reply while the first thread waits. With the original binding, the peer never replied in time. With the proposal it always did in this small experiment.

| Linux build with CPython 3.12.4 and GCC 11.4.0 | [Original](https://github.com/deepseek-ai/3FS/blob/20e7166e210ee281e4a9994f148545c1e6a21006/src/lib/py/fuse_io_binding.cc) | [Proposal](https://github.com/nautaa/3FS/blob/7c6157b4c566f45c6f95c1fb024cb83f9a6ace86/src/lib/py/fuse_io_binding.cc) | Hold the GIL | Release the GIL |
|---|---:|---:|---:|---:|
| [pybind11 2.10.0](https://github.com/pybind/pybind11/tree/aa304c9c7d725ffb9d10af08a3b34cb372307020) | 0 / 8 | 8 / 8 | 0 / 16 | 16 / 16 |
| [pybind11 3.2.0a0](https://github.com/pybind/pybind11/tree/83e172376743fdfa2cf2e64c106727113369cd1c) | 0 / 8 | 8 / 8 | 0 / 16 | 16 / 16 |
| Same newer headers with `Py_LIMITED_API=0x030C0000` | 0 / 8 | 8 / 8 | 0 / 16 | 16 / 16 |
| Timely replies per run | 0 / 24 | 24 / 24 | 0 / 48 | 48 / 48 |

The first run compiled each header configuration separately. The second built all six modules from scratch in a new directory on the same host. Both produced the counts above on identical inputs. The controls pool both versions. All 144 calls in each run passed the intended descriptor and request exactly once and preserved the simulated status, including −1.

## What counts as a reply?

1. The peer signals readiness and releases the Python global interpreter lock (GIL) while waiting in C++.
2. The main thread calls the upstream `force_fsync` binding. An in-process substitute for `ioctl` records the arguments, signals entry and waits up to 100 or 350 ms for acknowledgement.
3. To reply, the peer must leave the C++ wait, reacquire the GIL, execute a Python statement and call an acknowledgement function. A late reply cannot change the result.
4. Each build crosses both wait limits with simulated status 0 or −1 and runs the plan forwards and backwards. The binding receives positional and keyword calls. The controls explicitly hold or release the GIL under the same conditions.

Each row holds the function, wait limit in ms, requested status, dummy descriptor, actual status, timely acknowledgement and elapsed ms, in that order. Acknowledgement ends the wait early, so dividing elapsed times would produce a misleading speedup.

Only the selected binding fragment is compiled. No real descriptor, device request, 3FS mount, storage workload or complete extension is used. This does not test error translation, general thread safety or packaging compatibility. Scheduling can delay a runnable thread past a deadline. If release controls miss replies, inspect host load before interpreting the experiment.

## Verify the stored runs

Use Python 3.11 or later from this directory on Windows or Linux. These commands use only local files and the standard library. They do not compile or load native extensions.

```sh
python -I -B -S -X utf8 verify.py
python -I -B -S -X utf8 compare.py repeat.json
python -I -B -S -X utf8 test_offline.py
python -I -B -S -X utf8 test_repeat.py
python -I -B -S -X utf8 build.py --check
```

The two negative tests reject 1,008 altered first-run records and 1,020 altered second-run records. The second also drops whole builds and individual rows. The page check pins both runs and rebuilds the view in memory.

## Compile a fresh probe on Linux

Review [probe.py](probe.py) and [the manifest](inputs.json) first. Use a GIL-enabled CPython 3.12 with development headers, a C++17-capable `g++` and permission to load native modules from the temporary directory. The probe fetches the two binding files and both pybind11 archives, verifies Git blob IDs and maps of all 27 and 65 headers, then builds and loads six small temporary modules. No 3FS installation, mount or elevated privileges are required. Use a new output name for each run.

```sh
python3.12 -I -B -S -X utf8 probe.py --fetch --out fresh.json
python3.12 -I -B -S -X utf8 compare.py fresh.json
```

For a pre-fetched run, replace `--fetch` with `--sources DIR`. Put `pybind-stable.zip` and `pybind-next.zip` directly in that directory. Store each pinned binding at `fsync-base/src/lib/py/fuse_io_binding.cc` and `fsync-head/src/lib/py/fuse_io_binding.cc` respectively. Both recorded Linux runs used this route. The comparison requires all three configurations. It allows different toolchain versions and positive finite durations.

## 中文摘要

[切换两次编译的结果](https://velvet8418.github.io/ai-eval-replays/3fs/fsync/?lang=zh)

nautaa 在真实挂载上测了耗时。这次单独检查线程 A 在等待时，线程 B 能否回到 Python 发出确认。每轮三种构建合计，原版 24 次都没能及时确认，提案 24 次都能。强制持锁的 48 次对照均未及时确认，主动释放锁的 48 次均能。模拟成功和失败的返回值全部保留。第二轮在同一台 Linux 主机重新编译，结果一致。

本实验只编译选定的绑定片段，用条件变量模拟等待。确认本身会提前结束等待，所以不能据此计算真实存储加速比。两个平台可以离线核验记录，原生实验只在 Linux 运行。OpenAI Codex 参与复验和整理。
