# The reported number of units can be too small for the delivered capacity

In a two-unit C++ example with 20 kW per unit and 30 kW demand, one scheduled unit still delivered 30 kW. The [incremental change](capacity.patch) limits available capacity to the active count and recomputes the part-load ratio while retaining the per-unit basis for power. One unit then delivered 20 kW at PLR 1.0, and two delivered 30 kW at PLR 0.75.

![Peak ten-minute output per scheduled module](measurements.svg)

This experiment depends on [signed schedule handling](scheduled.patch) so the requested and reported unit counts first agree. On Linux `02713f12f9d1`, the original had 3,456 missed demand intervals and 1,198 intervals over the capacity of **reported active units**. Comparing solely by the command would hide missed operation.

With the direction edit alone, the fixed-curve matrix gave 572 excess intervals out of 13,824. There were 188 in heating and 384 in cooling. Using the incremental change brought that count to zero. The highest ten-minute means dropped from 3.080665 to 2.400 kW and from 20.517211 to 16.000 kW for the two single-sided examples. All 18 load-based controls kept identical energy series. All 2,644 C++ tests passed.

There is a cost in the original-load examples. Only 19 of the 21 short-control cases completed after limiting capacity. In a separate 24-case comparison the six cold warmup exits all occurred with a single permitted 40 kW heating unit, including runs without a stop. One 80 kW unit or two permitted units completed. Reversing the case order reproduced these results.

Should a scheduled count impose a hard cap under these conditions? These design-day examples use fixed capacity modifiers. They do not cover general performance curves or annual behavior. OpenAI Codex assisted with the experiments, changes and write-up.

[Reproduce](replay.md) · [Results](results.json) · [中文说明](zh.md)
