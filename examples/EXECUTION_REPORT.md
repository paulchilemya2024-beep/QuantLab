# Event-driven execution validation

## Configuration

2026-12-30 local run. Seed 42, 400 virtual millisecond steps; quote observations every 5 ms; feed delay 1 ms; order delays 0/2/5 ms; long-only 20-unit inventory cap, 2 bp fee on every fill; single synthetic instrument. All scenarios share the exogenous quote and noise-order instructions. Results are deterministic, conditional on these inputs.

| Order delay (ms) | Submitted orders | Requested units | Filled units | Fill ratio | Signed slippage (ticks/unit) | Fees (tick-value units) | Final marked P&L (tick-value units) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 48 | 753 | 672 | 89.24% | 3.3125 | 1352.9002 | -2795.9002 |
| 2 | 48 | 777 | 700 | 90.09% | 3.5643 | 1409.2170 | -3160.2170 |
| 5 | 47 | 761 | 670 | 88.04% | 3.1119 | 1349.0178 | -2668.0178 |

All scenarios ended with zero inventory, and max observed inventory was 20. Mean observation-to-arrival virtual delays were 1, 3 and 6 ms. All fills had an arrival midpoint.

| Order delay (ms) | Adverse observation-to-arrival movement (ticks/unit) | Arrival-to-fill liquidity cost (ticks/unit) |
|---:|---:|---:|
| 0 | -0.3943 | 3.7068 |
| 2 | -0.0357 | 3.6000 |
| 5 | -0.4507 | 3.5627 |

The decomposition sums to the signed slippage for identical filled units, modulo display rounding. All three synthetic scenarios had negative net P&L. The difference is not a causal estimate of latency cost: the strategy trajectories, order quantities and fills change as delays change. The lower loss in the 5 ms case is not evidence that latency improves trading. There is no market calibration or capital constraint.

Validation checks include chronological observation/decision/arrival ordering, deterministic prefixes, fill quantity conservation, the inventory cap, FIFO lot and cash reconciliation, controlled fee sensitivity, and artifact retrieval via the platform. Reproduce with `python -m quantlab.execution --out reports/execution`.
