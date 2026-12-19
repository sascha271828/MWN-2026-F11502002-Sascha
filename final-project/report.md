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
  - [10 Reviewer questions](#10-reviewer-questions)
  - [References](#references)
  - [Appendix: files](#appendix-files)



## Summary

**Question.** Mangold et al. [P1] show in Fig. 8 how EDCA restrains the lower access categories (ACs) as the offered load rises, with memoryless (Poisson) traffic on every AC.\
Does the picture change when AC_VI carries the 3GPP XR split rendering stream [S1] at the same mean load, when the stations send the XR pose stream back to the AP, and when the ACs may send more than one frame per TXOP?

**Method.** The A4 baseline (Fig. 8 in ns-3.48, 1 AP, 3 stations, 802.11a at 24 Mb/s) is extended by three factors, each with two levels, and run as a full factorial on the 12 load points of Fig. 8: AC_VI model {Poisson, XR}, uplink pose {off, on}, TXOP limit {0, ns-3 default}. 8 configurations × 12 loads × 100 runs of 30 s.\
Metrics from A3: throughput, packet delay, MAC access delay and jitter per AC, frame (eye buffer) delay against a 10 ms budget, packet and frame loss, collisions.

**Evidence that the simulation is right.** With the default factors the program reproduces the A4 results bit for bit. New mechanisms are checked against hand calculations (section 6.5): the pose stream alone, the TXOP of one saturated AC (which revealed a CF-End frame that ns-3 sends to end a TXOP), collisions between pose and AP frames, and the TXOP saving for one XR stream. All agree within the confidence interval; the only deviations are explained (pose sources with locked phases in 8 of 100 runs, and timeouts counted at the edge of the measurement window).

**Results** ([section 7](#7-results)).
- EDCA prioritises in the same way under both traffic models with the parameters of Mangold et al. [P1]: the ACs lose throughput in the same order and at the same loads as in Fig. 8 (7.1).
- The XR stream pays for its bursts itself: with TXOP 0 and below saturation its 99 % packet delay about doubles (2.2 to 4.8 ms at 3 Mb/s per AC), because the MSDUs of an eye buffer arrive together and queue behind each other; at 6 Mb/s only 33 % instead of 74 % of the frames arrive within 10 ms (7.2).
- Changing the parameters has a larger effect than changing the traffic model: with the default TXOP limit AC_VI nearly doubles its share at overload, at the cost of AC_VO, under both traffic models (7.1).
- The uplink pose stream causes collisions with the downlink frames: although it offers only 0.23 Mb/s, it takes about 1 Mb/s (TXOP 0) to 1.75 Mb/s (default TXOP) from AC_VO at overload (7.1, 7.3).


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

**Gap.** These works evaluate XR over modern Wi-Fi as a whole (aggregation, wide channels, real traces). None of them isolates what the arrival process alone does to EDCA prioritisation, at the same mean load, against a known baseline. That is what the factorial design on the Fig. 8 axis does, with the price of a deliberately old and simple PHY.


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
| Runs | 100 per point (run 1 to 100, seed 1): 9600 runs | Independent replications: ns-3 derives every random stream from the seed and the run number, and different run numbers select non-overlapping substreams of the MRG32k3a generator. The ns-3 manual recommends a fixed seed and an advancing run number as the statistically rigorous way, because two different seeds do not guarantee non-overlapping streams [N1] |
| Timing | Sources start at 1 s, 1 s warm up, 30 s measured, 1 s drain | Drain: no new traffic; packets and frames generated in the window are still counted when they arrive (section 6.4) |
| RNG streams | Wi-Fi from 100, downlink sources from 1000, phases 900, pose sources from 2000, pose phases 901 | The AC_VO, AC_BE and AC_BK sources draw the same numbers in all 8 configurations (common random numbers) |
| Statistics | Mean over the runs and 95 % Student t interval; differences between configurations paired by run number | Pairing removes the shared part of the run to run variation |
| Relevance | Every difference is classified against an equivalence margin δ: relevant (interval entirely outside ±δ), negligible (entirely inside), undecided (overlaps ±δ) | δ = 1 ms for delays, 0.135 Mb/s for throughput, 0.01 for shares, loss and timeouts per MPDU; see below |
| Delay histograms | Packet and frame delay in 50 µs bins, access delay in 5 µs bins; written (gzip) at 3, 6 and 9 Mb/s for the CCDFs | Quantiles: upper edge of the bin |

**Why equivalence margins.** With 100 paired runs the intervals are so narrow that almost every difference between two configurations excludes zero: a test against zero then reflects the number of runs more than the network, and it can never show that something does *not* change, which is what H1 and H3 claim. The differences are therefore tested against margins fixed before reading the results (equivalence test with two one sided tests; using the 95 % instead of the 90 % interval makes it conservative):

| Metric | δ | Reason |
| :--- | ---: | :--- |
| Delays (mean and 99 %, all ACs and pose) | 1 ms | 10 % of the 10 ms budget of the XR frames [R1] and of the pose uplink [S1, cl. 5.9.2] |
| Throughput | 0.135 Mb/s | 1 % of the about 13.5 Mb/s the channel delivers |
| Frames within 10 ms, loss, ACK timeouts per MPDU | 0.01 | 1 percentage point |

The margins are absolute. In overload, where delays are hundreds of milliseconds, a difference beyond 1 ms can be relevant by the margin and still meaningless for an application that has long missed its budget; the text says so where it happens. [results/factorial/factorial.md](results/factorial/factorial.md) ends with the number of relevant, negligible and undecided differences at δ/2, δ and 2δ, and section 7 states which verdicts change with the margin.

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

Switching to the optimized build profile makes the runs considerably faster:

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
./scripts/run.sh all                    # validate, traffic, a4check, pcap, cfend, example, factorial
python scripts/check_a4.py              # results/a4check/a4check.md, must say identical
python scripts/verify_xr.py             # results/traffic/traffic.md
python scripts/count_cfend.py           # results/cfend/cfend.md 
python scripts/analyse_validate.py      # results/validate/validate.md
python scripts/analyse_factorial.py     # results/factorial/
python scripts/slide_figures.py         # slides/figures/ (presentation, needs results/example/)
```

[REPRODUCE.md](REPRODUCE.md) lists for every figure and table the script, command, input and seeds.


`run.sh` refuses to run on an ns-3 with the A4 legacy countdown patch applied. All experiments together (9600 factorial and 800 validation runs) took 18 h 55 min on 8 cores; the run number is the outer loop, so an interrupted sweep has the same runs at every point and continues where it stopped.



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

**Verification of the source** ([results/traffic/traffic.md](results/traffic/traffic.md), AC_VI alone, every MSDU logged): eye buffer size and jitter pass a KS test against the model (p = 0.71 to 0.73 and 0.82), both eye buffers leave at the same instant in 1794 of 1794 frames, and the measured MSDU load is within 0.13 % of the target at 1.5, 6 and 30 Mb/s. The size histograms have spikes and gaps next to multiples of 476 byte (at 1.05 M for 1.5 Mb/s, at 1.0 M for 6 Mb/s). They are not outliers: a last fragment shorter than the 16 byte `XrHeader` is padded to 16 byte, so every eye buffer drawn 1 to 15 byte above a multiple of 476 byte is sent with the same size. The model in the figure and in the KS test is therefore passed through the same packetisation. The jitter is shown for one load, because the jitter stream draws the same numbers at every load.

![Eye buffer size and jitter against the model](results/traffic/xr_source.png)

**Side effect of the packetisation.** The same MSDU load is not the same airtime. Every eye buffer ends with a partial MSDU, so the XR source sends more and smaller MSDUs than Poisson, and every MSDU costs a PHY header, SIFS, ACK, AIFS and backoff:

| Load per AC | 1.5 Mb/s | 6 Mb/s | 30 Mb/s |
| :--- | ---: | ---: | ---: |
| MSDUs per eye buffer | 1.44 | 4.54 | 20.83 |
| Mean MSDU size (Poisson: 512 byte) | 362 | 459 | 501 |
| Airtime per offered bit, XR / Poisson (frame exchange, AIFS, mean backoff) | 1.19 | 1.05 | 1.01 |

At low load XR needs up to 19 % more airtime for the same MSDU load. This is part of what real XR traffic does to a Wi-Fi MAC, but it is not burstiness, so the results separate the two where possible.

### 6.2 Uplink pose stream

With `--uplinkPose=true` every station sends a 60 byte UDP payload every 10 ms on AC_VO to the AP (96 byte MSDU, 64 µs on the air), with a random phase per station, and uses the EDCA set of Table 1. The stations now contend with the AP: a pose frame and an AP frame that start in the same slot collide, and both senders retry with a doubled contention window.

### 6.3 TXOP limit

With `--defaultTxop=true` the ns-3 default TXOP limits of IEEE 802.11-2020 for OFDM apply on the AP and the stations: AC_VO 2.080 ms (7 frame exchanges of a 512 byte MSDU), AC_VI 4.096 ms (15), AC_BE and AC_BK 0. Inside a TXOP the frames follow each other after a SIFS, without AIFS and backoff. A PCAP of a saturated AC showed one more frame than expected: when the rest of the TXOP is too short for another exchange, ns-3 ends the TXOP with a CF-End frame (TXOP truncation), sent at the 6 Mb/s basic rate (52 µs). It is part of every TXOP of a backlogged AC and costs 3.5 % of the throughput of a saturated AC_VO.

### 6.4 New measurements

**Access delay.** Each EDCA function serves its queue one MPDU at a time and in arrival order, so an MSDU reaches the head of its queue when it is enqueued or when its predecessor leaves (ACK, or a drop at the retry limit or lifetime), whichever is later: $D_{acc} = t_{ACK} - \max(t_{enq}, t_{prev})$, kept per transmitter and AC.

**Drain.** A4 counted only packets that arrive inside the window. A frame generated shortly before the end of the window but delivered after it then counts as lost and its delay is never seen, which in overload (about 450 ms of queueing) biases the frame loss by about 1.5 % for a 30 s window and censors the delay tail. The simulation now runs 1 s longer without new traffic; packets and frames generated in the window are counted when they arrive in that time, and the packet loss is computed on the same basis as the frame loss. Throughput, packet delay and access delay are still counted inside the window only, as in A4.

### 6.5 Validation ladder

Before interpreting the factorial, the new mechanisms are checked in the simplest cases that have a hand calculation, as for A4 ([results/validate/validate.md](results/validate/validate.md), 100 runs of 30 s per case):

| Step | Case | Hand calculation | ns-3 | |
| :--- | :--- | :--- | :--- | :--- |
| V1 | Pose alone: immediate access (medium idle for longer than AIFS, no backoff), wait for the next slot boundary uniform on [0, 9] µs | Delay 64 + 4.5 = 68.5 µs, access 108 + 4.5 = 112.5 µs, jitter 2.6 µs | 68.5, 112.5, 2.6 µs (92 of 100 runs; 8 runs with locked phases, below) | ✓ |
| V2 | One saturated AC with the default TXOP: 7 (AC_VO) and 15 (AC_VI) frames per TXOP plus CF-End | 14.722 and 15.068 Mb/s | 14.721 and 15.066 Mb/s (CI below 0.001) | ✓ |
| V3 | Pose against a saturated AC_VO, 1 station: every collision costs both sides one ACK timeout | Station timeouts = AP timeouts in every run, up to ±1 at the window edges | 110898 against 110896: equal in 98 runs, +1 in 2 runs (expected 1.0 edge events) | ✓ |
| V4 | Same with 3 stations: the receiving station hears the AP at 5 m and the colliding station at 8.66 m (7.2 dB), so the AP frame can survive (capture) | Station timeouts > AP timeouts | 404556 > 275905 | ✓ |
| V5 | One XR stream alone (1 Mb/s): the TXOP saves AIFS + 3.5 σ − SIFS = 49.5 µs per MSDU after the first of an eye buffer pair | Packet delay −101.2 µs, frame delay −135.7 µs | −101.2 ± 0.1, −135.7 ± 0.2 µs | ✓ |

**Counting at the window edge (V3).** A timeout is counted when it fires inside the measurement window. After a collision the station's timeout fires 140 µs before the AP's, because the pose frame (64 µs) is shorter than the AP frame (204 µs). A collision in the last 140 µs of the window therefore counts for the station only, one in the 140 µs before the window for the AP only. With about 37 collisions per second and two edges per run, 1.0 such events are expected in 100 runs; 2 were observed (runs 91 and 94, both +1). Repeating run 94 with the window end moved by 1 ms gives a difference of exactly 0. The effect is at most one timeout in a run of about 1100.

Two findings of the ladder matter for the results:

1. **Phase locking of the pose sources (V1, 8 of 100 runs).** The pose sources are strictly periodic with the same period, so the relative phase of two stations stays the same for the whole run. If the second packet arrives during the exchange of the first or the AIFS after it, its station defers every 10 ms (runs 1, 70, 75, 78, 79): the access delay rises from 112.5 to 136 to 156 µs, without any collision. If both packets reach the same slot boundary, the two stations collide in every period (runs 25, 48, 66): 0.54 to 0.57 ACK timeouts per packet and an access delay of 250 to 257 µs. A pair locks if its phases lie within one exchange plus AIFS (142 µs) of each other; with 3 pairs and phases uniform on 10 ms this gives P ≈ 3 · 2 · 142 µs / 10 ms = 8.5 %, against 8 of 100 runs observed (3.5 to 15.2 %, 95 % interval). Real devices have independent clocks and their phases drift. The factorial averages over this effect with its probability, which widens the CI of the pose metrics.
2. **Capture (V4).** With three stations about a third of the collisions (32 %) are survived by the AP frame. A collision therefore always costs the pose frame a retry, but not always the downlink frame.


## 7 Results

All tables with confidence intervals are in [results/factorial/factorial.md](results/factorial/factorial.md), all numbers per configuration, load and AC in [results/factorial/summary.csv](results/factorial/summary.csv) (100 runs of 30 s per point, mean ± 95 % CI, differences paired by run). "Relevant", "negligible" and "undecided" refer to the margins of section 4 (1 ms, 0.135 Mb/s, 1 percentage point). In every figure, colour is the AC_VI traffic model (blue Poisson, orange XR), solid lines are pose off and dashed lines pose on, and the two columns are the two TXOP levels. "Below saturation" means loads at which AC_VI delivers at least 95 % of its frames within 10 ms in every configuration of a column: up to 4.5 Mb/s with both TXOP levels. At 6 Mb/s with the default TXOP all configurations but one stay above 95 % (XR with pose on: 94.8 %).

### 7.1 H1: throughput per AC

![Throughput per AC, Poisson against XR, rows pose off / on, columns TXOP 0 / default](results/factorial/fig8_cells.png)

**The shape of Fig. 8 does not depend on the traffic model.** In all four cells the Poisson and XR curves lie on top of each other below 3 Mb/s and in overload: below 3 Mb/s every difference is at most 0.001 Mb/s, and from 12 Mb/s on at most 0.03 Mb/s with TXOP 0 and 0.12 Mb/s with the default TXOP, all negligible against the margin of 0.135 Mb/s except one undecided cell (AC_VI −0.12 ± 0.02 Mb/s at 12 Mb/s, pose on, default TXOP). What changes Fig. 8 are the other two factors:

| Overload (30 Mb/s), Poisson | AC_VO | AC_VI | AC_BE |
| :--- | ---: | ---: | ---: |
| pose off, TXOP 0 (A4 baseline) | 11.22 | 2.73 | 0.13 |
| pose off, TXOP default | 9.77 | 5.11 | 0.01 |
| pose on, TXOP 0 | 10.25 | 2.58 | 0.12 |
| pose on, TXOP default | 8.03 | 5.37 | 0.01 |

The default TXOP lets AC_VI send up to 15 frames per contention instead of 1 and nearly doubles its overload share, at the cost of AC_VO. The pose stream takes about 1 Mb/s (TXOP 0) to 1.75 Mb/s (TXOP default) from AC_VO at overload, although it offers only 3 × 100 × 96 byte = 0.23 Mb/s: its collisions and retries cost airtime (7.3).

**In the transition region the traffic model matters, and the sign depends on the TXOP limit.** Table "H1", total of the four ACs, XR minus Poisson:

| Load per AC | pose off, TXOP 0 | pose off, TXOP default | pose on, TXOP 0 | pose on, TXOP default |
| ---: | ---: | ---: | ---: | ---: |
| 3 | 0.00 | +0.15 | −0.22 | +0.23 |
| 3.6 | −0.24 | +0.28 | −0.25 | +0.28 |
| 4.5 | −0.26 | +0.37 | −0.27 | +0.31 |
| 6 | −0.26 | +0.24 | −0.26 | +0.07 |

Below the knee of AC_VI the difference falls entirely on AC_BE and AC_BK, the ACs that live on the capacity AC_VO and AC_VI leave over. Near the knee of AC_VI (7.5 to 9 Mb/s, with the pose stream already from 6 Mb/s) AC_VI itself loses 0.07 to 0.32 Mb/s with XR; relevant at 7.5 Mb/s in three of the four cells (−0.16 to −0.21 Mb/s), at 6 Mb/s with pose on and TXOP 0 (−0.32 Mb/s) and at 9 Mb/s with pose on and the default TXOP (−0.16 Mb/s). In the last cell AC_VO gains about 0.1 Mb/s from 9 to 18 Mb/s at the same time, below the margin.

The PCAP traces of `run.sh cfend` at 4.5 Mb/s ([results/cfend/cfend.md](results/cfend/cfend.md)) show why:

| AC_VI per second (4.5 Mb/s, pose off) | Poisson | XR |
| :--- | ---: | ---: |
| MSDUs | 1044 | 1251 |
| TXOPs with TXOP 0 (= MSDUs) | 1044 | 1251 |
| TXOPs with the default TXOP | 529 | 136 |
| Frames per TXOP with the default TXOP | 1.97 | 9.21 |
| CF-End time with the default TXOP [ms per s] | 36.0 | 9.1 |

1. **TXOP 0: XR needs more MSDUs.** At the same MSDU load XR sends 20 % more MSDUs at 4.5 Mb/s (40 % at 1.5 Mb/s) (partial last MSDU of every eye buffer, section 6.1), and every one contends and pays the PHY header, SIFS, ACK, AIFS and backoff. A rough estimate: 207 more MSDUs per second at about 140 µs of fixed cost each is 29 ms of channel time per second, worth 0.33 Mb/s of AC_BE frames (about 360 µs per 512 byte frame); measured 0.26 Mb/s. The estimate is an upper bound, because idle backoff slots are partly shared between the ACs.
2. **Default TXOP: XR needs fewer TXOPs.** ns-3 ends every TXOP whose limit is not used up with a CF-End (68 µs with the SIFS before it). A Poisson MSDU travels with about one other MSDU per TXOP and pays half a CF-End, an XR eye buffer pair shares one TXOP and one CF-End among 9 frames. XR saves 27 ms of CF-End time per second on AC_VI (and 7 ms on AC_VO, whose TXOPs carry slightly more frames with XR), plus 393 contentions per second. This outweighs the extra MSDUs, and AC_BE and AC_BK gain.

**H1 is rejected in the transition region.** Against the margin of 0.135 Mb/s, 24 of the 192 per AC differences are relevant, all between 3 and 9 Mb/s; below 3 Mb/s and in overload every difference is negligible (one undecided). The deviation is small: at most 0.32 Mb/s per AC and 0.38 Mb/s in total, below 3 % of the about 13.5 Mb/s the channel delivers. The rejection therefore depends on the margin: at δ/2 40 differences are relevant, at 2δ = 0.27 Mb/s only two (AC_BK +0.28 Mb/s at 3.6 Mb/s, pose off, default TXOP; AC_VI −0.32 Mb/s at 6 Mb/s, pose on, TXOP 0). It does not come from the burstiness as such: it comes from the number of MSDUs and of TXOPs that the same load needs.

### 7.2 H2: delay of AC_VI

![AC_VI delay metrics, columns TXOP 0 / default](results/factorial/vi.png)

**Below saturation XR doubles the AC_VI delay, although its access is faster** (pose off):

| Load | TXOP | Mean packet delay [ms] Poisson / XR | 99 % [ms] Poisson / XR | Mean access delay [ms] Poisson / XR |
| ---: | :--- | ---: | ---: | ---: |
| 1.5 | 0 | 0.31 / 0.62 | 1.02 / 1.88 | 0.33 / 0.30 |
| 3 | 0 | 0.58 / 1.60 | 2.20 / 4.80 | 0.46 / 0.42 |
| 4.5 | 0 | 1.17 / 3.23 | 5.04 / 9.18 | 0.56 / 0.53 |
| 1.5 | default | 0.31 / 0.50 | 0.99 / 1.30 | 0.33 / 0.24 |
| 3 | default | 0.52 / 1.03 | 1.71 / 2.57 | 0.44 / 0.28 |
| 4.5 | default | 0.72 / 1.63 | 2.59 / 4.65 | 0.47 / 0.30 |

The mean delay rises by a factor of 2.0 to 2.8 with TXOP 0 and 1.6 to 2.3 with the default TXOP, the 99 % delay by 1.8 to 2.2 and 1.3 to 1.8. In absolute terms the increase is small against the 10 ms budget at light load: at 1.5 Mb/s it stays below the 1 ms margin (mean +0.31 ms, 99 % +0.86 ms with TXOP 0). It is relevant at the 99 % level from 3 Mb/s on with TXOP 0 (+2.6 ms) and at 4.5 Mb/s with the default TXOP (+2.1 ms); the mean delay passes the margin only at 4.5 Mb/s with TXOP 0 (+2.1 ms; at 3 Mb/s +1.02 ± 0.03 ms is undecided). The access delay of XR is lower in every case (shorter partial MSDUs, and with the default TXOP no AIFS and backoff inside a TXOP). The extra delay of XR is therefore queueing: the 2 × 1.4 to 3.5 MSDUs of an eye buffer pair (1.5 to 4.5 Mb/s) arrive at once and wait for each other. At 3 Mb/s with TXOP 0 the waiting in the queue (mean packet delay + SIFS + ACK − mean access delay) is 0.16 ms for Poisson and 1.21 ms for XR, while the access delay is 0.46 and 0.42 ms. The AP trace of `run.sh example` (3 Mb/s, TXOP 0, pose off, run 1) shows it MSDU by MSDU: over the 90 frame instants of 0.5 s, the MSDU at position 1, 2, 3, 4, 5 of a burst waits on average 0.58, 1.08, 1.50, 1.89, 2.36 ms before it is sent, about 0.45 ms per position, against 0.37 ms for a Poisson MSDU ([slides/figures/](slides/figures/), `b_trace_position.png` and `s5_example.png`). The eye buffer (frame) delay is a little above the packet delay of XR (3.85 against 3.23 ms at 4.5 Mb/s, TXOP 0), because a frame waits for its last MSDU. With the pose stream the numbers are similar.

**The knee moves.** Up to 4.5 Mb/s every configuration delivers at least 96.9 % of the eye buffers within 10 ms. At 6 Mb/s the configurations separate: with TXOP 0 and pose off 74 % of the Poisson frames but only 33 % of the XR eye buffers arrive within 10 ms, with the pose stream neither model meets the budget (AC_VI is already in overload, delay 265 to 315 ms), and with the default TXOP 98 to 100 % (Poisson) and 94.8 to 99.3 % (XR) do. From 7.5 Mb/s on at most 1 % of the frames arrive within 10 ms in any configuration. The default TXOP thus moves the knee of AC_VI from about 5 to about 7 Mb/s, and the pose stream moves it down by about 1 Mb/s with TXOP 0.

**The second half of H2 does not hold.** Just below saturation the XR tail is longer, not shorter (6 Mb/s, TXOP 0, pose off: 99 % delay 53.6 against 32.8 ms). In overload both models are bounded by the 500 ms MSDU lifetime; their 99 % delays differ by less than 5 %.

H2: **first half confirmed, second half rejected.**

### 7.3 H3: AC_VO and the pose stream

![AC_VO delay metrics, columns TXOP 0 / default](results/factorial/vo.png)

![Uplink pose stream, columns TXOP 0 / default](results/factorial/pose.png)

**TXOP 0: no relevant effect of the traffic model on delay and loss.** Below 12 Mb/s XR changes the AC_VO mean delay by −0.10 to +0.003 ms and its 99 % delay by −0.49 to +0.02 ms; for the pose stream the mean changes by at most 0.02 ms, the 99 % delay by at most 0.08 ms and the loss by less than 0.01 %. Most of these differences exclude zero thanks to the 100 paired runs, but every one is negligible against the 1 ms margin; only the AC_VO 99 % delay at 9 Mb/s with pose on (−0.49 ± 0.20 ms) would be undecided at δ/2. This is the A4 finding, now with real contention: an AC_VI burst can delay AC_VO by at most one frame, because with TXOP 0 every MSDU of the burst contends again.

**TXOP 0: the pose stream collides slightly more often.** At 1.5 to 3.6 Mb/s XR raises the ACK timeouts per pose MPDU by 0.014 to 0.017 (for example 0.063 to 0.078 at 1.5 Mb/s), relevant against the margin of one percentage point; at 4.2 and 4.5 Mb/s the rise (+0.010 and +0.012) is undecided, and at 2δ it is negligible everywhere. The cause is the one of H1: at the same load XR sends 20 to 40 % more MSDUs, and every additional transmission attempt of the AP is another chance to meet a pose frame in the same slot. The retries do not show in the pose delay (at most +0.02 ms on the mean).

**Default TXOP: AC_VO and the pose stream pay for the XR bursts.** From 1.5 to 6 Mb/s XR raises the AC_VO mean delay by 0.03 to 0.58 ms (negligible) and its 99 % delay by 0.35 to 1.65 ms, relevant at 3 to 6 Mb/s with pose off and at 3 to 4.5 Mb/s with pose on (+1.13 to +1.65 ms; exception: −0.49 ms at 6 Mb/s with pose on). For the pose stream the mean delay rises by at most 0.57 ms at every load (negligible), the 99 % delay by 0.34 to 2.72 ms from 1.5 to 18 Mb/s, relevant from 3 to 15 Mb/s except at 6 Mb/s (+0.88 ± 0.13 ms, undecided). The pose collisions rise by 0.018 to 0.045 timeouts per MPDU at 4.2 to 6 Mb/s. A TXOP of AC_VI now carries 9 frames on average instead of 2 (7.1), about 2.4 ms during which AC_VO cannot access the channel. Of these costs only the pose 99 % delay at 7.5 and 9 Mb/s (+2.6 and +2.7 ms) and the pose collisions at 6 Mb/s stay relevant at 2δ.

**Default TXOP with pose on, above 6 Mb/s: the sign reverses for AC_VO.** In this cell AC_VO itself saturates at about 8 Mb/s (mean delay 25 ms at 7.5 Mb/s, about 250 ms from 9 Mb/s on). XR lowers its mean delay by 2.7 to 4.8 ms and its 99 % delay by 5.1 to 15.4 ms from 7.5 to 18 Mb/s, relevant at all three margins, because the fewer TXOPs of XR leave AC_VO about 0.1 Mb/s more throughput (7.1). From 9 Mb/s on this is about 2 % of a delay far beyond any budget: relevant by the margin, not for an application.

**The pose budget is broken by the TXOP, not by the traffic model.** With TXOP 0 the 99 % pose delay stays at or below 2.7 ms at every load. With the default TXOP it is 4.4 (Poisson) and 6.4 ms (XR) at 4.5 Mb/s, 11.9 and 12.8 ms at 6 Mb/s and 22 to 25 ms from 7.5 Mb/s on, above the 10 ms that TR 26.926 expects for the pose uplink. Collisions grow with the load: from 0.06 to 0.08 ACK timeouts per pose MPDU at 1.5 Mb/s to 0.66 (TXOP 0) and 0.81 (TXOP default) at 30 Mb/s. Almost every pose packet still arrives (loss at most 0.11 %): the retries cost delay and AC_VO airtime, not packets.

H3: **confirmed for TXOP 0 for delay and loss, with a small relevant rise of the pose collisions at light load; rejected for the default TXOP** up to 6 Mb/s.

### 7.4 H4: frame loss against packet loss

Loss of AC_VI with XR (table "H4"); with Poisson the packet and the frame loss are identical in every configuration, as they must be:

| Load | Configuration | Packet loss | Eye buffer loss | Ratio |
| ---: | :--- | ---: | ---: | ---: |
| 9 | pose off, TXOP 0 | 0.538 | 0.709 | 1.32 |
| 9 | pose off, TXOP default | 0.366 | 0.456 | 1.25 |
| 9 | pose on, TXOP 0 | 0.623 | 0.792 | 1.27 |
| 9 | pose on, TXOP default | 0.428 | 0.509 | 1.19 |
| 12 | pose off, TXOP 0 | 0.784 | 0.943 | 1.20 |
| 30 | pose off, TXOP 0 | 0.911 | 1.000 | 1.10 |
| 30 | pose off, TXOP default | 0.833 | 0.964 | 1.16 |

The eye buffer loss is higher than the packet loss everywhere, but much less than independent packet losses would give. At 9 Mb/s an eye buffer has about 6.6 MSDUs; with a packet loss of 0.54 and independent losses it would arrive complete with probability $0.46^{6.6} \approx 0.006$, a loss of 99 %, against 71 % measured. The losses are clustered: the MSDUs of one eye buffer sit next to each other in the AP queue and are dropped together, by the full queue (tail drop) or by the lifetime.

H4: **confirmed**, with a ratio of 1.1 to 1.3 instead of "much higher". As worded, H4 can hardly fail in overload: a frame loss cannot exceed 1, so with packet losses of 0.37 to 0.91 the ratio is bounded by 1.1 to 2.7 in the table above. The effect of the bursts shows more clearly in the transition region, through the frames within 10 ms (7.2). In overload the question is anyway academic: from 7.5 Mb/s on no eye buffer arrives within 10 ms.

### 7.5 H5 and the factor effects

Table "Factor effects" (paired by run) gives the main effect of each factor and the three two factor interactions.

**H5: the default TXOP helps XR more than Poisson.** The interaction AC_VI model × TXOP is −1.88 ± 0.08 ms on the AC_VI 99 % delay at 3 Mb/s, and at 6 Mb/s −28.0 ± 3.2 ms on its mean delay and +0.19 ± 0.01 on the share of eye buffers within 10 ms, all relevant: the TXOP removes the contention between the MSDUs of an eye buffer pair, which Poisson traffic hardly has. On the AC_VI mean delay at 3 Mb/s the interaction (−0.56 ± 0.03 ms) is negligible, because the mean is small there. The price is paid by AC_VO: the same interaction is +1.23 ± 0.08 ms on its 99 % delay at 3 Mb/s (relevant), while on its mean delay (+0.15 ms at 3 Mb/s, +0.54 ms at 6 Mb/s) it stays below the margin. H5: **confirmed** on the 99 % delays and on the frames within 10 ms.

**Ranking of the factors.** The TXOP limit is the strongest factor for almost every metric: +2.6 Mb/s for AC_VI at overload, −148 ms AC_VI mean delay and +0.71 frames within 10 ms at 6 Mb/s, +4.3 ms AC_VO 99 % delay at 6 Mb/s. At light load it costs capacity: −0.29 Mb/s of AC_BK at 3 Mb/s, the CF-End frames of 7.1. The pose stream is second: it costs AC_BK 0.51 Mb/s at 3 Mb/s and AC_BE 0.58 Mb/s at 6 Mb/s, and adds 140 ms to the AC_VI mean delay at 6 Mb/s, where it pushes AC_VI over its knee. The traffic model is the weakest factor on throughput (at most 0.11 Mb/s as main effect, negligible at all four loads of the table) but doubles the AC_VI delay below saturation (+0.79 ms mean, negligible; +1.72 ms 99 %, relevant at 3 Mb/s).

### 7.6 Delay distributions

![Delay CCDF at 6 Mb/s per AC](results/factorial/ccdf_load_6.png)

CCDFs at 3, 6 and 9 Mb/s (`ccdf_load_<x>.png`), all runs pooled, on a logarithmic delay axis shared by the two TXOP columns. At 6 Mb/s the figure shows the findings of 7.2 and 7.3 in one place: the XR eye buffer delay is shifted to the right of the Poisson packet delay in every configuration; with TXOP 0 and pose on AC_VI is in overload (300 to 400 ms); with the default TXOP the AC_VO and pose curves move to the right, and the pose curves cross the 10 ms budget at about 2 to 3 % with either traffic model.

### 7.7 Verdict

| # | Hypothesis | Verdict |
| :-- | :--- | :--- |
| H1 | Throughput per AC does not change | **Partly rejected.** Same shape of Fig. 8 and same overload values (negligible differences); in the transition region AC_BE and AC_BK lose up to 0.27 Mb/s (TXOP 0) or gain up to 0.38 Mb/s (TXOP default), because XR needs more MSDUs but fewer TXOPs. Relevant at δ = 0.135 Mb/s in 24 of 192 differences, at 2δ in 2 |
| H2 | AC_VI delay grows with the burst at low load, shorter tail near saturation | **First half confirmed** (mean ×2.0 to 2.8, queueing and not access; relevant against the 1 ms margin at the 99 % level from 3 Mb/s on with TXOP 0), **second half rejected** (longer tail just below saturation) |
| H3 | AC_VO and pose not affected | **Confirmed for TXOP 0** on delay and loss (all negligible, at most 0.49 ms), but the pose collisions rise by up to 0.017 timeouts per MPDU at light load; **rejected for the default TXOP** (up to +1.65 ms AC_VO, +2.7 ms pose at the 99 % level) |
| H4 | Frame loss much higher than packet loss in overload | **Confirmed**, ratio 1.1 to 1.3: losses cluster in whole eye buffers |
| H5 | TXOP helps XR more than Poisson, at the cost of AC_VO and pose | **Confirmed** (interaction −1.9 ms on the AC_VI 99 % delay, +1.2 ms on the AC_VO 99 % delay at 3 Mb/s; on the mean delays below the margin) |

---




## 8 Limitations

1. **Old PHY on purpose.** 802.11a at 24 Mb/s, 20 MHz, no aggregation and no block ACK, to stay on the axis of Fig. 8.\
A real XR link (802.11ac/ax/be) aggregates a whole eye buffer into a few A-MPDUs, so the per MSDU overhead of section 6.1 and the difference between the TXOP levels shrink. 
The absolute rates (up to 30 Mb/s per AC) are far below the 30 to 45 Mb/s of one XR stream in TR 26.926; only the relative comparison at the same load is meaningful.
2. **Packetisation.** 512 byte MSDUs instead of the 1500 byte packets of TR 26.926, to keep the frame exchange of the baseline. 
The partial last MSDU costs up to 19 % more airtime at low load; burstiness and packetisation are not fully separated.
3. **Same load on every AC.** The Fig. 8 axis loads all four ACs equally; a real XR scenario has one dominant video stream.
4. **Statistical model, not traces.** The XR model has no slice structure, no intra frames and no rate control. Sizes and jitter are drawn independently per frame.
5. **Error free channel, one QBSS, no hidden stations, fixed geometry.** Every ACK timeout is a collision. Capture depends on the 7.2 dB between AP and interfering station given by the geometry and on the Yans error model.
6. **Periodic pose sources without clock drift**: phase locking (section 6.5) persists for a whole run, in about 8 % of the runs.
7. **TXOP defaults of IEEE 802.11-2020**, not of the 2003 draft that [P1] simulated; the CF-End is ns-3 behaviour that the paper's simulator may not have had.
8. **Carried over from A4**: the remaining differences to Fig. 8 (AC_VO/AC_VI split at overload, AC_BK at 3.6 to 4.5 Mb/s), queue size, lifetime and retry limit not reported in [P1], one simulator.
9.  **Resolution of the quantiles**: 50 µs for packet and frame delay, 5 µs for access delay.
10. **Access delay in overload.** Above saturation most AC_VI MSDUs leave the queue by lifetime expiry, and ns-3 removes expired MSDUs only when it next accesses the queue. The instant at which an MSDU reaches the head of the queue is then not well defined, and the access delay (lowest row of `vi.png`) is interpreted only below saturation.
11. **CF-End.** The capacity results of the default TXOP depend on the TXOP truncation of ns-3 (a CF-End after every TXOP that does not use its limit). A simulator or device without it would show a smaller light load cost of the TXOP and a smaller advantage of XR with the default TXOP (7.1).
12. **Absolute equivalence margins.** The verdicts depend on δ (section 4). H1 is the most sensitive: at 2δ only two throughput differences remain relevant. In overload a delay difference can be relevant by the margin and still small against the delay itself (7.3).

## 9 Conclusion


Replacing the Poisson source of AC_VI by the 3GPP XR split rendering model at the same mean load does not change how EDCA prioritises: the ACs lose throughput in the same order and at the same loads as in Fig. 8, and with one frame per TXOP AC_VO and the pose stream do not notice the bursts in their delay (all differences below the 1 ms margin); only the pose collisions rise slightly at light load, because XR needs more MSDUs. The XR stream pays for its burstiness itself: its eye buffers queue behind their own MSDUs, which doubles its delay below saturation and moves its 10 ms knee to a lower load.

The interesting effects come from the interplay with the TXOP limit. With the default TXOP a whole eye buffer pair is sent in one TXOP: that is good for XR (shorter delay, fewer TXOPs and CF-End frames, more capacity left for AC_BE and AC_BK) but bad for AC_VO and the pose stream, which now wait for TXOPs of several milliseconds. The pose stream then misses its 10 ms budget from 6 Mb/s per AC on, with either traffic model. For an XR deployment on EDCA this means that the TXOP limit of AC_VI is a trade-off between the downlink video and the uplink pose, and that the default limit favours the video.

The XR source follows the TR 26.926 model and offers the same MSDU load as the Poisson source; the final project program reproduces A4 bit for bit (also on the optimized build used for the factorial, 7200 of 7200 values); and the new mechanisms (immediate access, TXOP with CF-End, collisions and capture, TXOP saving for one XR stream) agree with hand calculations. The comparison carries one known confound: at the same MSDU load the packetised XR stream needs more MSDUs than the Poisson stream (40 % more at 1.5 Mb/s, 20 % at 4.5 Mb/s).



## 10 Reviewer questions

*To be completed on 21 December with the two questions of the assigned reviewers.*

**Question 1** (reviewer A, slide …): …

Answer: …

**Question 2** (reviewer B, slide …): …

Answer: …


## References

[P1] S. Mangold, S. Choi, G. R. Hiertz, O. Klein and B. Walke, "Analysis of IEEE 802.11e for QoS support in wireless LANs," *IEEE Wireless Communications*, vol. 10, no. 6, pp. 40-50, Dec. 2003, doi: 10.1109/MWC.2003.1265851.

[P2] Z. Kong, D. H. K. Tsang, B. Bensaou and D. Gao, "Performance analysis of IEEE 802.11e contention-based channel access," *IEEE JSAC*, vol. 22, no. 10, pp. 2095-2106, Dec. 2004, doi: 10.1109/JSAC.2004.836019.

[P3] C.-L. Huang and W. Liao, "Throughput and delay performance of IEEE 802.11e enhanced distributed channel access (EDCA) under saturation condition," *IEEE Trans. Wireless Communications*, vol. 6, no. 1, pp. 136-145, Jan. 2007, doi: 10.1109/TWC.2007.04796.

[S1] 3GPP TR 26.926, "Traffic Models and Quality Evaluation Methods for Media and XR Services in 5G Systems," V19.0.0 (j00).

[R1] Performance of Joint XR and Best Effort eMBB Traffic in 5G-Advanced Networks, arXiv:2301.08489 (XR at 60 frames/s with 10 to 15 ms latency budget at 99 % reliability, following 3GPP TR 38.838).

[R2] M. Lecci et al., "An ns-3 Implementation of a Bursty Traffic Framework for Virtual Reality Sources," WNS3 2021, doi: 10.1145/3460797.3460807, arXiv:2103.04609.

[R3] M. Lecci et al., "An Open Framework for Analyzing and Modeling XR Network Traffic," arXiv:2108.04577.

[R4] M. Carrascosa-Zamacois et al., "Performance Evaluation of MLO for XR Streaming: Can Wi-Fi 7 Meet the Expectations?," arXiv:2407.05802.

[N1] ns-3 Manual, "Random Variables," section "Seeding and independent replications," https://www.nsnam.org/docs/manual/html/random-variables.html.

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
| [scripts/count_cfend.py](scripts/count_cfend.py) | TXOPs and CF-End frames per AC from the `cfend` traces |
| [results/cfend/](results/cfend/) | AP traces at 4.5 Mb/s: Poisson and XR, TXOP 0 and default (`cfend.md`) |
| [results/example/](results/example/) | AP traces at 3 Mb/s, TXOP 0, pose off: Poisson and XR, run 1 (worked example of the presentation) |
| [scripts/slide_figures.py](scripts/slide_figures.py) | Figures of the presentation and the table of every number on the slides |
| [slides/](slides/) | Slides (`1_Sascha_EDCA_under_XR_Traffic.pptx`), speaker guide (`SLIDES.md`), figures (`figures/`, `numbers.md`) |
| [claim-sheet.md](claim-sheet.md) | One page claim sheet of the presentation |
| [REPRODUCE.md](REPRODUCE.md) | Scripts, commands, inputs and seeds of every figure |