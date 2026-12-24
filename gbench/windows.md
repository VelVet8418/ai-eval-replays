# Windows and a byte-exact JSONL fixture

[Linux cross-check of the submitted file](jsonl-linux.md) · All 98 tests in the file passed. A text-normalizing reader escaped the old Linux test and failed the new CRLF assertion.

[Merged PR #142](https://github.com/google-deepmind/gbench/pull/142) · [Review](https://github.com/google-deepmind/gbench/pull/142#pullrequestreview-6484884565) · [Commit on main](https://github.com/google-deepmind/gbench/commit/e235c2c480257d83eafb92facbb4db668044b9b0) · [Exact submitted patch](windows-jsonl-submitted.patch)

Google DeepMind merged this test on 23 December 2026 UTC. [Twelve checks succeeded and four were skipped](https://github.com/google-deepmind/gbench/pull/142/checks). The change touched one test file. Production hashing and the stress benchmark were unchanged.

The submitted revision names the expected CRLF digest in a local variable to keep the assertion short. I repeated the original failure, the fix, the deliberately incorrect reader and all 98 tests in the file on Windows against that revision. The leak check passed. Ruff still reported the same existing diagnostics in the package and the same 103 in this file after allowing for shifted line numbers. The 219-test combined run below used the earlier formatting and a separate, unsubmitted histogram change.

The [pinned test](https://github.com/google-deepmind/gbench/blob/e65c86906ed90825f182f5f43b2f4d5ba5f3837e/tests/test_scaffold_runner_inputs.py#L158-L167) writes three files with default text translation. The expected digest is for a file ending in LF. On Windows, CPython 3.12.4 wrote CRLF. The [production implementation](https://github.com/google-deepmind/gbench/blob/e65c86906ed90825f182f5f43b2f4d5ba5f3837e/gbench/core/scaffold.py#L1579-L1586) hashes the bytes on disk.

The [test-only change](windows-jsonl.patch) writes the three LF inputs as bytes. A fourth input carries the same first record with CRLF. Its digest and identity must differ. Hashing user files, the public method version and the CI selection are unchanged.

| Windows run | Result |
|---|---|
| Original focused test | Failed the expected digest comparison |
| Candidate focused test | Passed |
| Candidate test with a deliberately incorrect text-normalizing reader in a temporary copy | Failed the new CRLF comparison |
| Entire test_scaffold_runner_inputs.py with only this change | 98 passed |
| That file with test_perf_method.py and test_stress.py and both changes applied | 219 passed |

The combined count includes overlapping tests. These are local results. The [passing upstream Windows job](https://github.com/google-deepmind/gbench/actions/runs/51245780644/job/158292905015) did not [select this test](https://github.com/google-deepmind/gbench/blob/e65c86906ed90825f182f5f43b2f4d5ba5f3837e/.github/workflows/test.yml#L174-L205). The [separate Linux and Windows file probes](jsonl-platforms.json) compare fixture bytes only.

## Repeat on a clean checkout

Use the revision linked above with its test dependencies. Run this command before and after applying windows-jsonl.patch in a disposable copy.

~~~sh
python -m pytest -q tests/test_scaffold_runner_inputs.py::test_the_custom_jsonl_is_pinned_by_content_not_path
~~~

## Other Windows observations

Two extended checks failed on the pinned base and with the histogram candidate in place. One localhost stress test observed client P99 below the 0.8 ms lower bound in both runs. The SpecDec error-formatting test referenced SIGKILL, absent on this Windows interpreter. Local GPU serving is outside the project's Windows client scope. Both observations remain separate from the two patch proposals. The perf payload tests gave 28 passes and one skip per version using a consistent subprocess environment. A local Gemma tokenizer was unavailable. These checks provide no full-suite or live-server guarantee.
