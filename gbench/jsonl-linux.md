# Linux check of gbench PR 142

On Linux, the original and proposed JSONL tests both passed against the byte-exact reader. Introducing a reader that silently normalizes line endings exposed the difference. **The original test still passed. The proposed test failed at its CRLF digest assertion.**

| Test scope | [Base e65c8690](https://github.com/google-deepmind/gbench/tree/e65c86906ed90825f182f5f43b2f4d5ba5f3837e) | [PR af1aa69a](https://github.com/google-deepmind/gbench/pull/142/commits/af1aa69a4a807e54cf14f7649c683c286c60ac41) |
| --- | --- | --- |
| Focused test, original reader | 1 passed | 1 passed |
| Focused test, deliberately incorrect reader | 1 passed | 1 failed as expected |
| Runner inputs module, original reader | Unmeasured | 98 passed |
| Two other scaffold modules, original reader | Unmeasured | 337 passed, 1 skipped |

The focused test belongs to the 98-test module. Both runs of this comparison reproduced the counts. The skip at test_scaffold.py line 1122 requires a checkout with Git metadata. The Linux test directory contained selected tracked text files from Git blobs, with no checkout metadata. The [record](jsonl-linux.json) includes the exact commits, file SHA-256 digests, reader mutation digest, test targets and installed versions. The original.py entry identifies the base version of tests/test_scaffold_runner_inputs.py.

## Repeat in disposable copies

Use CPython 3.12.4 on Linux x86-64 and Git. The recorded installation used uv 0.9.21 and binary wheels from PyPI. In an activated clean virtual environment, install the direct packages below. For exact transitive versions, use the packages list in jsonl-linux.json.

~~~sh
uv pip install --only-binary :all: --index-url https://pypi.org/simple pytest==9.1.1 huggingface-hub==1.23.0 pydantic==2.13.4 requests==2.34.2 aiohttp==3.14.5 numpy==1.26.4
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
focus=tests/test_scaffold_runner_inputs.py::test_the_custom_jsonl_is_pinned_by_content_not_path
python -B -m pytest -p no:cacheprovider -q -rs --tb=short "$focus"
~~~

Run the focused command in each revision. On the proposed revision, also run the unmodified reader with both scopes below.

~~~sh
python -B -m pytest -p no:cacheprovider -q -rs --tb=short tests/test_scaffold_runner_inputs.py
python -B -m pytest -p no:cacheprovider -q -rs --tb=short tests/test_scaffold.py tests/test_scaffold_knobs_and_fingerprint_refresh.py
~~~

For the negative control, use separate scratch copies of both revisions. Replace the single occurrence of `Path(path).read_bytes()` in gbench/core/scaffold.py with `Path(path).read_text(encoding="utf-8").encode("utf-8")`. Repeat only the focused command. This makes the CRLF file hash as LF. Production code in the PR is unchanged.

The submitted test is the only file differing between these commits. The comparison switched that file in the same isolated tree and verified the original hashes again after both runs. The tree included the Python imports, pytest fixtures, golden JSON files and container definition text needed for these tests. A full checkout may also exercise the Git-specific check and additional resources. No model service, GPU, full CI run or maintainer action was involved.
