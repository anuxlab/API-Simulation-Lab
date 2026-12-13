# B-100k — Scale benchmark: 100,000 logical requests (M/M/c, ρ=0.8)

| metric | value |
|---|---|
| requests_offered | 100090 |
| requests_completed | 100085 |
| sim_seconds | 250.0 |
| wall_s | 0.94 |
| events | 200425 |
| events_per_s | 214295 |
| requests_per_wall_s | 107011 |
| speedup_vs_realtime | 267.3 |
| peak_rss_mb | 17.0 |
| rho | 0.8 |
| mean_ms_sim | 24.46 |
| mean_ms_theory | 24.09 |
| mean_err_pct | 1.51 |
| p50_ms | 18.62 |
| p99_ms | 100.23 |
| p999_ms | 146.02 |
| python | 3.12.16 |
| platform | Linux-7.0.0-1020-azure-x86_64-with-glibc2.43 |
| version | 0.1.0 |
| git_sha | c423705ded1a |

Accuracy is judged against the analytical M/M/c mean (Erlang-C). `speedup_vs_realtime` = simulated seconds per wall second.
