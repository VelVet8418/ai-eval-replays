# Exchanging two PlantLoop objects changes which mode ignores a zero EMS command

In the public dual-mode air-to-water example, set `EMSControlled`, leave both availability fields blank and set the `TEST_AWHP / HeatPump:AirToWater / Operating Mode` actuator to zero after the HVAC managers run. Use 5% of the example loads and 15 m³ loops. The EMS output matched the command at each HVAC timestep.

With the heating loop first, heating was off but cooling ran for all 144 ten-minute demand intervals. Exchange only the two complete `PlantLoop` objects and the counts become 144 heating and zero cooling. Changing the loop names alone leaves the result unchanged. Reversing run order reproduces the same result. All four load-based controls have identical energy series.

![Activity at constant zero by loop order](measurements.svg)

The actuator dictionary lists just one shared key. [EMSManager](https://github.com/NatLabRockies/EnergyPlus/blob/02713f12f9d19c8176761306646fe0014478b10d/src/EnergyPlus/EMSManager.cc#L2094-L2145) keeps the first registration. In Windows and Linux 26.2.0 and Linux `02713f12f9d1`, 2,312 of 2,888 off intervals in 32 EMS cases still had thermal and electric output. The Linux experiment handles an explicit zero on either side of the shared key before requesting flow. It cleared all 2,312. All 6,328 positive intervals retained thermal activity. The unit suite passed 2,643 tests.

The [manual](https://github.com/NatLabRockies/EnergyPlus/blob/02713f12f9d19c8176761306646fe0014478b10d/doc/input-output-reference/src/overview/group-plant-equipment.tex#L6291-L6298) names separate `:Heating` and `:Cooling` actuators. All four typed-name probes were rejected per build. A single-sided constant 2 still gave no output. Treating a positive command as a unit count, disagreements increased from 1,008 to 1,014. The six additional differences occur on recovery. No change to positive command semantics is proposed.

Should the shared key control both sides, or should the documented mode-specific keys take precedence? This is an independent design-day experiment. OpenAI Codex assisted with the experiments, changes and write-up.

[Reproduce](replay.md) · [Results](results.json) · [中文说明](zh.md)
