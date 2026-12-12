"""Validation ladder of the modification (scripts/run.sh validate): every new
mechanism is checked against a value that can be calculated by hand, before
the factorial results are interpreted.

  V1 pose alone            immediate access, access delay of one exchange;
                           share of runs with locked pose phases
  V2 TXOP, one AC alone    frames per TXOP and throughput (incl. CF-End)
  V3 pose vs AP, 1 STA     every collision is seen by both sides (±1 per run
                           at the window edges)
  V4 pose vs AP, 3 STAs    the difference to V3 is capture at the receiver
  V5 XR on AC_VI alone     TXOP saving per MSDU of an eye buffer pair (one stream)

  python scripts/analyse_validate.py [--results results/validate]
"""
import argparse
import math
import os

import numpy as np
from scipy import stats

from fplib import RESULTS, mean_ci, read_raw, write_md
from verify_xr import (EYES, FPS, HDR, N_STREAMS, OVERHEAD, PAYLOAD, mean_unit_size, t_data,
                       truncnorm)

SLOT, SIFS, T_ACK = 9.0, 16.0, 28.0
AIFSN = {"AC_VO": 2, "AC_VI": 2}
CWMIN = {"AC_VO": 3, "AC_VI": 7}
TXOP = {"AC_VO": 2080.0, "AC_VI": 4096.0}  # ns-3 defaults for OFDM [us]
T_CFEND = 20 + 4 * math.ceil((16 + 8 * 20 + 6) / 24)  # 20 byte CF-End at 6 Mb/s: 52 us
MSDU_BITS = 512 * 8


def runs(rows, tag, ac):
    return sorted((r for r in rows if r["tag"] == tag and r["ac"] == ac), key=lambda r: r["run"])


def ci(rows, key, scale=1.0):
    m, _, h = mean_ci([r[key] * scale for r in rows])
    return m, h


