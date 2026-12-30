# A zero operating-mode schedule can leave a single-sided heat pump running

The [input dictionary](https://github.com/NatLabRockies/EnergyPlus/blob/02713f12f9d19c8176761306646fe0014478b10d/idd/Energy%2B.idd.in#L78379-L78382) and the [Input Output Reference](https://github.com/NatLabRockies/EnergyPlus/blob/02713f12f9d19c8176761306646fe0014478b10d/doc/input-output-reference/src/overview/group-plant-equipment.tex#L6286-L6300) disagree on 1. Both describe 0 as off and 2 as heating. This test leaves the two availability fields blank, separating it from [mitchute's availability report](https://github.com/NatLabRockies/EnergyPlus/issues/12024).

Start with the three `PlantLoopHeatPump_EIR_AirSource_and_AWHP` examples, scale the load profiles to 5% and use 15 m³ loops to keep the off cases within plant temperature limits. Set `ScheduledModes` with a constant zero schedule. In the heating-only and cooling-only cases the unit still delivered heat transfer in all 144 ten-minute demand intervals each. With both sides and constant 2, cooling ran throughout the summer design day. The [smoke run](replay.md) creates these inputs.

![Measured direction errors](measurements.svg)

On Windows and Linux 26.2.0 and unmodified Linux `02713f12f9d1`, 1,878 of 4,044 demand intervals with command 0 or 2 disagreed on activity. Of these, 942 were active at zero. The local experiment checks each mode against its own equipment type even when there is no companion. It cleared all 1,878 disagreements. It also implements the [signed-count interpretation](https://github.com/NatLabRockies/EnergyPlus/blob/02713f12f9d19c8176761306646fe0014478b10d/doc/input-output-reference/src/overview/group-plant-equipment.tex#L6324-L6330). Across all 13,824 scheduled demand intervals, 6,768 activity and 8,313 count disagreements fell to zero under that interpretation. The categories overlap.

With original loads, 21 brief-control cases all completed after the edit, up from 15. Of nine constant all-day cases, only two completed after the edit, down from seven. The other seven stopped during warmup with four hot and three cold loops. The unit suite passed 2,644 tests. These design days cannot establish annual savings.

Which rule should apply to 1 and to negative commands before changing existing model behavior? The local patch assumes the manual's signed convention. OpenAI Codex assisted with the experiments, changes and write-up.

[Reproduce](replay.md) · [Results](results.json) · [中文说明](zh.md)
