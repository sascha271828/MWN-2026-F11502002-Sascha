# Validation of the modification

Runs per case: 5, 30 s each, mean ± 95 % CI over the runs. Frame times as in the A4 study note: slot 9 µs, SIFS 16 µs, ACK 28 µs, DATA of a 512 byte MSDU 204 µs, all at 24 Mb/s.

## V1 Pose alone: immediate access

A pose MSDU of 60 + 36 = 96 byte lasts 64 µs. The stations send every 10 ms, so the medium has been idle for longer than AIFS when a pose packet arrives and its post backoff is long finished: the frame is sent at the next slot boundary, without backoff. The wait for that boundary is uniform on [0, 9] µs (mean 4.5 µs, STD 2.6 µs).

Expected: packet delay 64 + 4.5 = 68.5 µs, access delay (to the ACK) 108 + 4.5 = 112.5 µs, jitter 2.6 µs.

| Run | Packet delay [µs] | Access delay [µs] | Jitter [µs] | 99 % access [µs] | ACK timeouts |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 111.7 | 155.8 | 61.5 | 260 | 0 |
| 2 | 68.5 | 112.5 | 2.6 | 120 | 0 |
| 3 | 68.5 | 112.5 | 2.6 | 120 | 0 |
| 4 | 68.5 | 112.5 | 2.6 | 120 | 0 |
| 5 | 68.5 | 112.5 | 2.6 | 120 | 0 |

Runs that match the calculation have a 99 % access delay of at most one slot above 108 µs. Run(s) 1 do not: there the random start phases of two stations lie less than one frame exchange apart. Both sources are strictly periodic with the same period, so the overlap repeats every 10 ms for the whole run: one station always finds the medium busy and has to back off (AIFS, backoff), but they never start in the same slot, so there are no ACK timeouts. Real devices have independent clocks and the phases would drift apart.

## V2 TXOP limit, one saturated AC alone

With the ns-3 default TXOP limit an AC sends n frames per TXOP, separated by SIFS, with n the largest number for which n · (DATA + SIFS + ACK) + (n − 1) · SIFS fits into the limit. If the remaining TXOP is long enough, ns-3 then ends the TXOP with a CF-End frame (TXOP truncation), sent at the 6 Mb/s basic rate: 52 µs. This frame was found in a PCAP trace, it is not in the A4 hand calculation.

$$T_{TXOP} = AIFS + \frac{CW_{min}}{2}\sigma + n \cdot T_{DATA} + (2n - 1) \cdot SIFS + n \cdot T_{ACK} + SIFS + T_{CF\text{-}End}, \qquad S = \frac{n \cdot 4096\,bit}{T_{TXOP}}$$

| AC | TXOP limit [µs] | n | T_TXOP [µs] | S hand [Mb/s] | S ns-3 [Mb/s] | Access hand [µs] | Access ns-3 [µs] |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| AC_VO | 2080 | 7 | 1947.5 | 14.722 | 14.721 ± 0.001 | 278.2 | 278.3 ± 0.0 |
| AC_VI | 4096 | 15 | 4077.5 | 15.068 | 15.066 ± 0.001 | 271.8 | 271.9 ± 0.0 |

Without the CF-End the calculation would give 15.26 (AC_VO) and 15.32 Mb/s (AC_VI), 3.6 % and 1.7 % above ns-3.

## V3 and V4 Pose against a saturated AC_VO of the AP: collisions

A pose frame and an AP frame that start in the same slot collide. On the error free channel an ACK timeout is then the only trace of a collision. With one station, the station is also the receiver of the AP frame and cannot receive while it transmits, so every collision must cost both sides one ACK timeout (V3). With three stations the AP frame is addressed to another station, which receives the AP at 5 m and the colliding station at 8.66 m: the signal to interference ratio is 30 · log10(8.66 / 5) = 7.2 dB (log distance path loss, exponent 3), and the pose frame (64 µs) overlaps only the first part of the AP frame (204 µs). The AP frame can survive (capture), so the stations see more timeouts than the AP (V4). The AP cannot receive the pose frame while it transmits, so the pose frame never survives.

| Case | Pose MPDUs | Station ACK timeouts | AP ACK timeouts | Difference (captured) | Timeouts per pose MPDU |
| :--- | ---: | ---: | ---: | ---: | ---: |
| V3: 1 station | 15000 | 5614 | 5614 | 0 | 0.374 |
| V4: 3 stations | 45000 | 20623 | 13914 | 6709 | 0.458 |
| 3 stations, all 4 ACs saturated | 45000 | 29872 | 20402 | 9470 | 0.664 |

Sums over all runs. V3 must show a difference of exactly zero.

## V5 XR on AC_VI alone: what the TXOP saves

One station, AC_VI carries one XR stream of 1 Mb/s (mean eye buffer 951 byte, 2.49 MSDUs per eye buffer), nothing else is sent. Both eye buffers of a frame arrive together. With TXOP limit 0 every MSDU contends: AIFS and a backoff (mean 3.5 slots) before each. With the default limit of 4.096 ms the whole pair fits into one TXOP, and every MSDU after the first follows after a SIFS: it saves AIFS + 3.5 σ − SIFS = 49.5 µs per position in the pair. Eye buffer 1 completes after n1 MSDUs, eye buffer 2 after n1 + n2.

| Metric [µs] | TXOP 0 | TXOP default | Difference (paired) | Hand calculation of the difference |
| :--- | ---: | ---: | ---: | ---: |
| Mean packet delay | 778.6 ± 1.9 | 677.2 ± 1.7 | 101.4 ± 0.3 | 101.2 |
| Mean frame (eye buffer) delay | 949.5 ± 2.7 | 813.6 ± 2.5 | 135.9 ± 0.4 | 135.7 |

With a single stream there is no other traffic: the first MSDU of a pair gets immediate access in both cases (V1), so it cancels in the difference.