def f(mh, d=3):
    m, h = mh
    return f"{m:.{d}f} ± {h:.{d}f}" if not math.isnan(h) else f"{m:.{d}f}"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--results", default=os.path.join(RESULTS, "validate"))
    args = ap.parse_args()
    rows = read_raw(args.results)
    n_runs = len({r["run"] for r in rows})
    L = [f"Runs per case: {n_runs}, 30 s each, mean ± 95 % CI over the runs. "
         "Frame times as in the A4 study note: slot 9 µs, SIFS 16 µs, ACK 28 µs, "
         "DATA of a 512 byte MSDU 204 µs, all at 24 Mb/s.", ""]

    # ---------------------------------------------------------------- V1
    t_pose = t_data(60 + OVERHEAD)
    exch = t_pose + SIFS + T_ACK
    pr = runs(rows, "pose-alone", "UL_POSE")
    L += ["## V1 Pose alone: immediate access", "",
          f"A pose MSDU of 60 + 36 = 96 byte lasts {t_pose:.0f} µs. The stations send every "
          "10 ms, so the medium has been idle for longer than AIFS when a pose packet arrives and "
          "its post backoff is long finished: the frame is sent at the next slot boundary, without "
          "backoff. The wait for that boundary is uniform on [0, 9] µs (mean 4.5 µs, STD 2.6 µs).",
          "",
          f"Expected: packet delay {t_pose:.0f} + 4.5 = {t_pose + 4.5:.1f} µs, "
          f"access delay (to the ACK) {exch:.0f} + 4.5 = {exch + 4.5:.1f} µs, jitter 2.6 µs.", ""]
    # A run matches if its 99 % access delay is at most one slot above the
    # exchange. Otherwise the start phases of two stations are locked: they lie
    # so close that the overlap repeats every 10 ms for the whole run, either
    # with deferral only (no ACK timeouts) or with a collision every period.
    match = [r for r in pr if r["p99_access_ms"] * 1e3 <= exch + SLOT + 5]
    defer = [r for r in pr if r not in match and r["ack_timeouts"] == 0]
    coll = [r for r in pr if r not in match and r["ack_timeouts"] > 0]
    L += ["| Runs | Number | Packet delay [µs] | Access delay [µs] | Jitter [µs] | 99 % access [µs] "
          "| ACK timeouts per packet |",
          "| :--- | ---: | ---: | ---: | ---: | ---: | ---: |",
          f"| Hand calculation | | {t_pose + 4.5:.1f} | {exch + 4.5:.1f} | 2.6 | "
          f"≤ {exch + SLOT:.0f}, bin edge {5 * math.ceil((exch + SLOT) / 5):.0f} | 0 |"]

    def per_pkt(r):
        return r["ack_timeouts"] / (r["access_pkts"] + r["drop_retry"])
    if match:
        L.append(f"| Match | {len(match)} | {f(ci(match, 'mean_delay_ms', 1e3), 1)} | "
                 f"{f(ci(match, 'mean_access_ms', 1e3), 1)} | {f(ci(match, 'std_access_ms', 1e3), 1)} | "
                 f"{max(r['p99_access_ms'] for r in match) * 1e3:.0f} (max) | "
                 f"{max(per_pkt(r) for r in match):.3f} (max) |")

    def span(rr, key, scale, d):
        lo, hi = min(r[key] * scale for r in rr), max(r[key] * scale for r in rr)
        return f"{lo:.{d}f} to {hi:.{d}f}"
    for name, rr in (("Locked, deferral", defer), ("Locked, collisions", coll)):
        if rr:
            L.append(f"| {name}: run {', '.join(str(r['run']) for r in rr)} | {len(rr)} | "
                     f"{span(rr, 'mean_delay_ms', 1e3, 1)} | {span(rr, 'mean_access_ms', 1e3, 1)} | "
                     f"{span(rr, 'std_access_ms', 1e3, 1)} | {span(rr, 'p99_access_ms', 1e3, 0)} | "
                     + (f"{min(per_pkt(r) for r in rr):.2f} to {max(per_pkt(r) for r in rr):.2f} |"
                        if max(per_pkt(r) for r in rr) > 0 else "0 |"))
    # Probability that a run locks: a pair of stations locks if the second
    # packet arrives while the first exchange or the AIFS after it is running.
    # Window w = exchange + AIFS, phases uniform on the 10 ms period, 3 pairs.
    aifs = SIFS + AIFSN["AC_VO"] * SLOT
    w = exch + aifs
    p_lock = 3 * 2 * w / 10000
    n_lock = len(defer) + len(coll)
    lo, hi = stats.beta.ppf(0.025, n_lock, len(pr) - n_lock + 1), stats.beta.ppf(
        0.975, n_lock + 1, len(pr) - n_lock)
    L += ["",
          "Matching runs: mean ± 95 % CI over these runs. Locked runs: range over these runs. The "
          "99 % access delay is the upper edge of its 5 µs histogram bin. "
          f"A run matches if its 99 % access delay is at most one slot above {exch:.0f} µs. In "
          "the other runs the random start phases of two stations lie so close together that "
          "the overlap repeats every 10 ms for the whole run, because both sources are strictly "
          "periodic with the same period. If the second packet arrives during the exchange of "
          "the first or the AIFS after it, its station defers (AIFS, backoff): higher access "
          "delay, no ACK timeouts. If both packets reach the same slot boundary, the two "
          "stations collide in every period. Real devices have independent clocks and the "
          "phases would drift apart.", "",
          f"Expected share of locked runs: a pair locks if its phases lie within "
          f"w = {exch:.0f} + {aifs:.0f} = {w:.0f} µs (exchange + AIFS), 3 pairs, phases uniform on "
          f"10 ms: P ≈ 3 · 2w / 10 ms = {100 * p_lock:.1f} %. Observed: {n_lock} of {len(pr)} "
          f"runs ({100 * lo:.1f} to {100 * hi:.1f} %, 95 % Clopper Pearson interval).", ""]

    # ---------------------------------------------------------------- V2
    L += ["## V2 TXOP limit, one saturated AC alone", "",
          "With the ns-3 default TXOP limit an AC sends n frames per TXOP, separated by SIFS, "
          "with n the largest number for which n · (DATA + SIFS + ACK) + (n − 1) · SIFS fits "
          "into the limit. If the remaining TXOP is long enough, ns-3 then ends the TXOP with a "
          f"CF-End frame (TXOP truncation), sent at the 6 Mb/s basic rate: {T_CFEND} µs. "
          "This frame was found in a PCAP trace, it is not in the A4 hand calculation.", "",
          "$$T_{TXOP} = AIFS + \\frac{CW_{min}}{2}\\sigma + n \\cdot T_{DATA} + (2n - 1) \\cdot SIFS "
          "+ n \\cdot T_{ACK} + SIFS + T_{CF\\text{-}End}, \\qquad S = \\frac{n \\cdot 4096\\,bit}{T_{TXOP}}$$",
          "",
          "| AC | TXOP limit [µs] | n | T_TXOP [µs] | S hand [Mb/s] | S ns-3 [Mb/s] | Access hand [µs] | Access ns-3 [µs] |",
          "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for ac in ("AC_VO", "AC_VI"):
        exch5 = t_data(512) + SIFS + T_ACK
        n = int((TXOP[ac] + SIFS) // (exch5 + SIFS))
        t = (SIFS + AIFSN[ac] * SLOT) + CWMIN[ac] / 2 * SLOT + n * exch5 + (n - 1) * SIFS + SIFS + T_CFEND
        s = n * MSDU_BITS / t
        rr = runs(rows, f"txop-{ac[3:]}", ac)
        L.append(f"| {ac} | {TXOP[ac]:.0f} | {n} | {t:.1f} | {s:.3f} | "
                 f"{f(ci(rr, 'throughput_mbps'))} | {t / n:.1f} | {f(ci(rr, 'mean_access_ms', 1e3), 1)} |")
    L += ["", "Without the CF-End the calculation would give 15.26 (AC_VO) and 15.32 Mb/s "
          "(AC_VI), 3.6 % and 1.7 % above ns-3.", ""]

    # ---------------------------------------------------------------- V3, V4
    L += ["## V3 and V4 Pose against a saturated AC_VO of the AP: collisions", "",
          "A pose frame and an AP frame that start in the same slot collide. On the error free "
          "channel an ACK timeout is then the only trace of a collision. With one station, "
          "the station is also the receiver of the AP frame and cannot receive while it "
          "transmits, so every collision must cost both sides one ACK timeout (V3). With three "
          "stations the AP frame is addressed to another station, which receives the AP at 5 m "
          "and the colliding station at 8.66 m: the signal to interference ratio is "
          f"30 · log10(8.66 / 5) = {30 * math.log10(math.sqrt(3)):.1f} dB (log distance path loss, "
          "exponent 3), and the pose frame (64 µs) overlaps only the first part of the AP frame "
          "(204 µs). The AP frame can survive (capture), so the stations see more timeouts than "
          "the AP (V4). The AP cannot receive the pose frame while it transmits, so the pose "
          "frame never survives.", "",
          "| Case | Pose MPDUs | Station ACK timeouts | AP ACK timeouts | Difference (captured) | Timeouts per pose MPDU |",
          "| :--- | ---: | ---: | ---: | ---: | ---: |"]
    for tag, name in (("pose-VO-1sta", "V3: 1 station"), ("pose-VO", "V4: 3 stations"),
                      ("pose-all", "3 stations, all 4 ACs saturated")):
        sta = runs(rows, tag, "UL_POSE")
        ap_rows = [r for r in rows if r["tag"] == tag and r["ac"] != "UL_POSE"]
        st = sum(r["ack_timeouts"] for r in sta)
        at = sum(r["ack_timeouts"] for r in ap_rows)
        mp = sum(r["access_pkts"] + r["drop_retry"] for r in sta)
        L.append(f"| {name} | {mp:.0f} | {st:.0f} | {at:.0f} | {st - at:.0f} | {st / mp:.3f} |")
    # V3 per run: a timeout is counted when it fires inside the window. After a
    # collision the station's timeout fires earlier than the AP's, by the
    # difference of the two frame durations. A collision in that interval before
    # the end of the window counts for the station only (+1), one in that
    # interval before the start of the window for the AP only (-1).
    sta = runs(rows, "pose-VO-1sta", "UL_POSE")
    d_run = {r["run"]: r["ack_timeouts"] for r in sta}
    for r in rows:
        if r["tag"] == "pose-VO-1sta" and r["ac"] != "UL_POSE":
            d_run[r["run"]] -= r["ack_timeouts"]
    off = {k: v for k, v in sorted(d_run.items()) if v != 0}
    dt = t_data(512) - t_pose  # us
    meas = 30.0
    edge = sum(r["ack_timeouts"] for r in sta) / meas * 2 * dt * 1e-6
    L += ["", "Sums over all runs.", "",
          "**V3 per run.** The difference must be zero, up to ±1 per run at the edges of the "
          "measurement window: a timeout is counted when it fires inside the window, and after a "
          f"collision the station's timeout fires {dt:.0f} µs before the AP's (pose frame "
          f"{t_pose:.0f} µs, AP frame {t_data(512):.0f} µs). A collision in the last {dt:.0f} µs "
          "of the window therefore counts for the station only (+1), one in the "
          f"{dt:.0f} µs before the window for the AP only (−1). Expected number of such edge "
          f"events over all runs: collision rate × 2 × {dt:.0f} µs = {edge:.1f}. Observed: "
          f"{len(d_run) - len(off)} of {len(d_run)} runs with difference 0" + (
              "; " + ", ".join(f"run {k}: {v:+.0f}" for k, v in off.items()) if off else "")
          + ".", ""]

    # ---------------------------------------------------------------- V5
    load = 1.0  # one station, one stream: the same stream rate as 3 Mb/s per AC with 3 streams
    m = mean_unit_size(load * 1e6 / 8 / (FPS * EYES))
    model = truncnorm(m, m * 0.105, m * 0.5)
    rng = np.random.default_rng(1)
    s = np.maximum(np.rint(model.rvs(size=(200000, EYES), random_state=rng)), HDR)
    n = -(-s // PAYLOAD)  # MSDUs per eye buffer
    n1, n2 = n[:, 0], n[:, 1]
    # within a TXOP every MSDU after the first saves AIFS + mean backoff and
    # costs one SIFS instead
    save = SIFS + AIFSN["AC_VI"] * SLOT + CWMIN["AC_VI"] / 2 * SLOT - SIFS
    # frame delay: eye buffer 1 completes after n1 MSDUs, eye buffer 2 after n1 + n2
    frame_save = save * np.mean(((n1 - 1) + (n1 + n2 - 1)) / 2)
    # packet delay: the j-th MSDU of the pair (j = 0, 1, ...) saves j times
    N = n1 + n2
    pkt_save = save * np.sum(N * (N - 1) / 2) / np.sum(N)
    a0, a1 = runs(rows, "xr-alone", "AC_VI"), runs(rows, "xr-alone-txop", "AC_VI")

    def diff(key):
        vals = [(x[key] - y[key]) * 1e3 for x, y in zip(a0, a1)]
        mm, _, hh = mean_ci(vals)
        return mm, hh
    L += ["## V5 XR on AC_VI alone: what the TXOP saves", "",
          f"One station, AC_VI carries one XR stream of {load:g} Mb/s (mean eye buffer "
          f"{m:.0f} byte, {np.mean(n):.2f} MSDUs per eye buffer), nothing else is sent. Both eye "
          "buffers of a frame arrive together. With TXOP limit 0 every MSDU contends: AIFS and a "
          "backoff (mean 3.5 slots) before each. With the default limit of 4.096 ms the whole "
          "pair fits into one TXOP, and every MSDU after the first follows after a SIFS: it saves "
          f"AIFS + 3.5 σ − SIFS = {save:.1f} µs per position in the pair. Eye buffer 1 completes "
          "after n1 MSDUs, eye buffer 2 after n1 + n2.", "",
          "| Metric [µs] | TXOP 0 | TXOP default | Difference (paired) | Hand calculation of the difference |",
          "| :--- | ---: | ---: | ---: | ---: |",
          f"| Mean packet delay | {f(ci(a0, 'mean_delay_ms', 1e3), 1)} | {f(ci(a1, 'mean_delay_ms', 1e3), 1)} | "
          f"{f(diff('mean_delay_ms'), 1)} | {pkt_save:.1f} |",
          f"| Mean frame (eye buffer) delay | {f(ci(a0, 'mean_frame_delay_ms', 1e3), 1)} | "
          f"{f(ci(a1, 'mean_frame_delay_ms', 1e3), 1)} | {f(diff('mean_frame_delay_ms'), 1)} | {frame_save:.1f} |",
          "",
          "With a single stream there is no other traffic: the first MSDU of a pair gets "
          "immediate access in both cases (V1), so it cancels in the difference.", ""]

    write_md(os.path.join(args.results, "validate.md"), "Validation of the modification", L)


if __name__ == "__main__":
    main()