# Hot-water properties change the heating design size by 4.55 kW

[Tokarzewski](https://github.com/NatLabRockies/EnergyPlus/issues/12080) identified the missing equipment type in `EIRPlantLoopHeatPump::sizeLoadSide`. The original condition used chilled-water properties at 5.05 °C for `HeatPumpAirToWaterHeating`. The [candidate diff](sizing.patch) selects hot-water properties at 60 °C for that heating type and checks total capacity against the design flow, temperature difference and fluid properties.

![Heating capacity over three temperature differences](measurements.svg)

| Heating-only example, 11 K, sizing factor 1.0 | Original | Candidate |
|---|---:|---:|
| Heating design capacity, W | 230,862.60 | 226,308.06 |
| Rated airflow, m³/s | 25.071737 | 24.577113 |
| Water flow, L/s | 5 | 5 |

Both Linux builds use `02713f12f9d1`. The stronger C++ assertion failed on the original implementation with 2,098.751 W against 2,057.346 W expected. With the change, 2,643 unit tests and all 89 shuffled plant and heat-pump tests passed. In design-day runs all 20 automatically sized heating cases agreed with the hot-water calculation. Five cooling controls and two user-set heating capacities remained unchanged.

Windows and Linux 26.2.0 reproduced the original numbers. One synthetic dual-autosizing case reached the HVAC iteration limit 15 times on each release. Neither development build emitted these warnings. These are design-day simulations. Only Linux was rebuilt. OpenAI Codex assisted with implementation, testing and writing.

[Reproduce](replay.md) · [Results](results.json) · [Input generator](sizing.py) · [中文说明](zh.md)
