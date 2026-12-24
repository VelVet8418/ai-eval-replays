"""Two scalar updates for each synthetic stream, with no batching or vmap."""
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from probe import HERE, variants, jnp, jax, platform, optax, np, json
import math
from fractions import Fraction

DTYPES = ("bfloat16", "float16", "float32", "float64")
TOLS = ("0.1", "0.5", "0.9", "0.999", "0.9999", "0.99999999", "1.0")
STREAMS = [(1,0), (1,1), (1,-1), (-1,-1), (-1,-0.5), (-1,-3), (3,0.3), (1,0.5)]


def run():
    treatments = variants()
    for dtype in DTYPES:
        dt = getattr(jnp, dtype)
        one = jnp.asarray(1, dt)
        for tol in TOLS:
            for mode in ("direct","jit"):
                txs = {k: fn(factor=.5, patience=1, rtol=float(tol), atol=0.) for k,fn in treatments.items()}
                calls = {k: jax.jit(tx.update) if mode == "jit" else tx.update for k,tx in txs.items()}
                first_states = {}
                for a,b in STREAMS:
                    metric = jnp.asarray(b,dt)
                    better = Fraction(float(metric)) < a - Fraction(float(tol))*abs(a)
                    target = [float(metric) if better else float(a), 1. if better else .5, 1. if better else .5]
                    row = dict(dtype=dtype, rtol=tol, mode=mode, metrics=[a,b], actual_second=float(metric), expected=target)
                    for k,tx in txs.items():
                        if (k,a) not in first_states:
                            first_states[k,a] = calls[k](one, tx.init(one), value=jnp.asarray(a,dt))[1]
                        delta, state = calls[k](one, first_states[k,a], value=metric)
                        assert delta.dtype == dt and state.best_value.dtype == dt
                        best = float(state.best_value)
                        row[k] = [best if math.isfinite(best) else str(best),float(state.scale),float(delta)]
                    yield row
            print(dtype,tol,flush=True)


def stats(rows):
    def tally(group):
        return dict(n=len(group), **{k:sum(r[k]==r["expected"] for r in group) for k in ["base","head","control","promoted"]})
    return dict(all=tally(rows), by_stream={str(stream):tally([r for r in rows if r["metrics"]==list(stream)]) for stream in STREAMS},
                by_tol={t:tally([r for r in rows if r["rtol"]==t]) for t in TOLS})


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    rows = list(run())
    summary = stats(rows)
    print(json.dumps(summary))
    report = dict(python=platform.python_version(), os=platform.system(), jax=jax.__version__, optax=optax.__version__,
                  numpy=np.__version__, backend=jax.default_backend(), x64=jax.config.x64_enabled)
    assert len(rows)==448 and report["backend"]=="cpu"
    (HERE/"results.json").write_bytes(json.dumps(dict(env=report, summary=summary, rows=rows), allow_nan=False, indent=1).encode())
