# <center>Final Project: EDCA Prioritisation under 3GPP XR Traffic</center>

- [Final Project: EDCA Prioritisation under 3GPP XR Traffic](#final-project-edca-prioritisation-under-3gpp-xr-traffic)
  - [Summary](#summary)
  - [1 Problem and motivation](#1-problem-and-motivation)
  - [2 Related work](#2-related-work)
  - [3 System model](#3-system-model)
  - [4 ns-3 setup](#4-ns-3-setup)
  - [5 Baseline reproduction](#5-baseline-reproduction)
  - [6 Modification](#6-modification)
    - [6.1 XR source on AC\_VI](#61-xr-source-on-ac_vi)
    - [6.2 Uplink pose stream](#62-uplink-pose-stream)
    - [6.3 TXOP limit](#63-txop-limit)
    - [6.4 New measurements](#64-new-measurements)
    - [6.5 Validation ladder](#65-validation-ladder)
  - [7 Results](#7-results)
    - [7.1 H1: throughput per AC](#71-h1-throughput-per-ac)
    - [7.2 H2: delay of AC\_VI](#72-h2-delay-of-ac_vi)
    - [7.3 H3: AC\_VO and the pose stream](#73-h3-ac_vo-and-the-pose-stream)
    - [7.4 H4: frame loss against packet loss](#74-h4-frame-loss-against-packet-loss)
    - [7.5 H5 and the factor effects](#75-h5-and-the-factor-effects)
    - [7.6 Delay distributions](#76-delay-distributions)
    - [7.7 Verdict](#77-verdict)
  - [8 Limitations](#8-limitations)
  - [9 Conclusion](#9-conclusion)
  - [References](#references)
  - [Appendix: files](#appendix-files)



## Summary

**Question.** Mangold et al. [P1] show in Fig. 8 how EDCA restrains the lower access categories (ACs) as the offered load rises, with memoryless (Poisson) traffic on every AC.\
Does the picture change when AC_VI carries the 3GPP XR split rendering stream [S1] at the same mean load, when the stations send the XR pose stream back to the AP, and when the ACs may send more than one frame per TXOP?

**Method.** The A4 baseline (Fig. 8 in ns-3.48, 1 AP, 3 stations, 802.11a at 24 Mb/s) is extended by three factors, each with two levels, and run as a full factorial on the 12 load points of Fig. 8: AC_VI model {Poisson, XR}, uplink pose {off, on}, TXOP limit {0, ns-3 default}. 8 configurations × 12 loads × 10 runs of 30 s.\
Metrics from A3: throughput, packet delay, MAC access delay and jitter per AC, frame (eye buffer) delay against a 10 ms budget, packet and frame loss, collisions.

**Evidence that the simulation is right.** With the default factors the program reproduces the A4 results bit for bit. New mechanisms are checked against a calculations (section 6.5): the pose stream alone, the TXOP of one saturated AC (which revealed a CF-End frame that ns-3 sends to end a TXOP), collisions between pose and AP frames, and the TXOP saving for one XR stream. All agree within the confidence interval.

**Results.** See [section 7](#7-results)
TODO: write short summary

## 1 Problem and motivation

Fig. 8 of [P1] uses a traffic model that is simple on purpose: every AC carries Poisson arrivals of 512 byte MSDUs, so that the traffic does not influence the MAC results. Multimedia traffic does not look like that. An XR split rendering server sends every 16.7 ms (60 frames/s) two encoded eye buffers of several kilobytes, each split into packets that arrive at the MAC at the same instant [S1]. The headset sends its pose back every 10 ms [S1, cl. 5.9.2].

The feedback on A3 asked two questions that shaped this project: what exactly is the hypothesis, and can burstiness be seen at all in the Fig. 8 scenario, since it only becomes visible through contention? The pilot of A4 answered the second question for the downlink only scenario: with the AP as the only transmitter, bursts on AC_VI change the delay of AC_VI itself, but not the throughput of any AC and not the delay of AC_VO. A burst cannot block AC_VO for longer than one frame, because AC_VO wins every virtual collision. The second piece of feedback was that XR video without the uplink pose stream is unrealistic.

The final project therefore adds the two things that the A4 scenario lacks: real contention (the stations send their pose on AC_VO, so the downlink bursts meet real collisions) and the TXOP limit, which decides whether a burst is sent as one block or MSDU by MSDU. The question stays the one of A3:

> **Does EDCA prioritisation behave as in Fig. 8 when AC_VI carries bursty 3GPP traffic instead of Poisson traffic at the same mean load, and what does it cost the other ACs and the pose stream?**


| # | Hypothesis | Metric |
| :-- | :--- | :--- |
| H1 | The throughput per AC does not change | Fig. 8 axes, paired difference with CI |
| H2 | The delay of AC_VI grows with the burst size at low load and is shorter in the tail near saturation | Mean and 99 % packet delay, frame delay, frames within 10 ms |
| H3 | AC_VO is not affected, and the pose stream does not change its delay or loss when AC_VI switches to XR | AC_VO and pose delay (mean, 99 %, CCDF), ACK timeouts, loss |
| H4 | In overload the frame loss is much higher than the packet loss | Packet and frame loss of AC_VI |
| H5 | The default TXOP limit shortens the frame delay of XR more than that of Poisson (a burst fills the TXOP), at the cost of AC_VO and the pose stream | Factor effects and the AC_VI model × TXOP interaction |


## 2 Related work

**EDCA and the baseline.** Mangold et al. [P1] explain the HCF of the 802.11e draft and evaluate EDCA by simulation; Fig. 8 is the throughput per AC against the offered load per AC, with one transmitter and Poisson traffic. Kong et al. [P2] and Huang and Liao [P3] extend Bianchi's model to EDCA and give saturation throughput and, in [P3], MAC access delay and jitter per AC. All three assume one frame per TXOP and either Poisson or saturated sources. A3 used [P2] and [P3] for the analytical cross check; in A4 they were replaced by an exact model of the four backoff entities of a single station, because with one transmitter the system is small enough to be solved without their constant collision probability. The definitions of access delay and jitter of [P3] are kept (section 3).

**XR traffic.** TR 26.926 [S1] defines the statistical XR split rendering model used here (clause 6.5.3, taken from TR 38.838): periodic frames with a truncated normal jitter and truncated normal frame sizes, two eye buffers per frame, and the pose uplink model (clause 5.9.2: 60 byte payload every 10 ms, at most 10 ms uplink latency). The 3GPP XR studies evaluate AR and VR against a packet delay budget of 10 ms (15 ms for cloud gaming) with 99 % of the packets within it [R1]; this project uses the 10 ms budget per eye buffer.

**XR over Wi-Fi.** Lecci et al. implemented a bursty VR traffic framework in ns-3 [R2] and used it to simulate VR streams over a Wi-Fi link, reporting statistics of fully received frames rather than single fragments [R3], the same frame level view as the frame delay here. Carrascosa-Zamacois et al. [R4] evaluate Wi-Fi 7 multi-link operation for XR, cite a multi-user VR study in which standard EDCA prioritisation was not enough for the delay and loss requirements, and point out that the uplink delay is harder to control by the AP than the downlink.

**Gap.** These works evaluate XR over modern Wi-Fi as a whole (aggregation, wide channels, real traces). None of them isolates what the arrival process alone does to EDCA prioritisation, at the same mean load, against a known baseline. That is what the factorial design on the Fig. 8 axis does, with the price of a deliberately old and simple PHY (section 8).


## 3 System model

```mermaid
flowchart LR
  subgraph AP["AP (HC): 4 EDCA backoff entities, Table 1"]
    VO["AC_VO<br/>3 Poisson streams"]
    VI["AC_VI<br/>3 streams: Poisson or XR"]
    BE["AC_BE<br/>3 Poisson streams"]
    BK["AC_BK<br/>3 Poisson streams"]
  end
  subgraph STA["Stations 1 to 3"]
    P["AC_VO: pose stream<br/>(factor: off / on)"]
  end
  AP -- "12 downlink streams<br/>802.11a, 24 Mb/s" --> STA
  P -- "uplink pose, real collisions<br/>with the AP" --> AP
  T["TXOP limit (factor):<br/>0 or ns-3 default"] -.-> AP
  T -.-> STA
```

**Environment.** One isolated QBSS, an AP and 3 stations at 5 m on a circle, all within range (no hidden stations), static positions, 802.11a on channel 36, all frames (data, ACK) at 24 Mb/s, error free channel. The AP has the EDCA parameter set of Table 1 of [P1] (AC_VO 2/3/7, AC_VI 2/7/15, AC_BE 3/15/1023, AC_BK 7/15/1023 for AIFSN/CWmin/CWmax); with the pose stream on, the stations use the same set.

**Traffic.** Each AC carries 3 downlink streams, one per station, with the same offered load per AC (the x axis of Fig. 8). AC_VO, AC_BE and AC_BK are always Poisson with 512 byte MSDUs. AC_VI is the factor under study:

| Factor | Level 1 (A4 baseline) | Level 2 |
| :--- | :--- | :--- |
| AC_VI arrival process | Poisson, 512 byte MSDUs | XR split rendering model of TR 26.926 cl. 6.5.3: 60 frames/s, 2 eye buffers per frame sent at the same instant, eye buffer size truncated normal (STD 10.5 % of the mean, ±50 %), jitter truncated normal (STD 2 ms, ±4 ms), split into MSDUs of at most 512 byte; mean MSDU load equal to the Poisson load |
| Uplink pose | off: the stations only send ACKs | on: every station sends 60 byte payload every 10 ms on AC_VO (TR 26.926 cl. 5.9.2) |
| TXOP limit | 0: one frame per TXOP, as in [P1] | ns-3 default (IEEE 802.11-2020 Table 9-155 for OFDM): AC_VO 2.080 ms, AC_VI 4.096 ms, AC_BE and AC_BK 0 |

**Inputs.** Offered load per AC $x$ (12 points from 1.5 to 30 Mb/s), the three factors, run number $r$ (seed 1).

**Outputs** (per AC, and per pose stream when it is on):

| Metric | Definition |
| :--- | :--- |
| Throughput $S$ | MSDU bytes delivered inside the 30 s window, as in Fig. 8 |
| Packet delay | Source to sink, every MSDU delivered in the window; mean and 99 % quantile |
| MAC access delay and jitter | From the instant the MSDU reaches the head of its MAC queue to the received ACK [P3]; jitter = its standard deviation. Contains AIFS, backoff, virtual and real collisions, retransmissions and the frame exchange, but no queueing |
| Frame delay | Generation of a frame (an eye buffer for XR, a packet for Poisson) to the arrival of its last fragment |
| Frames within 10 ms | Share of the frames generated in the window that arrive complete within 10 ms [R1]; a lost frame misses the budget |
| Packet and frame loss | 1 − delivered / generated, for the packets and the complete frames generated inside the window |
| ACK timeouts per MPDU | Data frames without ACK divided by the MPDUs sent: on the error free channel these are collisions |


## 4 ns-3 setup

Everything that is not listed here is as in A4 ([study note, section 2](../A4-baseline/study-note.md#2-scenario-and-parameters)): MAC queue 500 packets per AC, MSDU lifetime 500 ms, retry limit 7, no queue disc, static ARP, beacons off when the sources start.

| Parameter | Value | Note |
| :--- | :--- | :--- |
| Software | ns-3.48, optimized build, program `src/edca-xr/` | Copy of the A4 program `edca-fig8` with the extensions below |
| Configurations | 2 × 2 × 2 = 8 (factors in section 3) | Poisson, pose off, TXOP 0 is the A4 baseline |
| Load points | 1.5, 3, 3.6, 4.2, 4.5, 6, 7.5, 9, 12, 15, 18, 30 Mb/s per AC | As in A4 |
| Runs | 10 per point (run 1 to 10, seed 1): 960 runs | |
| Timing | Sources start at 1 s, 1 s warm up, 30 s measured, 1 s drain | Drain: no new traffic; packets and frames generated in the window are still counted when they arrive (section 6.4) |
| RNG streams | Wi-Fi from 100, downlink sources from 1000, phases 900, pose sources from 2000, pose phases 901 | The AC_VO, AC_BE and AC_BK sources draw the same numbers in all 8 configurations (common random numbers) |
| Statistics | Mean over the runs and 95 % Student t interval; differences between configurations paired by run number | Pairing removes the shared part of the run to run variation |
| Delay histograms | Packet and frame delay in 50 µs bins, access delay in 5 µs bins; written (gzip) at 3, 6 and 9 Mb/s for the CCDFs | Quantiles: upper edge of the bin |

**Code changes against A4** ([src/edca-xr/](src/edca-xr/)):

1. `XrTrafficApp`: new attribute `UnitsPerFrame`. At every frame instant it sends that many units (eye buffers), each with its own size draw and frame id; the jitter is drawn once per instant. With 1 unit the random draws and ids are exactly those of A4.
2. `edca-xr.cc`: `--viModel=xr` builds the XR source and solves for the mean eye buffer size that gives the target MSDU load (section 6.1). `--defaultTxop` and `--uplinkPose` existed in A4.
3. New measurements: MAC access delay and jitter (traces `AckedMpdu` and `DroppedMpdu` of every MAC), 99 % quantiles, frames within 10, 15 and 30 ms, ACK timeouts in every configuration, `--drainTime`. The CSV keeps the 18 columns of A4 in the same order and appends the new ones.

```mermaid
flowchart TD
  subgraph RUN["scripts/run.sh"]
    R1["Job lists: factorial, validate, traffic,<br/>a4check, pcap, smoke"] --> R2["Parallel runs, one CSV per run,<br/>existing runs skipped, sweep.txt records the build"]
  end
  subgraph SIM["src/edca-xr/edca-xr.cc: one run"]
    S1["Arguments: load, run, viModel,<br/>uplinkPose, defaultTxop"] --> S2["Seed 1, run r, fixed RNG streams"]
    S2 --> S3["1 AP + 3 STA, 802.11a, 24 Mb/s,<br/>Table 1, TXOP limit 0 or default"]
    S3 --> S4["12 downlink sources on the AP;<br/>AC_VI: Poisson or XR (M solved for the load)"]
    S4 --> S5["Optional pose source on every station"]
    S5 --> S6["1 s association, 1 s warm up,<br/>30 s window, 1 s drain"]
    S6 --> S7["Per AC and pose: throughput, delays, access delay,<br/>quantiles, frames in budget, loss, ACK timeouts"]
  end
  subgraph ANA["Python analysis (scripts/)"]
    A0["fplib.py: read runs, packet balance,<br/>paired CI (statistics from A4's a4lib.py)"]
    A0 --> A1["check_a4.py: A4 bit for bit"]
    A0 --> A2["analyse_validate.py: ladder V1 to V5<br/>against hand calculations"]
    A0 --> A3["analyse_factorial.py: H1 to H5,<br/>factor effects, figures"]
    A4["verify_xr.py: XR source against<br/>the TR 26.926 model"]
  end
  R2 --> S1
  S7 --> A0
  S7 --> A4
```

switching to an optimized build profile allows the runs to be completed faster 

```
cd ~/ns-allinone-3.48/ns-3.48
./ns3 configure --build-profile=optimized
./ns3 build
```


```
ln -s ~/projects/MWN-2026-F11502002-Sascha/final-project/src/edca-xr \
  ~/ns-allinone-3.48/ns-3.48/scratch/edca-xr
cd final-project
./scripts/run.sh smoke                  # all 8 configurations, 3 loads, 2 s: code paths run
./scripts/run.sh all                    # validate, traffic, a4check, pcap, factorial
python scripts/check_a4.py              # results/a4check/a4check.md, must say identical
python scripts/verify_xr.py             # results/traffic/traffic.md
python scripts/analyse_validate.py      # results/validate/validate.md
python scripts/analyse_factorial.py     # results/factorial/
```


`run.sh` refuses to run on an ns-3 with the A4 legacy countdown patch applied. The 960 runs of the factorial took about 1.5 hours; an interrupted sweep continues where it stopped.



## 5 Baseline reproduction

The baseline is A4: Fig. 8 of [P1] reproduced in ns-3.48 ([A4 study note](../A4-baseline/study-note.md)).

![Fig. 8, ns-3 against the paper (A4)](../A4-baseline/results/fig8/fig8.png)

| Aspect | A4 result |
| :--- | :--- |
| Matches | Up to 3 Mb/s per AC every AC carries its offer (within 0.05 Mb/s of the paper); the ACs lose throughput in the order BK, BE, VI; AC_VO saturates from 12 Mb/s; total at overload 14.08 against 14.12 Mb/s |
| Explained differences | At overload AC_VO 11.2 instead of 12.8 Mb/s and AC_VI 2.7 instead of 1.3 Mb/s: ns-3 follows the countdown rule of IEEE 802.11-2020 (one slot gained per busy period); a patched ns-3 with a DCF like rule explains 55 % and 64 % of the gap and the knee at 12 Mb/s |
| Unexplained | AC_BK at 3.6 to 4.5 Mb/s: 2.0 to 0.9 Mb/s in ns-3, about 0 in the paper, not caused by any unreported parameter tested |
| Validation | Saturated single ACs within 0.02 % of the hand calculation; saturated AC subsets within the CI of an exact model of the four backoff entities |

**The final project program is the A4 baseline.** With the default factors, `edca-xr` gives the same 18 A4 columns as the A4 program, compared as text: identical for 3.6 and 30 Mb/s, runs 1 and 2 ([results/a4check/a4check.md](results/a4check/a4check.md)), and identical to the A4 program also with `--uplinkPose=true` and with the burst source of the A4 pilot. The new measurements only attach to trace sources, they do not change the simulation. The baseline cell of the factorial (Poisson, pose off, TXOP 0) is therefore the A4 Fig. 8, measured with the new metrics.


## 6 Modification

### 6.1 XR source on AC_VI

Each of the three AC_VI streams generates frames on a 60 frames/s grid plus a truncated normal jitter, and at every frame instant two eye buffers of independent truncated normal size (TR 26.926 Table 6.4-1: buffers sent at the same time). Each eye buffer is split into UDP payloads of at most 476 byte (512 byte MSDUs, as for Poisson), all full except the last one; every payload carries the 16 byte `XrHeader` (frame id, fragment index and count, generation time).

**Same mean load.** The x axis of Fig. 8 counts MSDU bytes. An eye buffer of $s$ byte becomes $n = \lceil s / 476 \rceil$ MSDUs of $s + 36n$ byte. The program therefore solves

$$E\left[s + 36 \lceil s/476 \rceil\right] = \frac{x / 3}{8 \cdot 60 \cdot 2}, \qquad s \sim \mathcal{N}_{trunc}(M, 0.105M, \pm 0.5M)$$

for the mean eye buffer size $M$ by numerical integration and bisection (for example $M$ = 468 byte at 1.5 Mb/s, 1920 byte at 6 Mb/s, 9667 byte at 30 Mb/s per AC).

**Verification of the source** ([results/traffic/traffic.md](results/traffic/traffic.md), AC_VI alone, every MSDU logged): eye buffer size and jitter pass a KS test against the model (p = 0.71 to 0.73 and 0.82), both eye buffers leave at the same instant in 1794 of 1794 frames, and the measured MSDU load is within 0.13 % of the target at 1.5, 6 and 30 Mb/s.

![Eye buffer size and jitter against the model](results/traffic/xr_source.png)

**Side effect of the packetisation.** The same MSDU load is not the same airtime. Every eye buffer ends with a partial MSDU, so the XR source sends more and smaller MSDUs than Poisson, and every MSDU costs a PHY header, SIFS, ACK, AIFS and backoff:

| Load per AC | 1.5 Mb/s | 6 Mb/s | 30 Mb/s |
| :--- | ---: | ---: | ---: |
| MSDUs per eye buffer | 1.44 | 4.54 | 20.83 |
| Mean MSDU size (Poisson: 512 byte) | 362 | 459 | 501 |
| Airtime per offered bit, XR / Poisson (frame exchange, AIFS, mean backoff) | 1.19 | 1.05 | 1.01 |

At low load XR needs up to 19 % more airtime for the same MSDU load. This is part of what real XR traffic does to a Wi-Fi MAC, but it is not burstiness, so the results separate the two where possible (section 7).

### 6.2 Uplink pose stream

With `--uplinkPose=true` every station sends a 60 byte UDP payload every 10 ms on AC_VO to the AP (96 byte MSDU, 64 µs on the air), with a random phase per station, and uses the EDCA set of Table 1. The stations now contend with the AP: a pose frame and an AP frame that start in the same slot collide, and both senders retry with a doubled contention window.

### 6.3 TXOP limit

With `--defaultTxop=true` the ns-3 default TXOP limits of IEEE 802.11-2020 for OFDM apply on the AP and the stations: AC_VO 2.080 ms (7 frame exchanges of a 512 byte MSDU), AC_VI 4.096 ms (15), AC_BE and AC_BK 0. Inside a TXOP the frames follow each other after a SIFS, without AIFS and backoff. A PCAP of a saturated AC showed one more frame than expected: when the rest of the TXOP is too short for another exchange, ns-3 ends the TXOP with a CF-End frame (TXOP truncation), sent at the 6 Mb/s basic rate (52 µs). It is part of every TXOP of a backlogged AC and costs 3.5 % of the throughput of a saturated AC_VO.

### 6.4 New measurements

**Access delay.** Each EDCA function serves its queue one MPDU at a time and in arrival order, so an MSDU reaches the head of its queue when it is enqueued or when its predecessor leaves (ACK, or a drop at the retry limit or lifetime), whichever is later: $D_{acc} = t_{ACK} - \max(t_{enq}, t_{prev})$, kept per transmitter and AC.

**Drain.** A4 counted only packets that arrive inside the window. A frame generated shortly before the end of the window but delivered after it then counts as lost and its delay is never seen, which in overload (about 450 ms of queueing) biases the frame loss by about 1.5 % for a 30 s window and censors the delay tail. The simulation now runs 1 s longer without new traffic; packets and frames generated in the window are counted when they arrive in that time, and the packet loss is computed on the same basis as the frame loss. Throughput, packet delay and access delay are still counted inside the window only, as in A4.

### 6.5 Validation ladder

Before interpreting the factorial, the new mechanisms are checked in the simplest cases that have a hand calculation, as for A4 ([results/validate/validate.md](results/validate/validate.md), 5 runs of 30 s per case):

| Step | Case | Hand calculation | ns-3 | |
| :--- | :--- | :--- | :--- | :--- |
| V1 | Pose alone: immediate access (medium idle for longer than AIFS, no backoff), wait for the next slot boundary uniform on [0, 9] µs | Delay 64 + 4.5 = 68.5 µs, access 108 + 4.5 = 112.5 µs, jitter 2.6 µs | 68.5, 112.5, 2.6 µs (runs 2 to 5) | ✓ |
| V2 | One saturated AC with the default TXOP: 7 (AC_VO) and 15 (AC_VI) frames per TXOP plus CF-End | 14.722 and 15.068 Mb/s | 14.721 ± 0.001 and 15.066 ± 0.001 Mb/s | ✓ |
| V3 | Pose against a saturated AC_VO, 1 station: every collision costs both sides one ACK timeout | Station timeouts = AP timeouts | 5614 = 5614 | ✓ |
| V4 | Same with 3 stations: the receiving station hears the AP at 5 m and the colliding station at 8.66 m (7.2 dB), so the AP frame can survive (capture) | Station timeouts > AP timeouts | 20623 > 13914 | ✓ |
| V5 | One XR stream alone (1 Mb/s): the TXOP saves AIFS + 3.5 σ − SIFS = 49.5 µs per MSDU after the first of an eye buffer pair | Packet delay −101.2 µs, frame delay −135.7 µs | −101.4 ± 0.3, −135.9 ± 0.4 µs | ✓ |

Two findings of the ladder matter for the results:

1. **Phase locking of the pose sources (V1, run 1).** The pose sources are strictly periodic with the same period. If two stations draw start phases less than one frame exchange apart, one of them finds the medium busy every 10 ms for the whole run and has to back off; delay and access delay then rise by 40 to 60 % in that run, without any collision. Real devices have independent clocks and their phases drift. The factorial averages over this effect with its probability, which widens the CI of the pose metrics.
2. **Capture (V4).** With three stations about a third of the collisions are survived by the AP frame. A collision therefore always costs the pose frame a retry, but not always the downlink frame.


## 7 Results

TODO: work on precise interpretation

All tables with confidence intervals are generated into [results/factorial/factorial.md](results/factorial/factorial.md), all numbers per configuration, load and AC into [results/factorial/summary.csv](results/factorial/summary.csv). The figures show the four cells (pose off/on × TXOP 0/default) side by side; inside a cell only the AC_VI model changes (blue solid: Poisson, orange dashed: XR).

### 7.1 H1: throughput per AC

![Throughput per AC, Poisson against XR, per cell](results/factorial/fig8_cells.png)

The table "H1" gives the paired difference XR minus Poisson per AC and load.\
*Expected:* no difference below the capacity (every AC carries its offer) and in overload (AC_VI backlogged in both cases); if any, then in the transition region (3.6 to 9 Mb/s), where AC_BE and AC_BK live on the capacity that AC_VO and AC_VI leave.

TODO: compare with data

### 7.2 H2: delay of AC_VI

![AC_VI delay metrics per cell](results/factorial/vi.png)

Rows: mean and 99 % packet delay, share of frames within 10 ms, mean access delay. Table "H2" lists them with the frame delay and the access jitter.

TODO: intepretation

### 7.3 H3: AC_VO and the pose stream

![AC_VO delay metrics per cell](results/factorial/vo.png)

![Uplink pose stream, cells with pose on](results/factorial/pose.png)

Table "H3" gives the paired differences XR minus Poisson for AC_VO and the pose stream, and the absolute pose values per configuration.

TODO: intepretation

### 7.4 H4: frame loss against packet loss

Table "H4" lists the packet and frame loss of AC_VI from 9 Mb/s on. With Poisson a frame is a packet, so both must be equal (a check of the drain, section 6.4). With XR an eye buffer of 4 to 21 MSDUs is lost when any of its MSDUs is lost.

TODO: interpretation

### 7.5 H5 and the factor effects

Table "Factor effects" gives, at 3, 6, 9 and 30 Mb/s, the main effect of each factor and the three two factor interactions for the key metrics, paired by run. H5 is the interaction AC_VI model × TXOP on the AC_VI delay and frames within 10 ms, and the TXOP main effect on AC_VO and the pose stream.

TODO: interpretation

### 7.6 Delay distributions

![Delay CCDF at 6 Mb/s per AC](results/factorial/ccdf_load_6.png)

CCDFs at 3, 6 and 9 Mb/s per AC (`ccdf_load_<x>.png`), all runs pooled: AC_VI frame delay with the 10 ms budget, AC_VO and pose packet delay.

### 7.7 Verdict

| # | Hypothesis | Verdict |
| :-- | :--- | :--- |
| H1 | Throughput per AC does not change |  |
| H2 | AC_VI delay grows with the burst at low load, shorter tail near saturation |  |
| H3 | AC_VO and pose not affected |  |
| H4 | Frame loss much higher than packet loss in overload |  |
| H5 | TXOP helps XR more than Poisson, at the cost of AC_VO and pose |  |


## 8 Limitations

1. **Old PHY on purpose.** 802.11a at 24 Mb/s, 20 MHz, no aggregation and no block ACK, to stay on the axis of Fig. 8.\
A real XR link (802.11ac/ax/be) aggregates a whole eye buffer into a few A-MPDUs, so the per MSDU overhead of section 6.1 and the difference between the TXOP levels shrink. 
The absolute rates (up to 30 Mb/s per AC) are far below the 30 to 45 Mb/s of one XR stream in TR 26.926; only the relative comparison at the same load is meaningful.
2. **Packetisation.** 512 byte MSDUs instead of the 1500 byte packets of TR 26.926, to keep the frame exchange of the baseline. 
The partial last MSDU costs up to 19 % more airtime at low load; burstiness and packetisation are not fully separated.
3. **Same load on every AC.** The Fig. 8 axis loads all four ACs equally; a real XR scenario has one dominant video stream.
4. **Statistical model, not traces.** The XR model has no slice structure, no intra frames and no rate control. Sizes and jitter are drawn independently per frame.
5. **Error free channel, one QBSS, no hidden stations, fixed geometry.** Every ACK timeout is a collision. Capture depends on the 7.2 dB between AP and interfering station given by the geometry and on the Yans error model.
6. **Periodic pose sources without clock drift**: phase locking (section 6.5) persists for a whole run.
7. **TXOP defaults of IEEE 802.11-2020**, not of the 2003 draft that [P1] simulated; the CF-End is ns-3 behaviour that the paper's simulator may not have had.
8. **Carried over from A4**: the remaining differences to Fig. 8 (AC_VO/AC_VI split at overload, AC_BK at 3.6 to 4.5 Mb/s), queue size, lifetime and retry limit not reported in [P1], one simulator.
9.  **Resolution of the quantiles**: 50 µs for packet and frame delay, 5 µs for access delay.


## 9 Conclusion

TODO: after full intepretation

The XR source follows the TR 26.926 model and offers the same MSDU load as the Poisson source it replaces; the final project program reproduces A4 bit for bit; access delay, TXOP and collisions in ns-3 agree with hand calculations in the simplest cases; and the comparison carries one known confound, the extra airtime of the partial MSDUs at low load.


## References

[P1] S. Mangold, S. Choi, G. R. Hiertz, O. Klein and B. Walke, "Analysis of IEEE 802.11e for QoS support in wireless LANs," *IEEE Wireless Communications*, vol. 10, no. 6, pp. 40-50, Dec. 2003, doi: 10.1109/MWC.2003.1265851.

[P2] Z. Kong, D. H. K. Tsang, B. Bensaou and D. Gao, "Performance analysis of IEEE 802.11e contention-based channel access," *IEEE JSAC*, vol. 22, no. 10, pp. 2095-2106, Dec. 2004, doi: 10.1109/JSAC.2004.836019.

[P3] C.-L. Huang and W. Liao, "Throughput and delay performance of IEEE 802.11e enhanced distributed channel access (EDCA) under saturation condition," *IEEE Trans. Wireless Communications*, vol. 6, no. 1, pp. 136-145, Jan. 2007, doi: 10.1109/TWC.2007.04796.

[S1] 3GPP TR 26.926, "Traffic Models and Quality Evaluation Methods for Media and XR Services in 5G Systems," V19.0.0 (j00).

[R1] Performance of Joint XR and Best Effort eMBB Traffic in 5G-Advanced Networks, arXiv:2301.08489 (XR at 60 frames/s with 10 to 15 ms latency budget at 99 % reliability, following 3GPP TR 38.838).

[R2] M. Lecci et al., "An ns-3 Implementation of a Bursty Traffic Framework for Virtual Reality Sources," WNS3 2021, doi: 10.1145/3460797.3460807, arXiv:2103.04609.

[R3] M. Lecci et al., "An Open Framework for Analyzing and Modeling XR Network Traffic," arXiv:2108.04577.

[R4] M. Carrascosa-Zamacois et al., "Performance Evaluation of MLO for XR Streaming: Can Wi-Fi 7 Meet the Expectations?," arXiv:2407.05802.

IEEE Std 802.11-2020, Table 9-155 (default EDCA parameter set, TXOP limits) and TXOP truncation by CF-End.


## Appendix: files

| Path | Content |
| :--- | :--- |
| [src/edca-xr/](src/edca-xr/) | ns-3 program (scenario, XR source, header) |
| [scripts/run.sh](scripts/run.sh) | All experiments, records each sweep in `sweep.txt` |
| [scripts/fplib.py](scripts/fplib.py) | Reading, derived metrics, paired CI |
| [scripts/check_a4.py](scripts/check_a4.py) | A4 bit for bit check |
| [scripts/verify_xr.py](scripts/verify_xr.py) | XR source against the model |
| [scripts/analyse_validate.py](scripts/analyse_validate.py) | Validation ladder V1 to V5 |
| [scripts/analyse_factorial.py](scripts/analyse_factorial.py) | Factorial: tables, factor effects, figures |
| [results/a4check/](results/a4check/) | A4 check |
| [results/traffic/](results/traffic/) | XR source verification |
| [results/validate/](results/validate/) | Validation ladder |
| [results/pcap/](results/pcap/) | AP trace: XR, pose on, TXOP default, 6 Mb/s (Wireshark: CF-End is `wlan.fc.type_subtype == 0x001e`) |
| [results/factorial/](results/factorial/) | Main results |
