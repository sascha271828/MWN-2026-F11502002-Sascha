# Validation of the modification

Runs per case: 100, 30 s each, mean ± 95 % CI over the runs. Frame times as in the A4 study note: slot 9 µs, SIFS 16 µs, ACK 28 µs, DATA of a 512 byte MSDU 204 µs, all at 24 Mb/s.

## V1 Pose alone: immediate access

A pose MSDU of 60 + 36 = 96 byte lasts 64 µs. The stations send every 10 ms, so the medium has been idle for longer than AIFS when a pose packet arrives and its post backoff is long finished: the frame is sent at the next slot boundary, without backoff. The wait for that boundary is uniform on [0, 9] µs (mean 4.5 µs, STD 2.6 µs).

Expected: packet delay 64 + 4.5 = 68.5 µs, access delay (to the ACK) 108 + 4.5 = 112.5 µs, jitter 2.6 µs.

| Runs | Number | Packet delay [µs] | Access delay [µs] | Jitter [µs] | 99 % access [µs] | ACK timeouts per packet |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Hand calculation | | 68.5 | 112.5 | 2.6 | ≤ 117, bin edge 120 | 0 |
| Match | 92 | 68.5 ± 0.0 | 112.5 ± 0.0 | 2.6 ± 0.0 | 120 (max) | 0.000 (max) |
| Locked, deferral: run 1, 70, 75, 78, 79 | 5 | 91.5 to 111.7 | 135.5 to 155.8 | 33.1 to 61.5 | 200 to 260 | 0 |
| Locked, collisions: run 25, 48, 66 | 3 | 206.3 to 212.8 | 250.3 to 256.9 | 145.7 to 149.2 | 635 to 640 | 0.54 to 0.57 |

Matching runs: mean ± 95 % CI over these runs. Locked runs: range over these runs. The 99 % access delay is the upper edge of its 5 µs histogram bin. A run matches if its 99 % access delay is at most one slot above 108 µs. In the other runs the random start phases of two stations lie so close together that the overlap repeats every 10 ms for the whole run, because both sources are strictly periodic with the same period. If the second packet arrives during the exchange of the first or the AIFS after it, its station defers (AIFS, backoff): higher access delay, no ACK timeouts. If both packets reach the same slot boundary, the two stations collide in every period. Real devices have independent clocks and the phases would drift apart.

Expected share of locked runs: a pair locks if its phases lie within w = 108 + 34 = 142 µs (exchange + AIFS), 3 pairs, phases uniform on 10 ms: P ≈ 3 · 2w / 10 ms = 8.5 %. Observed: 8 of 100 runs (3.5 to 15.2 %, 95 % Clopper Pearson interval).

## V2 TXOP limit, one saturated AC alone

With the ns-3 default TXOP limit an AC sends n frames per TXOP, separated by SIFS, with n the largest number for which n · (DATA + SIFS + ACK) + (n − 1) · SIFS fits into the limit. If the remaining TXOP is long enough, ns-3 then ends the TXOP with a CF-End frame (TXOP truncation), sent at the 6 Mb/s basic rate: 52 µs. This frame was found in a PCAP trace, it is not in the A4 hand calculation.

$$T_{TXOP} = AIFS + \frac{CW_{min}}{2}\sigma + n \cdot T_{DATA} + (2n - 1) \cdot SIFS + n \cdot T_{ACK} + SIFS + T_{CF\text{-}End}, \qquad S = \frac{n \cdot 4096\,bit}{T_{TXOP}}$$

| AC | TXOP limit [µs] | n | T_TXOP [µs] | S hand [Mb/s] | S ns-3 [Mb/s] | Access hand [µs] | Access ns-3 [µs] |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| AC_VO | 2080 | 7 | 1947.5 | 14.722 | 14.721 ± 0.000 | 278.2 | 278.2 ± 0.0 |
| AC_VI | 4096 | 15 | 4077.5 | 15.068 | 15.066 ± 0.000 | 271.8 | 271.9 ± 0.0 |

Without the CF-End the calculation would give 15.26 (AC_VO) and 15.32 Mb/s (AC_VI), 3.6 % and 1.7 % above ns-3.

## V3 and V4 Pose against a saturated AC_VO of the AP: collisions

A pose frame and an AP frame that start in the same slot collide. On the error free channel an ACK timeout is then the only trace of a collision. With one station, the station is also the receiver of the AP frame and cannot receive while it transmits, so every collision must cost both sides one ACK timeout (V3). With three stations the AP frame is addressed to another station, which receives the AP at 5 m and the colliding station at 8.66 m: the signal to interference ratio is 30 · log10(8.66 / 5) = 7.2 dB (log distance path loss, exponent 3), and the pose frame (64 µs) overlaps only the first part of the AP frame (204 µs). The AP frame can survive (capture), so the stations see more timeouts than the AP (V4). The AP cannot receive the pose frame while it transmits, so the pose frame never survives.

| Case | Pose MPDUs | Station ACK timeouts | AP ACK timeouts | Difference (captured) | Timeouts per pose MPDU |
| :--- | ---: | ---: | ---: | ---: | ---: |
| V3: 1 station | 299999 | 110898 | 110896 | 2 | 0.370 |
| V4: 3 stations | 899994 | 404556 | 275905 | 128651 | 0.450 |
| 3 stations, all 4 ACs saturated | 899995 | 589765 | 407539 | 182226 | 0.655 |

Sums over all runs.

**V3 per run.** The difference must be zero, up to ±1 per run at the edges of the measurement window: a timeout is counted when it fires inside the window, and after a collision the station's timeout fires 140 µs before the AP's (pose frame 64 µs, AP frame 204 µs). A collision in the last 140 µs of the window therefore counts for the station only (+1), one in the 140 µs before the window for the AP only (−1). Expected number of such edge events over all runs: collision rate × 2 × 140 µs = 1.0. Observed: 98 of 100 runs with difference 0; run 91: +1, run 94: +1.

## V5 XR on AC_VI alone: what the TXOP saves

One station, AC_VI carries one XR stream of 1 Mb/s (mean eye buffer 951 byte, 2.49 MSDUs per eye buffer), nothing else is sent. Both eye buffers of a frame arrive together. With TXOP limit 0 every MSDU contends: AIFS and a backoff (mean 3.5 slots) before each. With the default limit of 4.096 ms the whole pair fits into one TXOP, and every MSDU after the first follows after a SIFS: it saves AIFS + 3.5 σ − SIFS = 49.5 µs per position in the pair. Eye buffer 1 completes after n1 MSDUs, eye buffer 2 after n1 + n2.

| Metric [µs] | TXOP 0 | TXOP default | Difference (paired) | Hand calculation of the difference |
| :--- | ---: | ---: | ---: | ---: |
| Mean packet delay | 778.6 ± 0.4 | 677.4 ± 0.3 | 101.2 ± 0.1 | 101.2 |
| Mean frame (eye buffer) delay | 949.8 ± 0.6 | 814.1 ± 0.4 | 135.7 ± 0.2 | 135.7 |

With a single stream there is no other traffic: the first MSDU of a pair gets immediate access in both cases (V1), so it cancels in the difference.
