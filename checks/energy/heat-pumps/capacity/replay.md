# Reproduce the measurements

## Recount saved observations

With Python 3.10+ in this directory, run `python -I -B -S -X utf8 verify.py`. It checks the local file inventory and rebuilds `results.json` from the pinned observations. It runs offline with the Python standard library. `records.b64` contains line-wrapped Base64 of zlib-compressed UTF-8 JSON. Hashes check consistency. Independent simulation requires a separate installation or a build.

## Quick run

Use an EnergyPlus executable with its matching example files. Set `--examples` to the checkout's `testfiles` directory for a development build. For release installations the script looks for `ExampleFiles` beside the executable by default.

```sh
python3 -I -B -S -X utf8 capacity.py --exe /path/to/energyplus --suite pilot --jobs 2
```

The before build already includes `scheduled.patch`. The regression is against that build, so do not apply the incremental `capacity.patch` directly to pristine sources. For the original reference, also run the three `capacity.py` suites on the untouched baseline. The `limit` suite uses 5% loads, 15 m³ loops and constant capacity modifiers. The final two case fields are heating and cooling watts per unit. For `isolate.py` the three-character profile selects the heating count, cooling count and event (N for no pause, U or V for a brief pause). It keeps the original demand and varies the high-speed heating rating. All capacity results use Linux development builds.

## Compare Linux builds

Use a fresh worktree, Git, Ninja, a C++20 toolchain and CMake. Run the following in this evidence directory after setting `repo` to an existing EnergyPlus checkout that has the pinned commit. The intermediate build checks the regression tests against the implementation before the edit. Output is written outside the evidence directory.

```sh
set -eu
repo=/path/to/EnergyPlus
bundle="$PWD"
work="$(mktemp -d)"
git -C "$repo" worktree add --detach "$work/src" 02713f12f9d19c8176761306646fe0014478b10d
cd "$work/src"
git apply "$bundle/scheduled.patch"
git apply --check "$bundle/capacity.patch"
cmake -S . -B "$work/build" -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_CXX_FLAGS_RELEASE="-O1 -DNDEBUG" -DCMAKE_C_FLAGS_RELEASE="-O1 -DNDEBUG" \
  -DBUILD_TESTING=ON -DENABLE_PCH=ON -DENABLE_LTO=OFF -DLINK_WITH_PYTHON=OFF \
  -DBUILD_FORTRAN=OFF -DBUILD_PACKAGE=OFF -DENABLE_UNITY=OFF
products="$work/build/Products"
build() {
  cmake --build "$work/build" -j 4 --target energyplus energyplus_tests
}
unit() {
  (cd "$work/build/tst/EnergyPlus/unit" && "$products/energyplus_tests" "$@")
}
run_cases() {
  stage="$1"
  driver="$2"
  shift 2
  for suite in "$@"
  do
    python3 -I -B -S -X utf8 "$bundle/$driver.py" \
      --exe "$products/energyplus" --examples "$work/src/testfiles" \
      --jobs 2 --suite "$suite" --json > "$work/$stage-$driver-$suite.json"
  done
}
measure() {
  run_cases "$1" capacity limit pilot repeat
  run_cases "$1" isolate diagnose reverse
  run_cases "$1" modes audit pulse native ems
}
build
unit
measure before
git apply --include='tst/EnergyPlus/unit/*' "$bundle/capacity.patch"
build
if unit --gtest_filter='*AWHP*:*AirToWater*'
then
  echo "Regression unexpectedly passed before the edit" >&2
  exit 1
fi
git apply --include='src/EnergyPlus/*' "$bundle/capacity.patch"
build
unit --gtest_filter='*AWHP*:*AirToWater*'
unit --gtest_filter='*Plant*:*HeatPump*:*AWHP*:*AirToWater*' \
  --gtest_shuffle --gtest_random_seed=30062
unit
measure after
printf 'Compare the JSON files in %s\n' "$work"
```

Check the failing test names and diagnostics in the intermediate run. A build failure or an unrelated failure provides no evidence of this defect. Each stage above runs before rebuilding. If keeping separate copies of the products, check which shared library each executable actually loads. The recorded runs used separate Linux directories, `$ORIGIN`, and `ldd` to check the library identity.

The CPU builds used GCC 14.4.0 and CMake 4.0.3. The source snapshot matched 11,737 Git file objects and omitted seven macOS launcher symlinks. Its version banner lacked Git metadata. The full revision above identifies the sources. Release controls, where present, used 26.2.0 (`4bd7a1f26fb749a83257855aba6760e26c8a3c8f`). No executable, weather file or complete input deck is bundled.

The examples cover two design days. Keep failed warmups out of energy totals. For interval comparisons, match the design day and the ten-minute end time. Time series may be stored once in `table` and referenced by hash from multiple `records`. Thermal and electrical interval energies use integer millijoules. The evidence includes repeated runs and overlapping controls across studies. Do not add their counts as independent samples.
