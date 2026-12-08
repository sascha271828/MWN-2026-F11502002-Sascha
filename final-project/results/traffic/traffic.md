# XR source verification

Source: AC_VI alone, XR model, 3 streams, 10 s, run 1 per load (`run.sh traffic`). Eye buffers cut by the window edges are excluded.

| Check | 1.5 Mb/s | 6 Mb/s | 30 Mb/s |
| :--- | ---: | ---: | ---: |
| Target MSDU bytes per eye buffer | 520.8 | 2083.3 | 10416.7 |
| Mean eye buffer size M, model [byte] | 468.3 | 1919.8 | 9667.3 |
| Eye buffers analysed | 3594 | 3594 | 3594 |
| Measured mean size [byte] | 469.7 | 1922.1 | 9677.8 |
| Measured STD / model STD | 49.3 / 49.2 | 200.6 / 201.6 | 1010.3 / 1015.0 |
| Min / max against bounds [byte] | 300 / 650 (234 / 702) | 1231 / 2666 (960 / 2880) | 6204 / 13425 (4834 / 14501) |
| KS p value, size (model packetised as in ns-3) | 0.73 | 0.73 | 0.71 |
| Frame instants with both eye buffers at the same time | 1794 of 1794 | 1794 of 1794 | 1794 of 1794 |
| Jitter STD / model STD [ms] (same draws at every load) | 1.737 / 1.759 | 1.737 / 1.759 | 1.737 / 1.759 |
| Jitter range [ms] | -3.90 to 4.08 | -3.90 to 4.08 | -3.90 to 4.08 |
| KS p value, jitter | 0.82 | 0.82 | 0.82 |
| MSDUs per eye buffer | 1.44 | 4.54 | 20.83 |
| Partial MSDUs per eye buffer | 0.99 | 1.00 | 1.00 |
| Offered MSDU load, target / measured [Mb/s] | 1.5 / 1.502 | 6 / 6.007 | 30 / 30.033 |
| Mean MSDU size [byte] (Poisson: 512) | 362 | 459 | 501 |
| Airtime per offered bit vs Poisson, frame exchange only | 1.13 | 1.04 | 1.01 |
| Same, with AIFS and mean backoff of AC_VI per MSDU | 1.19 | 1.05 | 1.01 |

The jitter is measured against a 1/F grid whose offset is estimated per stream, so the measured range can exceed ±4 ms by the estimation error of the offset. The jitter stream has the same RNG stream index at every load, so the three jitter samples are identical; the size test compares the sent eye buffer sizes with the model after rounding and the 16 byte padding of a too short last fragment.

![Eye buffer size and jitter against the model](xr_source.png)
