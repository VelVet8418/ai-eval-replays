# GLM-V GeoQuest can turn a template error into a zero reward

With the GeoQuest prompt from GLM-V's full_config.yaml, **four eligible answers produced four zeros without reaching the judge**. Direct calls raised ValueError. The batch scorer caught the exception and returned the verifier's minimum reward. One scripted result was genuinely zero, so comparing scores alone would have missed that failed call.

## What disagrees

At [e584620b](https://github.com/zai-org/GLM-V/tree/e584620b056a03545f3038cb7e7f8d83fc67fc14), the [geoguess mapping](https://github.com/zai-org/GLM-V/blob/e584620b056a03545f3038cb7e7f8d83fc67fc14/glmv_reward/configs/full_config.yaml#L17) selects a [prompt](https://github.com/zai-org/GLM-V/blob/e584620b056a03545f3038cb7e7f8d83fc67fc14/glmv_reward/configs/full_config.yaml#L153-L156) with `{place_name}`, `{address}` and `{predict}`. The [verifier](https://github.com/zai-org/GLM-V/blob/e584620b056a03545f3038cb7e7f8d83fc67fc14/glmv_reward/src/glmv_reward/verifiers/geoquest_verifier.py#L91-L117) requires `{question}`, `{predict}` and `{label}` before formatting. Its actual formatter supplies the three geographic fields. [RewardSystem](https://github.com/zai-org/GLM-V/blob/e584620b056a03545f3038cb7e7f8d83fc67fc14/glmv_reward/src/glmv_reward/reward_system.py#L114-L119) logs judge errors and substitutes the minimum.

The [local proposal](geoquest.patch) adjusts two lines in the verifier, changing the required field names and their error message. It also adds four pytest cases. No upstream change is assumed. A proposed requirement for all three fields would need a compatibility review for custom prompts.

| Fixture | Scripted score | Original batch | Probe batch | Judge calls in batch, original → probe |
| --- | ---: | ---: | ---: | ---: |
| Full credit | 1 | 0 | 1 | 0 → 1 |
| Partial credit | 0.5 | 0 | 0.5 | 0 → 1 |
| Zero credit | 0 | 0 | 0 | 0 → 1 |
| Exactly 50 characters | 0.25 | 0 | 0.25 | 0 → 1 |
| 51 characters | No call expected | 0 | 0 | 0 → 0 |

[Paired observations](cases.csv) reuse the same five fixtures for direct and batch calls. The final row checks the existing length guard. Three separate controls remove one geographic field at a time and require the probe to reject the incomplete template before calling the judge.

## Native package check

[Windows results](native-windows.json) and [Linux results](native-linux.json) agree on all outcomes with CPython 3.12.4. Both records include the interpreter, dependency versions, input digests and observed scores. [native.py](native.py) imports the package directly, loads the complete YAML via RewardSystem.from_yaml and verifies the geoguess registry mapping. It replaces only the GeoQuest judge request with an exact-prompt local function. The five cases above produce the same results in both the native and isolated comparisons.

A sixth answer adds long Chinese and English paragraphs inside the thinking tags of the full-credit case. It passes the outer format check. The default LanguageMixVerifier rejects it before extraction in both variants. Both extracted values are absent and the reward stays zero. Repeating the original single-language answer on the cached verifier gives 0 on the base and 1 on the candidate. Two VQA exact matches score 1 each in both runs.

| GeoQuest pytest scope | Passed | Failed |
| --- | ---: | ---: |
| Original tests on original code | 2 | 0 |
| Added tests on original code, including original tests | 3 | 3 |
| Same six tests with the proposed fix | 6 | 0 |

On the original code the configured prompt never reaches the judge. Two further failures concern diagnostics. The old exception names neither place_name nor address. The predict check already passes.

Use a disposable LF checkout of the commit linked above with the package dependencies and pytest installed. The runner verifies the bytes of 52 package Python files and the full YAML before import. From this directory in a POSIX shell, set ROOT to the absolute path of that checkout.

~~~sh
PATCH="$PWD/geoquest.patch"
geo_tests() {
  (cd "$ROOT/glmv_reward" && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH=src python -B -m pytest -p no:cacheprovider -q tests/geoquest)
}
python -I -B native.py "$ROOT/glmv_reward" base
geo_tests
git -C "$ROOT" apply --check "$PATCH"
git -C "$ROOT" apply --include=glmv_reward/tests/geoquest/test_geoquest_template.py "$PATCH"
geo_tests  # Expect three failures. Continue after this command.
git -C "$ROOT" apply --include=glmv_reward/src/glmv_reward/verifiers/geoquest_verifier.py "$PATCH"
python -I -B native.py "$ROOT/glmv_reward" candidate
geo_tests
~~~

## Standard-library replay

Use Python 3.10+ and Git. Supply a local GLM-V repository already containing the pinned commit and the six blobs in [hashes.json](hashes.json). No checkout changes are needed. From this directory, run

~~~sh
python -I -B -S replay.py /path/to/GLM-V --check
~~~

Omit --check to print fresh CSV. The script verifies the raw Git blobs and extracts just the prompt literal from the pinned YAML. Its 4,221-character content was independently checked using a full PyYAML parse and the geoguess mapping. The script checks the same prompt digest using only the standard library.

For each eligible answer the expected prompt is built independently by literal substitution. A local function returns a fixed numeric JSON score only for that exact prompt, preserving all example braces and checking all three inserted values. The replay checks every prompt and its multiplicity, both extracted strings and the ordered batch rewards. All answer and reference strings use the required outer tags and box delimiters. The location and scores are synthetic.

The loader removes project imports and the msgspec import from pinned modules. It supplies the actual upstream text helpers, list helper and base verifier, plus lightweight configuration, factory and logging stand-ins and the local judge. The executed verifier, answer-format checks, threaded get_reward path, extraction and exception handling come from the pinned files. Language-mixing checks and reward-file output are disabled. These substitutions apply only to the standard-library replay. Neither run estimates real scoring accuracy or frequency. No image, remote judge, model, GPU or deployment was used. Pytest coverage was limited to tests/geoquest.

## Scope and source

The [upstream Apache 2.0 license](https://github.com/zai-org/GLM-V/blob/e584620b056a03545f3038cb7e7f8d83fc67fc14/LICENSE) covers the separately supplied source. The local patch includes minimal upstream context and marks the proposed changes. A [license copy](NOTICE-GLM-V.txt) accompanies it. On 2026-12-23, the nine open PR file lists reviewed showed no change to the GeoQuest verifier, full_config.yaml or reward_system.py. [#297](https://github.com/zai-org/GLM-V/pull/297) addressed counting and [#299](https://github.com/zai-org/GLM-V/pull/299) chart tolerance. The review cannot exclude unlisted work or discussions using different terms.
