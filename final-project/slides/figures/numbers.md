# Numbers of the slides and where they come from

Written by `scripts/slide_figures.py`. Factorial values: mean over the 100 runs (seed 1, runs 1 to 100), TXOP 0, pose off unless stated. For the trace test: open the source and find the value.

| Slide | Value | Meaning | Source |
| :--- | ---: | :--- | :--- |
| 4 | 11.22 Mb/s | AC_VO throughput at 30 Mb/s, baseline (paper: 12.8) | results/factorial/summary.csv |
| 4 | 2.73 Mb/s | AC_VI throughput at 30 Mb/s, baseline (paper: 1.3) | results/factorial/summary.csv |
| 3 | 27 | AC_VI MSDUs of station 0 in 100 ms, poisson, 3 Mb/s per AC | results/example/poisson-0-0.pcap (2.0 to 2.1 s) |
| 3 | 28 | AC_VI MSDUs of station 0 in 100 ms, xr, 3 Mb/s per AC | results/example/xr-0-0.pcap (2.0 to 2.1 s) |
| 5 | 5 | MSDUs of the example eye buffer pair (2 eye buffers) | results/example/xr-0-0.pcap, first eye buffer pair of station 0 after 2 s |
| 5 | 0.19 ms | example: MSDU 1 starts on the channel | results/example/xr-0-0.pcap, first eye buffer pair of station 0 after 2 s |
| 5 | 0.53 ms | example: MSDU 2 starts on the channel | results/example/xr-0-0.pcap, first eye buffer pair of station 0 after 2 s |
| 5 | 0.83 ms | example: MSDU 3 starts on the channel | results/example/xr-0-0.pcap, first eye buffer pair of station 0 after 2 s |
| 5 | 1.13 ms | example: MSDU 4 starts on the channel | results/example/xr-0-0.pcap, first eye buffer pair of station 0 after 2 s |
| 5 | 1.73 ms | example: MSDU 5 starts on the channel | results/example/xr-0-0.pcap, first eye buffer pair of station 0 after 2 s |
| 5 | 2 | example: data frames of other streams and ACs that start between the generation and the start of the last MSDU | results/example/xr-0-0.pcap, first eye buffer pair of station 0 after 2 s |
| 5 | 1.79 ms | example: last MSDU received (frame delay) | results/example/xr-0-0.pcap, first eye buffer pair of station 0 after 2 s |
| 5 | 0.10 ms | Poisson: the first AC_VI packet of station 0 after 2 s starts on the channel | results/example/poisson-0-0.pcap |
| 6 | 1.02 ms | AC_VI 99 % delay at 1.5 Mb/s, Poisson (baseline) (95 % CI ± 0.01, runs 5 to 95 %: 1.00 to 1.05) | results/factorial/summary.csv |
| 6 | 2.20 ms | AC_VI 99 % delay at 3 Mb/s, Poisson (baseline) (95 % CI ± 0.01, runs 5 to 95 %: 2.10 to 2.30) | results/factorial/summary.csv |
| 6 | 5.04 ms | AC_VI 99 % delay at 4.5 Mb/s, Poisson (baseline) (95 % CI ± 0.04, runs 5 to 95 %: 4.65 to 5.40) | results/factorial/summary.csv |
| 6 | 1.88 ms | AC_VI 99 % delay at 1.5 Mb/s, XR (change) (95 % CI ± 0.03, runs 5 to 95 %: 1.70 to 2.20) | results/factorial/summary.csv |
| 6 | 4.80 ms | AC_VI 99 % delay at 3 Mb/s, XR (change) (95 % CI ± 0.11, runs 5 to 95 %: 4.10 to 5.80) | results/factorial/summary.csv |
| 6 | 9.18 ms | AC_VI 99 % delay at 4.5 Mb/s, XR (change) (95 % CI ± 0.20, runs 5 to 95 %: 7.84 to 11.05) | results/factorial/summary.csv |
| 6+ | 100.0 % | Frames within 10 ms at 4.5 Mb/s, Poisson (baseline) (95 % CI ± 0.0, runs 5 to 95 %: 99.9 to 100.0) | results/factorial/summary.csv |
| 6+ | 74.1 % | Frames within 10 ms at 6 Mb/s, Poisson (baseline) (95 % CI ± 0.7, runs 5 to 95 %: 68.0 to 78.8) | results/factorial/summary.csv |
| 6+ | 98.9 % | Frames within 10 ms at 4.5 Mb/s, XR (change) (95 % CI ± 0.2, runs 5 to 95 %: 96.7 to 99.8) | results/factorial/summary.csv |
| 6+ | 32.6 % | Frames within 10 ms at 6 Mb/s, XR (change) (95 % CI ± 1.2, runs 5 to 95 %: 22.9 to 41.7) | results/factorial/summary.csv |
| 7 | 0.33 ms | AC_VI mean access delay at 1.5 Mb/s, Poisson | results/factorial/summary.csv (mean_access_ms) |
| 7 | 0.03 ms | AC_VI waiting in the queue at 1.5 Mb/s, Poisson: mean packet delay + SIFS + ACK (0.044 ms) − mean access delay | results/factorial/summary.csv (mean_delay_ms, mean_access_ms) |
| 7 | 0.30 ms | AC_VI mean access delay at 1.5 Mb/s, XR | results/factorial/summary.csv (mean_access_ms) |
| 7 | 0.36 ms | AC_VI waiting in the queue at 1.5 Mb/s, XR: mean packet delay + SIFS + ACK (0.044 ms) − mean access delay | results/factorial/summary.csv (mean_delay_ms, mean_access_ms) |
| 7 | 0.46 ms | AC_VI mean access delay at 3 Mb/s, Poisson | results/factorial/summary.csv (mean_access_ms) |
| 7 | 0.16 ms | AC_VI waiting in the queue at 3 Mb/s, Poisson: mean packet delay + SIFS + ACK (0.044 ms) − mean access delay | results/factorial/summary.csv (mean_delay_ms, mean_access_ms) |
| 7 | 0.42 ms | AC_VI mean access delay at 3 Mb/s, XR | results/factorial/summary.csv (mean_access_ms) |
| 7 | 1.21 ms | AC_VI waiting in the queue at 3 Mb/s, XR: mean packet delay + SIFS + ACK (0.044 ms) − mean access delay | results/factorial/summary.csv (mean_delay_ms, mean_access_ms) |
| 7 | 0.56 ms | AC_VI mean access delay at 4.5 Mb/s, Poisson | results/factorial/summary.csv (mean_access_ms) |
| 7 | 0.65 ms | AC_VI waiting in the queue at 4.5 Mb/s, Poisson: mean packet delay + SIFS + ACK (0.044 ms) − mean access delay | results/factorial/summary.csv (mean_delay_ms, mean_access_ms) |
| 7 | 0.53 ms | AC_VI mean access delay at 4.5 Mb/s, XR | results/factorial/summary.csv (mean_access_ms) |
| 7 | 2.75 ms | AC_VI waiting in the queue at 4.5 Mb/s, XR: mean packet delay + SIFS + ACK (0.044 ms) − mean access delay | results/factorial/summary.csv (mean_delay_ms, mean_access_ms) |
| B | 90 | XR frame instants (3 stations) in the trace window | results/example/{xr,poisson}-0-0.pcap, 2.0 to 2.5 s |
| B | 0.58 ms | XR: mean wait of the MSDU at position 1 (90 MSDUs) | results/example/{xr,poisson}-0-0.pcap, 2.0 to 2.5 s |
| B | 1.08 ms | XR: mean wait of the MSDU at position 2 (90 MSDUs) | results/example/{xr,poisson}-0-0.pcap, 2.0 to 2.5 s |
| B | 1.50 ms | XR: mean wait of the MSDU at position 3 (90 MSDUs) | results/example/{xr,poisson}-0-0.pcap, 2.0 to 2.5 s |
| B | 1.89 ms | XR: mean wait of the MSDU at position 4 (90 MSDUs) | results/example/{xr,poisson}-0-0.pcap, 2.0 to 2.5 s |
| B | 2.36 ms | XR: mean wait of the MSDU at position 5 (67 MSDUs) | results/example/{xr,poisson}-0-0.pcap, 2.0 to 2.5 s |
| B | 2.81 ms | XR: mean wait of the MSDU at position 6 (15 MSDUs) | results/example/{xr,poisson}-0-0.pcap, 2.0 to 2.5 s |
| B | 0.37 ms | Poisson: mean wait (346 MSDUs) | results/example/{xr,poisson}-0-0.pcap, 2.0 to 2.5 s |
| B | +0.86 ± 0.03 ms | AC_VI 99 % delay XR - Poisson at 1.5 Mb/s, pose off, TXOP 0 (paired, 95 % CI) | results/factorial/factorial.md (paired by run) |
| B | +2.60 ± 0.11 ms | AC_VI 99 % delay XR - Poisson at 3 Mb/s, pose off, TXOP 0 (paired, 95 % CI) | results/factorial/factorial.md (paired by run) |
| B | +3.34 ± 0.15 ms | AC_VI 99 % delay XR - Poisson at 3.6 Mb/s, pose off, TXOP 0 (paired, 95 % CI) | results/factorial/factorial.md (paired by run) |
| B | +3.91 ± 0.18 ms | AC_VI 99 % delay XR - Poisson at 4.2 Mb/s, pose off, TXOP 0 (paired, 95 % CI) | results/factorial/factorial.md (paired by run) |
| B | +4.15 ± 0.20 ms | AC_VI 99 % delay XR - Poisson at 4.5 Mb/s, pose off, TXOP 0 (paired, 95 % CI) | results/factorial/factorial.md (paired by run) |
| B | +0.94 ± 0.03 ms | AC_VI 99 % delay XR - Poisson at 1.5 Mb/s, pose on, TXOP 0 (paired, 95 % CI) | results/factorial/factorial.md (paired by run) |
| B | +2.74 ± 0.12 ms | AC_VI 99 % delay XR - Poisson at 3 Mb/s, pose on, TXOP 0 (paired, 95 % CI) | results/factorial/factorial.md (paired by run) |
| B | +3.53 ± 0.16 ms | AC_VI 99 % delay XR - Poisson at 3.6 Mb/s, pose on, TXOP 0 (paired, 95 % CI) | results/factorial/factorial.md (paired by run) |
| B | +3.78 ± 0.20 ms | AC_VI 99 % delay XR - Poisson at 4.2 Mb/s, pose on, TXOP 0 (paired, 95 % CI) | results/factorial/factorial.md (paired by run) |
| B | +3.81 ± 0.22 ms | AC_VI 99 % delay XR - Poisson at 4.5 Mb/s, pose on, TXOP 0 (paired, 95 % CI) | results/factorial/factorial.md (paired by run) |
| B | +0.31 ± 0.01 ms | AC_VI 99 % delay XR - Poisson at 1.5 Mb/s, pose off, TXOP default (paired, 95 % CI) | results/factorial/factorial.md (paired by run) |
| B | +0.86 ± 0.04 ms | AC_VI 99 % delay XR - Poisson at 3 Mb/s, pose off, TXOP default (paired, 95 % CI) | results/factorial/factorial.md (paired by run) |
| B | +1.17 ± 0.07 ms | AC_VI 99 % delay XR - Poisson at 3.6 Mb/s, pose off, TXOP default (paired, 95 % CI) | results/factorial/factorial.md (paired by run) |
| B | +1.76 ± 0.16 ms | AC_VI 99 % delay XR - Poisson at 4.2 Mb/s, pose off, TXOP default (paired, 95 % CI) | results/factorial/factorial.md (paired by run) |
| B | +2.06 ± 0.20 ms | AC_VI 99 % delay XR - Poisson at 4.5 Mb/s, pose off, TXOP default (paired, 95 % CI) | results/factorial/factorial.md (paired by run) |
| B | +0.25 ± 0.02 ms | AC_VI 99 % delay XR - Poisson at 1.5 Mb/s, pose on, TXOP default (paired, 95 % CI) | results/factorial/factorial.md (paired by run) |
| B | +0.70 ± 0.04 ms | AC_VI 99 % delay XR - Poisson at 3 Mb/s, pose on, TXOP default (paired, 95 % CI) | results/factorial/factorial.md (paired by run) |
| B | +1.05 ± 0.08 ms | AC_VI 99 % delay XR - Poisson at 3.6 Mb/s, pose on, TXOP default (paired, 95 % CI) | results/factorial/factorial.md (paired by run) |
| B | +1.68 ± 0.19 ms | AC_VI 99 % delay XR - Poisson at 4.2 Mb/s, pose on, TXOP default (paired, 95 % CI) | results/factorial/factorial.md (paired by run) |
| B | +1.97 ± 0.21 ms | AC_VI 99 % delay XR - Poisson at 4.5 Mb/s, pose on, TXOP default (paired, 95 % CI) | results/factorial/factorial.md (paired by run) |
| B | 0.73 | KS p value, eye buffer size at 6 Mb/s against the model (3594 eye buffers) | results/traffic/raw/xr_load_6.arrivals |
| B | 0.82 | KS p value, jitter against the model | results/traffic/raw/xr_load_6.arrivals |
