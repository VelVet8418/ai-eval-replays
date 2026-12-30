# Heating and cooling availability can be ignored at zero

[mitchute](https://github.com/NatLabRockies/EnergyPlus/issues/12024) traced the missing availability check. The [candidate diff](availability.patch) retains the schedule for each mode, follows the off path at zero before requesting flow, and excludes an unavailable companion's load when allocating units. Blank and nonzero fields retain their documented behavior.

![Thermal output before and after a ten-minute stop](measurements.svg)

On Linux `02713f12f9d1` two regression tests failed with unmodified production code. After the edit, all 2,644 C++ tests passed, including 90 plant and heat-pump tests run in shuffled order.

| Design-day inputs per build | What changed |
|---|---|
| 51 pairs with brief stops and controls, original loads and loop volumes | All 64 requested interruptions went from active to zero thermal and electrical output. All resumed in the next interval. |
| 123 pairs with 5% loads and 15 m³ loops | Active intervals at zero availability fell from 4,824 per side to zero. All 14,544 previously active and available intervals remained active. |
| 21 pairs including longer stops, original loads and loop volumes | All baseline runs finished. The candidate completed 14, two with water-property warnings. Five hot and two cold plant loops stopped during warmup. |

The heating-only example retained its EMS defrost program. These tests did not use EMS to control operating mode. Zero availability takes precedence over a mode request in this candidate. Precedence with an explicit EMS request remains a question for review. The separate operating-mode schedule at −2 already gave no output on either build in the paired example.

Failed runs are excluded from energy comparisons. The recovery peak in the figure illustrates why the pause alone cannot predict savings. The candidate was tested on Linux CPU design days. OpenAI Codex assisted with implementation, testing and writing.

[Reproduce](replay.md) · [Results](results.json) · [Input generator](availability.py) · [中文说明](zh.md)
