# Three checks on energy simulations

**Follow-up** · [Five heat pump experiments with C++ tests, figures and independent replay instructions](heat-pumps/)

[Explore the hourly shading data in Chinese](https://velvet8418.github.io/ai-eval-replays/checks/energy/) · [中文说明](#中文说明)

Run `python -I -B -S -X utf8 verify.py` in this directory with Python 3.11 or later. This offline check reads the three compact records and the chart. It recalculates the comparisons without rerunning a simulator. To repeat a simulation, use the optional probes below with your own installation. All proposed changes are local experiments.

## 1 · The east wall reads the roof

[Tokarzewski’s EnergyPlus report](https://github.com/NatLabRockies/EnergyPlus/issues/12063) describes how the importer removes a legacy trailing `()` label. In a file with two pairs of repeated labels, the east wall received **0.65 instead of 0.25**. All six surfaces still had a schedule. Repeated columns in this example had equal values, so choosing the first or last copy would give the same answer.

In a separate diagnostic with distinct column values, every original build gave the same partition of 51 header pairs. Thirteen lost a surface schedule, six shifted a value, 26 retained only a spurious schedule, and six were unchanged. Removing the physical last header instead of indexing by the count of unique names eliminated all three discrepancies in a local Linux build.

The chart uses a one-zone building with a shading overhang and Golden TMY3 weather. A normal annual export supplied 35,040 quarter-hour samples. I deliberately duplicated columns and appended the legacy marker on re-import. For the two-pair example the east wall's sunlit fraction changed in 4,686 hours and incident radiation in 4,409 hours. The largest simulated zone temperature difference was **1.422539 °C**. The local edit returned all three hourly series to the reference. Counts use a strict difference above one millionth after rounding to six decimals. The data cannot estimate energy savings in a real building.

The Windows and Linux releases were [26.2.0](https://github.com/NatLabRockies/EnergyPlus/tree/4bd7a1f26fb749a83257855aba6760e26c8a3c8f). The Linux builds used [develop at 37a55e0](https://github.com/NatLabRockies/EnergyPlus/blob/37a55e095704cdb4fd862b398e85e983e35a2764/src/EnergyPlus/ScheduleManager.cc). The local edit changes only how the last header is removed in the `Schedule:File:Shading` legacy branch. The chart embeds the two development builds' hourly results. [shading.json](shading.json) includes the short-run mappings and annual fingerprints for all four builds.

```sh
python run_shading.py --exe /opt/EnergyPlus/energyplus --suite control
python run_shading.py --exe /opt/EnergyPlus/energyplus --suite matrix
python annual_shading.py --exe /opt/EnergyPlus/energyplus
```

## 2 · A zero availability schedule still delivers heat

I reproduced [mitchute’s report](https://github.com/NatLabRockies/EnergyPlus/issues/12024) on the two releases and the unmodified development build above. Across the two Chicago design days of the bundled dual-mode air-to-water heat pump example, SQLite reported zero availability in all 288 ten-minute intervals. The unit still delivered **685.727750 kWh of heat** over 144 intervals and **6,828.004304 kWh of cooling** over the other 144. Each thermal series matched its blank-field control to the millijoule. Morning-only schedules left 72 active intervals per mode outside the allowed period.

[heatpump.json](heatpump.json) retains 77 inputs per environment with 225 complete runs and six warmup exits overall. In a separate test, a *mode control* schedule of zero or −2 caused overheating during summer warmup with the prescribed loads. With loads scaled to 5% and both loop volumes raised from 1 to 15 m³, the same two settings resulted in zero output. Changing only availability still had no effect. There were no simultaneous heating and cooling loads or EMS overrides. This initial comparison only used unmodified builds. See the [later availability experiment](heat-pumps/availability/) for the candidate and warmup exits.

For the heating-only example on 26.2.0, 74 electrical readings were negative with both blank and zero availability. The development build had none. The records preserve the signs. Activity here uses positive load-side thermal energy.

```sh
python availability.py --exe /opt/EnergyPlus/energyplus --suite controls
python availability.py --exe /opt/EnergyPlus/energyplus --suite priority
python availability.py --exe /opt/EnergyPlus/energyplus --suite buffered
python availability.py --exe /opt/EnergyPlus/energyplus --suite stops
```

The scripts use same-version example inputs. See `--help` to override their paths. The availability probe defaults to a shorter nine-run check. Its energy samples are integer millijoules. Expected warmup exits in `stops` have diagnostics and no energy series.

## 3 · Fit 48 had identical inputs

[OpenOA at cf17ad9](https://github.com/NatLabRockies/OpenOA/tree/cf17ad9e197c4dce03553a5a617cb8e48529bfc3) uses a fitted cosine curve in its static yaw example. [RHammond2’s earlier report](https://github.com/NatLabRockies/OpenOA/issues/316) is closed. These measurements do not establish a common cause.

Windows and Linux both used Python 3.11.14, NumPy 2.4.6, pandas 2.2.3 and SciPy 1.16.3. Both platforms replayed each other's 280 binned inputs. The largest difference between fitted peak positions was 0.016528106° at fit 48, with matching angle and power inputs. Supplying an analytic Jacobian to `curve_fit` without adjusting tolerances reduced the maximum to 4.18 × 10⁻⁷° at fit 224. The gap at fit 48 was then 4.23 × 10⁻⁹°.

Fit 48 uses angles from −9° to 8° and extrapolates a peak above 36°. Agreement across platforms says little about the true physical angle. In one noise-free synthetic case with a peak at 36.6° and observations within ±9°, both methods estimated about 52.946°. Across 1,248 synthetic cases the largest change between methods was 0.090676° on Linux and 0.257738° on Windows. The exponent derivative uses the logarithm of a positive cosine.

[yaw.json](yaw.json) contains input fingerprints and estimated offsets, including synthetic offsets rounded to 12 decimals. To inspect native fits, place the three yaw scripts in the pinned OpenOA checkout with project test dependencies and the La Haute Borne sample installed. Execute each command in a separate process. The test probe saves pytest's exit status inside the JSON. For synthetic comparisons, run the stress probe before and after exposing the derivative from `yaw52_test.py` as `_cos_curve_jacobian` in the local yaw module. The compact package omits raw plant data and cross-platform input arrays.

```sh
python yaw_probe.py draws.json plain
python yaw52_test.py baseline.json orig
python yaw52_test.py derivative.json jac
python yaw52_stress.py synthetic.json
```

## 中文说明

- **遮阳表错列**　[打开全年逐时图](index.html)。默认展示两组重复表头。把程序版本切到「本地修复」，再切换东墙受光比例。重复列和末尾标记是回读时特意加入的。模拟室温最大差为 1.422539 °C。
- **热泵日程**　双模式样例中，两条可用性日程都为零，供暖和制冷各有 144 段输出。三个环境共 231 次，225 次完成，6 次另设运行模式的对照因预热过热退出。只用负荷侧热量判断活动，保留单供暖样例的负电量。
- **风电偏航**　同一批分箱输入交叉回放，280 次拟合中两端的最大偏差从 0.016528106° 降至约 0.000000418°。窄区间外推仍可能严重偏离真实峰位。

下载整个目录后运行 `python -I -B -S -X utf8 verify.py` 即可离线复算。逐时图也可单独保存打开。上面的完整复跑命令需要另装对应项目。记录只涵盖固定版本及所列样例，没有向上游提交这些改动。

OpenAI Codex assisted with the experiments, code and writing.
