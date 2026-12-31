# Native limit order book validation

## Workload

2026-12-30 local Windows run, Python 3.14, GCC 16.2.0, C++17, -O3. Independent reference and native replay of deterministic, artificial streams with 10,000 events each. Every fill and event snapshot matched exactly as text records (line endings normalized). Quantity checksum checked for repeated replay.

| Seed | Events | Fills | Matched units | Mean two-sided spread (ticks) |
|---|---:|---:|---:|---:|
| 42 | 10,000 | 5,869 | 49,038 | 22.879 |
| 7 | 10,000 | 5,951 | 49,350 | 22.773 |
| 99 | 10,000 | 5,817 | 48,292 | 22.844 |

## Native throughput

100 repeats of the 10,000-event seed-42 stream: **1,000,000 events, 0.462511 seconds, approximately 2.16 million events/second**, matched unit checksum 4,903,800. One measurement, single thread, local developer machine; other tasks may have been running simultaneously. Includes book initialization, matching, fill vector creation and top-of-book snapshot; excludes input parsing and output writes. This is a synthetic microbenchmark, not an exchange throughput claim, stable latency estimate, or comparison to another system.

Reproduce with `python -m native.validate --count 10000`. The benchmark value varies by machine, compiler, runtime load and workload. The portable Python research profile produces full CSV artifacts independently of the native benchmark.
