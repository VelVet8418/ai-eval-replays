# DeepSpec converter · two merge orders and seven writer faults

Both orders produced the same 12,212 bytes of LF-normalized converter source, SHA-256 `8945db7396864eabad1d4fee738a9f50c052d0e5c83b5d94c1c5bcc3b5351872`. In **both** directions, `git apply --check` rejected the second standalone diff because its context had changed. With a shared base, both actual two-parent Git merges were clean and each matched its independent `git merge-file` output.

| Converter | Stops before missing shard | Output removed after error | Same-path retry succeeds | Existing destinations preserved |
|---|---|---:|---:|---:|
| Base | No | 0/7 | 0/7 | 2/2 |
| [#100](https://github.com/deepseek-ai/DeepSpec/pull/100) | Yes | 0/7 | 0/7 | 2/2 |
| [#101](https://github.com/deepseek-ai/DeepSpec/pull/101) | No | 7/7 | 7/7 | 2/2 |
| #100 then #101 | Yes | 7/7 | 7/7 | 2/2 |
| #101 then #100 | Yes | 7/7 | 7/7 | 2/2 |

## Run offline

Use a writable temporary directory, Python 3.12 with assertions enabled and Git 2.28+ on PATH. Both hosts used CPython 3.12.4. Windows ran Git 2.48.1 and Linux ran Git 2.34.1. Both matched [the same saved results](expected.json). Pass the [inputs directory](../inputs/) containing `converter.base`, `100.diff` and `101.diff`. Keep its [MIT notice](../inputs/LICENSE) with the inputs. Prepared with OpenAI Codex.

```sh
python -I -B -S verify.py ../inputs
```

The script checks the input blob IDs and patch digests, builds temporary local branches, prints JSON and compares it to the adjacent `expected.json`. Each temporary repository and all test files are removed on normal exit. The checkout uses the converter only from [base 005e03b](https://github.com/deepseek-ai/DeepSpec/commit/005e03b81cec38b7da6399833d609ee89a2587f2), [8515edd](https://github.com/deepseek-ai/DeepSpec/commit/8515eddcdefc31f4dbdbd4cebd9a47266d029b4c) and [c033f0d](https://github.com/deepseek-ai/DeepSpec/commit/c033f0dd0c322166133e2ba84c1816fcb510a232). These local merges exclude upstream test files and give no verdict on live branch mergeability. A [separate comparison using the complete PR trees](../combined/) includes both original test files.

A five-row cap is checked against five real JSONL records followed by a missing shard. Writer tests use a sixth valid row so every version reaches the injected close error. The wrapper raises ENOSPC before a write or after flushing half a line at rows 1, 3 and 5, plus EIO after closing the file. All versions propagated all seven faults. Each retry uses the same path without intervention and checks exact ordered output or preservation of the original partial contents. A sibling sentinel remains unchanged. Empty and nonempty pre-existing files are rejected before input lookup. The injected exceptions exercise Python-level unwinding. Real storage exhaustion, process death, network I/O and throughput are outside this experiment.
