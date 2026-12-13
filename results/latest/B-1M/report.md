# B-1M — Scale benchmark: 1,000,000 logical requests (M/M/c, ρ=0.8)

| metric | value |
|---|---|
| requests_offered | 999290 |
| requests_completed | 999268 |
| sim_seconds | 2500.0 |
| wall_s | 8.79 |
| events | 1999558 |
| events_per_s | 227527 |
| requests_per_wall_s | 113705 |
| speedup_vs_realtime | 284.5 |
| peak_rss_mb | 17.7 |
| rho | 0.8 |
| mean_ms_sim | 24.04 |
| mean_ms_theory | 24.09 |
| mean_err_pct | -0.21 |
| p50_ms | 18.26 |
| p99_ms | 98.27 |
| p999_ms | 146.02 |
| python | 3.12.16 |
| platform | Linux-7.0.0-1020-azure-x86_64-with-glibc2.43 |
| version | 0.1.0 |
| git_sha | c423705ded1a |

Accuracy is judged against the analytical M/M/c mean (Erlang-C). `speedup_vs_realtime` = simulated seconds per wall second.
