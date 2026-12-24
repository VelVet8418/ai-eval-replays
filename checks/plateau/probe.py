"""Check the two reviewed, hash-pinned Optax modules on CPU using synthetic metrics."""
from pathlib import Path
import hashlib
import os
import sys
import json
import platform

HERE = Path(__file__).resolve().parent
for key in list(os.environ):
    if key.upper() not in {"SYSTEMROOT","WINDIR","COMSPEC","PROCESSOR_ARCHITECTURE","PATH","TMPDIR","TEMP","TMP"}:
        del os.environ[key]
os.environ["JAX_PLATFORMS"] = "cpu"
os.environ["JAX_ENABLE_X64"] = "true"
os.environ["OMP_NUM_THREADS"] = "1"

import jax
import jax.numpy as jnp
import numpy as np
import optax

PINS = {
    "base": "7a9aa20ae0aa63bbae1aac93f7247cc75667d7be99fdf05e9790691fd2048f29",
    "head": "512dd093be998859c4624d739068892946bddda483a457910b00452c7112b369",
}


def reviewed(name):
    source = (HERE / (name+".txt")).read_bytes()
    if hashlib.sha256(source).hexdigest() != PINS[name]:
        raise ValueError("Unreviewed source")
    return source.decode()


def build(source):
    env = {"__name__": "plateau_replay"}
    exec(compile(source,"<reviewed reduce_on_plateau>", "exec"), env)
    return env["reduce_on_plateau"]


def variants():
    base = reviewed("base")
    head = reviewed("head")
    expr = "state.best_value - rtol * jnp.abs(state.best_value) - atol"
    # Local diagnostic control only. Keep the positive branch's original arithmetic.
    replacement = """jnp.where(
            state.best_value < 0,
            (1 + rtol) * state.best_value,
            (1 - rtol) * state.best_value,
        ) - atol"""
    if head.count(expr) != 1:
        raise ValueError("Missing threshold")
    promoted = replacement.replace(
        "state.best_value", "state.best_value.astype(jnp.promote_types(state.best_value.dtype, jnp.float32))"
    )
    return dict(base=build(base), head=build(head), control=build(head.replace(expr, replacement)),
                promoted=build(head.replace(expr, promoted)))


def trial(fn, dtype, rtol, mode, samples):
    tx = fn(factor=0.5, patience=1, rtol=rtol, atol=0.0)
    one = jnp.array(1., dtype)
    state = tx.init(one)
    update = jax.jit(tx.update) if mode == "jit" else tx.update
    for metric in samples:
        delta, state = update(one, state, value=jnp.array(metric, dtype))
    return [float(state.best_value),float(state.scale),float(delta)]


if __name__ == "__main__":
    for name, fn in variants().items():
        for dtype, tol in [(jnp.bfloat16,.999),(jnp.float16,.9999),(jnp.float32,.99999999),(jnp.float64,.99999999)]:
            for mode in ["direct","jit"]:
                print(name,dtype,tol,mode,trial(fn,dtype,tol,mode,[1.,0.]))
