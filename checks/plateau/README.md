# Optax reduce_on_plateau scalar CPU replay

This is an independent, AI-assisted numerical check of [google-deepmind/optax#1950](https://github.com/google-deepmind/optax/pull/1950) on 2026-12-24. OpenAI Codex assisted with experiment design, code and analysis. The repository snapshots retain their original copyright notices and Apache 2.0 license.

[After the author's revision](revision/) all 16 newly introduced misses disappeared on the original matrix. A separate set of 1,344 probes checks how the new arithmetic behaves near a decision boundary. The results below describe the earlier head **595277a**.

## Finding at 595277a

A positive metric can trigger a premature learning rate cut. Use a float16 parameter and unit update, patience 1, factor 0.5, rtol 0.9999, atol 0, and two float16 metrics 1 then 0. Both metrics are exactly representable. On both Windows and Linux CPUs, the base recorded best 0 and scale 1. The PR recorded best 1 and scale 0.5, both directly and under JIT. The new expression multiplies a weak Python scalar by a float16 array. The effective multiplier rounds to 1, so the threshold becomes zero. The previous positive expression evaluates 1 - rtol before multiplying.

A second probe checks the opposite direction. With float32, rtol 0.9 and metrics 3 then 0.3, the actual second value is 0.30000001192092896. The strict improvement test fails in exact arithmetic. The base cut the scale to 0.5. The head accepted the rounded value as an improvement and kept scale 1.

## Windows and Linux CPU results at 595277a

All 448 rows matched on CPython 3.12.4 with JAX 0.12.2, x64 enabled, and the CPU backend. Each condition is counted once across hosts. The [recorded cross-check](../independent.json) stores a shared digest of the row list.

| Implementation | Exact outcomes / 448 |
|---|---:|
| Upstream base c285edb | 292 |
| PR head 595277a | 430 |
| Local sign-dependent multiplication order | 446 |
| Same local control with at least float32 threshold products | 448 |

The PR corrected 154 previously wrong outcomes and changed 16 previously correct outcomes to incorrect. In two cases both missed the reference. In those two cases the float16 representation of 1 - 0.99999999 underflowed in the sign-dependent control as well. The two local controls retain the PR's infinity guard and use (1 - rtol) * best for nonnegative metrics and (1 + rtol) * best for negative metrics. The second additionally widens the best value for the threshold calculation. These controls are experiments, with no claim of a general solution.

All 168 negative-start traces and all 64 traces at rtol 1 matched the reference on the PR. These groups overlap. Counts describe a deliberately targeted matrix including boundary cases. They do not estimate the frequency of regressions in training.

## Method

- 4 state dtypes (bfloat16, float16, float32, float64) × 7 Python float tolerances × 8 two-metric streams × 2 dispatch modes (direct and jax.jit) = 448 rows per implementation. JAX x64 is enabled and the CPU platform is selected. Direct calls still use JAX primitives such as lax.cond. Repeated first metrics share immutable first states within a configuration.
- Unit scalar updates, factor 0.5, patience 1, no cooldown, accumulation 1, atol 0, min_scale 0. The first finite metric a establishes the reference best. For the second metric b, check a - b > abs(a) * rtol using exact fractions of the supplied Python binary64 tolerance and the dtype-cast metric. This reference deliberately preserves the Python parameter's precision. Treating the tolerance as already rounded to the state dtype would define a different comparison. No arbitrary numerical tolerance is used for the discrete decision.
- Each record compares final best value, scale and scaled unit update. A string inf means a nonfinite best persisted. The runner also checks update and best dtypes. Accelerators, training curves, other options and the upstream test suite were outside this check.

## Replay

Python 3.12.4 was used. Run the standard-library verifier without network access to validate the stored data, including all coordinates, the reference, transitions, counts and file digest.

~~~sh
python -I -B verify.py
~~~

For a live run use a clean environment. For offline installation provide wheels with --no-index and --find-links. After installing dependencies the experiment needs no network or credentials.

~~~sh
python -m pip install --only-binary=:all: -r requirements.txt
python -I -B -X utf8 run.py
python -I -B verify.py
~~~

The runner writes results.json and leaves windows.json unchanged. The verifier compares the live rows against the saved Windows run and flags platform differences. Floating-point transformations can differ across builds and platforms. The optional probe.py script prints a smaller positive-metric experiment.

## Source scope

probe.py loads two reviewed, SHA-256-pinned copies of optax/contrib/_reduce_on_plateau.py, with Optax 0.2.9 supplying the unchanged helper APIs. It creates the controls through a single in-memory substitution in the head module. This experiment isolates the two scheduler modules. It does not build Optax from source. The original text files are unmodified. See OPTAX-LICENSE.

- [Base c285edbf](https://github.com/google-deepmind/optax/blob/c285edbf5f66c6a99758dda3e8a75513b6dd1cc5/optax/contrib/_reduce_on_plateau.py)
- [Head 595277a9](https://github.com/google-deepmind/optax/blob/595277a9c83fedf8e3ed244c575c6241f89358a0/optax/contrib/_reduce_on_plateau.py)
