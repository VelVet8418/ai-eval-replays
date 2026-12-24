# Optional PyTorch import behavior in gbench doctor

Independent, AI-assisted functional experiment on [google-deepmind/gbench #145](https://github.com/google-deepmind/gbench/pull/145), head 77c98e3d691ba07887b5988c515cbe325d15f87b. The feature was still under review when sampled on 2026-12-24. The local control is a hypothetical follow-up only.

For the [full wheel and CLI reproduction](metadata/WHOLE.md) on the newer `52a0e43` revision, see the [separate upstream observation](https://github.com/google-deepmind/gbench/pull/145#issuecomment-8027025317). The [author’s later revision](metadata/revision/) passed the installed-wheel check without the optional package. This page keeps the earlier import simulations separate.

## Reproduce

Run this from the replay directory with Python 3.11 or newer. Windows and Linux runs with Python 3.12.4 reproduced the same 72 recorded outcomes. No package installation, accelerator, network, Docker process or environment scan is required.

~~~sh
python -I -B run.py
~~~

The harness verifies SHA-256 pins on two small excerpts before loading them. Only the reviewed _check_accelerators and run_doctor functions are used. Each invocation has a private mock import function and mock platform, package metadata, dependency, serving, Docker, disk and suite checks. The import double never loads a real torch installation. The test checks call order, return code, selected status labels and propagation of a keyboard interrupt. The labels are an experimental expectation for distinguishing a missing package from a load failure. No upstream test suite, full CLI run, real broken installation or startup timing is claimed.

## Results

Nine synthetic scenarios cross core success/failure and suite success/failure for 36 outcomes per variant. Both runs reproduced all 72 recorded outcomes.

| Outcome | #145 head | Local control |
|---|---:|---:|
| Reached all subsequent checks and returned the intended exit code | 28 / 36 | 36 / 36 |
| Also classified the accelerator scenario as expected | 20 / 36 | 36 / 36 |

On the head, OSError and RuntimeError at import stop the run before Docker, disk and suite checks. A nested missing module and a generic ImportError both get reported as a missing PyTorch package. Missing torch itself, CPU-only, CUDA, XPU and failures during device probing are controls. The experimental variant distinguishes ModuleNotFoundError naming torch, warns on other ImportError, OSError and RuntimeError cases, and preserves the core and suite result. KeyboardInterrupt reached the caller in both implementations, tested separately from the 36 cases.

## Attribution

head.txt contains the two functions extracted from [gbench/doctor.py](https://github.com/google-deepmind/gbench/blob/77c98e3d691ba07887b5988c515cbe325d15f87b/gbench/doctor.py) with the upstream copyright notice. control.txt changes only the exception handler around the optional import. See GBENCH-LICENSE for the Apache 2.0 license. OpenAI Codex assisted with the harness, control and analysis.
