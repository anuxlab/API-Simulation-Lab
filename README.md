# api-chaos-lab (DRAFT 1)

Work in progress. See DRAFT_NOTES.md.

<!-- RESULTS:START -->
| ID | Level | Experiment | Hypothesis checks | Scale / seeds | Latest run | Report |
|---|---|---|---|---|---|---|
| E01 | L1 | Sequential requests (closed loop, 1 client) | ✅ 3/3 | full / 10 | `20261212-035506_fundamentals` | [report](results/latest/E01/report.md) |
| E02 | L1 | Concurrent burst: 1,000 requests arrive at t=0 | ✅ 2/2 | full / 10 | `20261212-035506_fundamentals` | [report](results/latest/E02/report.md) |
| E03 | L1 | Fixed-rate traffic sweep vs capacity (ρ = 0.2 … 1.2) | ✅ 3/3 | full / 10 | `20261212-035506_fundamentals` | [report](results/latest/E03/report.md) |
| E04 | L1 | Variable-rate traffic: ramp, sine wave, triangle | ✅ 2/2 | full / 10 | `20261212-035506_fundamentals` | [report](results/latest/E04/report.md) |
| E05 | L1 | Request-size variation and head-of-line blocking | ✅ 2/2 | full / 10 | `20261212-035506_fundamentals` | [report](results/latest/E05/report.md) |
| E06 | L1 | Service-time distributions at identical mean | ✅ 2/2 | full / 10 | `20261212-035506_fundamentals` | [report](results/latest/E06/report.md) |
| E07 | L2 | Sudden traffic spike (100 → 3,000 rps for 6 s) — queue policy comparison | ✅ 2/2 | full / 10 | `20261212-035743_overload` | [report](results/latest/E07/report.md) |
| E08 | L2 | Gradual overload (ramp 50 → 1,000 rps): find the knee, observe goodput collapse | ✅ 3/3 | full / 10 | `20261212-035743_overload` | [report](results/latest/E08/report.md) |
| E09 | L2 | Queue saturation: bounded vs unbounded queue size at sustained 1.3× overload | ✅ 2/2 | full / 10 | `20261212-035743_overload` | [report](results/latest/E09/report.md) |
| E10 | L2 | Queue discipline under overload: FIFO vs LIFO vs priority vs SJF vs fair | ✅ 2/2 | full / 10 | `20261212-035743_overload` | [report](results/latest/E10/report.md) |
| E11 | L2 | Admission control: 429 rate limiting vs 503 load-shedding vs priority-aware shedding | ✅ 2/2 | full / 10 | `20261212-035743_overload` | [report](results/latest/E11/report.md) |
| E12 | L2 | Backpressure: unbounded buffer vs drop-on-full vs blocking the producer | ✅ 4/4 | full / 10 | `20261212-035743_overload` | [report](results/latest/E12/report.md) |
| X01 | L1 | Open-loop vs closed-loop load generation under overload | ✅ 2/2 | full / 10 | `20261212-035506_fundamentals` | [report](results/latest/X01/report.md) |
<!-- RESULTS:END -->
