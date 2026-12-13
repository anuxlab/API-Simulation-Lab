# B-10M — Scale benchmark: 10,000,000 logical requests (M/M/c, ρ=0.8)

| metric | value |
|---|---|
| requests_offered | 9998858 |
| requests_completed | 9998854 |
| sim_seconds | 25000.0 |
| wall_s | 115.7 |
| events | 19998712 |
| events_per_s | 172850 |
| requests_per_wall_s | 86421 |
| speedup_vs_realtime | 216.1 |
| peak_rss_mb | 17.8 |
| rho | 0.8 |
| mean_ms_sim | 24.06 |
| mean_ms_theory | 24.09 |
| mean_err_pct | -0.11 |
| p50_ms | 18.26 |
| p99_ms | 98.27 |
| p999_ms | 146.02 |
| python | 3.12.16 |
| platform | Linux-7.0.0-1020-azure-x86_64-with-glibc2.43 |
| version | 0.1.0 |
| git_sha | c423705ded1a |

Accuracy is judged against the analytical M/M/c mean (Erlang-C). `speedup_vs_realtime` = simulated seconds per wall second.
