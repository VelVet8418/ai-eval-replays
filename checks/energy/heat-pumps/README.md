# When should an air-to-water heat pump be off?

In one design-day simulation a zero EMS command left the cooling side running all day. Exchanging the two `PlantLoop` objects in the input file moved the unwanted output to the heating side. Changing the loop names alone had no effect.

![Active intervals with a constant zero EMS command](ems/measurements.svg)

The five experiments below isolate sizing, availability and dispatch in [EnergyPlus development sources](https://github.com/NatLabRockies/EnergyPlus/tree/02713f12f9d19c8176761306646fe0014478b10d). Each directory includes a figure, input generator, candidate diff, recorded observations, and a Python checker. The [original availability check](../#2--a-zero-availability-schedule-still-delivers-heat) used an earlier revision.

| Question and replay | Observation on the listed examples | Important boundary |
|---|---|---|
| [Which water temperature sets heating capacity?](sizing/) | Using hot-water properties changed the heating-only design size from 230,863 to 226,308 W. | Based on [Tokarzewski’s report](https://github.com/NatLabRockies/EnergyPlus/issues/12080). Seven control cases kept the same capacities. |
| [Does a zero availability value stop the pump?](availability/) | The candidate stopped all 64 brief interruptions and output resumed in the following interval. | Based on [mitchute’s report](https://github.com/NatLabRockies/EnergyPlus/issues/12024). Seven of 21 original-load cases including longer stops failed warmup. |
| [Which direction does the mode schedule select?](scheduled/) | Commands 0 and 2 gave 1,878 activity disagreements in 4,044 demand intervals. A signed schedule experiment cleared them. | The manual and input dictionary disagree on command 1. |
| [Can one permitted unit deliver more than its capacity?](capacity/) | Limiting capacity to active units cleared 572 excess intervals after correcting direction. | One 40 kW heating unit could leave too little capacity for warmup, even without a pause. |
| [Which side receives an EMS stop?](ems/) | In 2,888 off intervals, 2,312 retained output. Acting on the shared zero command stopped both sides. | Typed actuator names were rejected. Six additional positive-count differences appeared on restart. |

## Recheck without EnergyPlus

Run `python -I -B -S -X utf8 verify.py` in this directory using Python 3.10 or newer. The check verifies each file inventory, decodes the saved observations and recomputes the five summaries. It also checks that the capacity study starts from the exact signed-schedule implementation and that the availability control is the same change in both experiments. Each study's `replay.md` describes how to run new simulations. The packaged checks read local records and require no network access.

Use the sizing or availability patch individually against the pinned source. The final three directories are experiments around open interpretation questions. The capacity patch applies **after** the signed schedule edit. Keep the shared EMS experiment separate. Applying every change at once would make the comparisons misleading.

The design days use the public `PlantLoopHeatPump_EIR_AirSource_and_AWHP` examples. To observe prolonged shutdown without exhausting the loop buffer, selected trials use 5% loads and 15 m³ loops. Runs that exit during warmup have no measured energy. Counts across directories include shared controls and repeated executions. These measurements cannot estimate annual energy savings.

The original simulator and example files are supplied separately. Each directory contains the [upstream license](sizing/EnergyPlus-license.txt). OpenAI Codex assisted with the changes, experiments, figures and text. These are independent measurements.

## 中文索引

[供暖自动选型](sizing/zh.md) · [可用性日程](availability/zh.md) · [正负运行模式](scheduled/zh.md) · [单台容量](capacity/zh.md) · [EMS 停机与环路顺序](ems/zh.md)

前两组各对应一条上游缺陷报告。后三组保留为可以复查的实验，分别列明文档分歧、供暖不足导致的预热退出，以及正指令台数仍不一致的情况。
