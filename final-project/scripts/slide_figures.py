"""Figures and numbers of the final presentation (slides/figures/).

Claim: under TXOP 0 below saturation (pose off), XR traffic on AC_VI instead of
Poisson traffic at the same mean load doubles the 99 % packet delay of AC_VI,
because the MSDUs of an eye buffer queue behind each other.

Inputs
  results/factorial/raw/*.csv          100 runs per point (run.sh factorial)
  results/example/{poisson,xr}-0-0.pcap AP traces, 3 Mb/s, run 1 (run.sh example)
  ../A4-baseline/reference/mangold_fig8.csv  digitised Fig. 8 of [P1]

Outputs (slides/figures/)
  s3_model.png          slide 3: topology and the arrivals of one AC_VI stream
  s4_baseline.png       slide 4: the baseline cell, same axes and scale as Fig. 8
  s4_baseline_overlay.png       the same with the digitised paper curves (backup)
  s3_traffic.png        arrivals of one AC_VI stream, Poisson and XR (wide version)
  s5_example.png        slide 5: one eye buffer pair on the channel, from the trace
  s6_p99.png            slide 6: AC_VI 99 % packet delay against load (the claim)
  s6plus_frames.png     slide 6+: eye buffers within 10 ms against load
  s7_split.png          slide 7: mean delay = access delay + waiting in the queue
  b_trace_position.png  backup B5: waiting time by position in the burst (trace)
  b5_traffic.png        backup B5: eye buffer size and jitter against the model
  b_sensitivity.png     backup: 99 % delay difference XR - Poisson, all 4 cells
  b_throughput.png      backup: throughput per AC, Poisson and XR (Fig. 8 axes)
  numbers.md            every number on the slides and where it comes from

Every figure is drawn at the size of its place on the slide (SIZE), so its
text is 24 pt on the slide: insert it at 100 %, do not scale it.

Spread: every point is the mean over the 100 runs; the bars show the 5 to 95 %
range of the per run values (the run to run spread, not the much narrower 95 %
CI of the mean, which is in results/factorial/factorial.md).

  python scripts/slide_figures.py
"""
import argparse
import math
import os
import struct
from collections import defaultdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from fplib import (ACS, COLOR, GRID, INK, MARKER, MUTED, RESULTS, index, mean_ci,  # noqa: E402
                   paired_diff, read_raw, style_axes)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "slides", "figures")
REF = os.path.join(HERE, "..", "..", "A4-baseline", "reference", "mangold_fig8.csv")

FONT = 24  # every text on the slides is 24 pt or larger (rules of the course)
SIZE = {  # width, height in inches = the place on the slide (template boxes)
    "s3_model.png": (5.2, 3.4), "s3_traffic.png": (12.0, 3.6),
    "s4_baseline.png": (5.9, 3.1), "s4_baseline_overlay.png": (5.9, 3.1),
    "s5_example.png": (6.9, 2.3), "s6_p99.png": (8.4, 4.9), "s6plus_frames.png": (8.4, 4.9),
    "s7_split.png": (8.4, 4.9), "b_trace_position.png": (5.9, 4.4), "b5_traffic.png": (5.9, 4.4),
    "b_sensitivity.png": (8.4, 4.9), "b_throughput.png": (8.4, 4.9)}
plt.rcParams.update({"font.size": FONT, "axes.labelsize": FONT, "xtick.labelsize": FONT,
                     "ytick.labelsize": FONT, "legend.fontsize": FONT,
                     "axes.edgecolor": MUTED, "xtick.color": INK, "ytick.color": INK,
                     "axes.labelcolor": INK, "savefig.dpi": 200})

BASE = ("poisson", 0, "0")      # A4 baseline: Poisson, pose off, TXOP 0
CHANGE = ("xr", 0, "0")         # the change: XR on AC_VI, nothing else
STYLE = {"poisson": dict(color="#257de0", marker="o", ls="-", label="Poisson (baseline)"),
         "xr": dict(color="#f47230", marker="^", ls="--", label="XR (change)")}
LOW = (1.5, 3, 3.6, 4.2, 4.5)   # below saturation: every frame within 10 ms in both models
XT = (1.5, 3, 4.5, 6, 9, 30)
WARMUP_US = 2e6                 # sources start at 1 s, 1 s warm up
SLOT, SIFS = 9, 16
T_ACK = 28                      # ACK (14 byte) at 24 Mb/s [us]
NUMBERS = []                    # (slide, number, meaning, source)


def note(slide, value, meaning, source):
    NUMBERS.append((slide, value, meaning, source))


# ---------------------------------------------------------------- data
def runs_of(idx, cfg, load, ac, metric):
    return np.array([r[metric] for r in idx[(cfg, float(load), ac)].values()], float)


def series(idx, cfg, loads, ac, metric, scale=1.0):
    """mean, 5 % and 95 % of the per run values for every load (the range is
    widened to the mean where a skewed distribution puts the mean outside)"""
    m, lo, hi = [], [], []
    for x in loads:
        v = runs_of(idx, cfg, x, ac, metric) * scale
        m.append(v.mean())
        lo.append(min(np.percentile(v, 5), v.mean()))
        hi.append(max(np.percentile(v, 95), v.mean()))
    return np.array(m), np.array(lo), np.array(hi)


def airtime_us(mpdu_bytes):
    """802.11a at 24 Mb/s: 20 us preamble and SIGNAL, 96 bit per 4 us symbol
    (16 bit SERVICE, 6 tail bits); mpdu_bytes includes the FCS"""
    return 20 + 4 * math.ceil((16 + 6 + 8 * mpdu_bytes) / 96)


def pcap_frames(path):
    """Frames of the AP trace (radiotap): data frames sent by the AP (stamped
    at their start) with the XrHeader of their MSDU, and the ACKs it received
    (stamped at their end)."""
    tid_ac = {6: "AC_VO", 7: "AC_VO", 4: "AC_VI", 5: "AC_VI", 0: "AC_BE", 3: "AC_BE",
              1: "AC_BK", 2: "AC_BK"}
    data = open(path, "rb").read()
    off = 24
    while off < len(data):
        sec, usec, incl, _ = struct.unpack("<IIII", data[off:off + 16])
        pkt = data[off + 16:off + 16 + incl]
        off += 16 + incl
        t = sec * 1e6 + usec
        mac = pkt[struct.unpack("<H", pkt[2:4])[0]:]
        typ, sub = (mac[0] >> 2) & 3, (mac[0] >> 4) & 15
        if typ == 2 and sub == 8 and (mac[1] & 3) == 2:
            # QoS data from the AP: 26 byte MAC header, LLC/SNAP 8, IPv4 20, UDP 8
            udp = 26 + 8 + 20
            port = struct.unpack(">H", mac[udp + 2:udp + 4])[0]
            fid, frag, nfrags, gen_ns = struct.unpack(">IHHQ", mac[udp + 8:udp + 24])
            yield dict(kind="data", t=t, end=t + airtime_us(len(mac)), ac=tid_ac[mac[24] & 15],
                       port=port, fid=fid, frag=frag, nfrags=nfrags, gen=gen_ns / 1e3,
                       retry=bool(mac[1] & 8))
        elif (typ, sub) == (1, 13):
            yield dict(kind="ack", t=t - airtime_us(len(mac)), end=t)


# ---------------------------------------------------------------- figures
def figure(name, **kw):
    return plt.subplots(figsize=SIZE[name], layout="constrained", **kw)


def save(fig, name):
    fig.savefig(os.path.join(OUT, name), facecolor="white")
    plt.close(fig)


def label_end(ax, x, y, text, color, dy=0.0):
    ax.annotate(text, (x, y), xytext=(8, dy), textcoords="offset points", va="center",
                color=INK, fontsize=FONT)


def fig_baseline(idx, overlay):
    loads = sorted({k[1] for k in idx if k[0] == BASE})
    fig, ax = figure("s4_baseline_overlay.png" if overlay else "s4_baseline.png")
    style_axes(ax)
    ref = defaultdict(list)
    if overlay:
        import csv
        for r in csv.DictReader(open(REF)):
            ref[r["ac"]].append((float(r["offered_mbps"]), float(r["throughput_mbps"])))
    for ac in ACS:
        m, lo, hi = series(idx, BASE, loads, ac, "throughput_mbps")
        ax.errorbar(loads, m, yerr=[m - lo, hi - m], color=COLOR[ac], marker=MARKER[ac], ms=8,
                    mew=2, lw=2, capsize=0, label=ac)
        if overlay and ref[ac]:
            xs, ys = zip(*ref[ac])
            ax.plot(xs, ys, color=MUTED, marker=MARKER[ac], ms=8, lw=1.2, ls=":", mfc="none")
    ax.set_xlim(-0.5, 31)
    ax.set_ylim(-0.3, 14)
    ax.set_xticks([0, 6, 12, 18, 30])
    ax.set_yticks([0, 4, 8, 12])
    ax.set_xlabel("Offered traffic per AC [Mb/s]")
    ax.set_ylabel("Mb/s")
    for ac, dy in (("AC_VO", -22), ("AC_VI", 18)):
        m = series(idx, BASE, [30], ac, "throughput_mbps")[0][0]
        ax.annotate(ac.replace("AC_", ""), (30, m), xytext=(-8, dy), textcoords="offset points",
                    ha="right", va="center", color=INK)
    ax.annotate("BE, BK", (30, 0), xytext=(-8, 15), textcoords="offset points", ha="right",
                va="center", color=INK)
    if overlay:
        h, = ax.plot([], [], color=MUTED, ls=":", lw=1.2, marker="o", mfc="none")
        ax.legend([h], ["paper [P1]"], loc="upper left", frameon=False, handlelength=1.2)
    save(fig, "s4_baseline_overlay.png" if overlay else "s4_baseline.png")
    if not overlay:
        for ac in ("AC_VO", "AC_VI"):
            m, _, h = mean_ci(list(runs_of(idx, BASE, 30, ac, "throughput_mbps")))
            note("4", f"{m:.2f} Mb/s", f"{ac} throughput at 30 Mb/s, baseline (paper: "
                 f"{'12.8' if ac == 'AC_VO' else '1.3'})", "results/factorial/summary.csv")


def fig_arrivals(pcaps):
    """MSDU arrivals (generation times) of AC_VI stream 0 over 100 ms"""
    fig, axes = figure("s3_traffic.png", nrows=2, ncols=1, sharex=True)
    t0 = WARMUP_US
    for ax, vi in zip(axes, ("poisson", "xr")):
        gens = sorted(f["gen"] for f in pcaps[vi] if f["kind"] == "data" and f["ac"] == "AC_VI"
                      and f["port"] == 5010 and t0 <= f["gen"] < t0 + 100e3)
        stack = defaultdict(int)
        for g in gens:
            x = (g - t0) / 1e3
            stack[x] += 1
            ax.plot(x, stack[x], marker=STYLE[vi]["marker"], color=STYLE[vi]["color"], ms=11)
        ax.set_ylim(0.3, 7.2)
        ax.set_yticks([])
        for s in ("top", "right", "left"):
            ax.spines[s].set_visible(False)
        ax.text(1.0, 1.0, f"{'Poisson' if vi == 'poisson' else 'XR'}: {len(gens)} MSDUs",
                transform=ax.transAxes, ha="right", va="top", color=INK)
        note("3", f"{len(gens)}", f"AC_VI MSDUs of station 0 in 100 ms, {vi}, 3 Mb/s per AC",
             f"results/example/{vi}-0-0.pcap (2.0 to 2.1 s)")
    axes[1].set_xlabel("Time [ms]  (same mean load: 1 Mb/s per stream)")
    axes[1].set_xlim(-2, 102)
    save(fig, "s3_traffic.png")


def burst_instants(frames):
    """{(port, generation time): [MSDUs in send order]} of the XR trace"""
    inst = defaultdict(list)
    for f in frames:
        if f["kind"] == "data" and f["ac"] == "AC_VI" and f["gen"] >= WARMUP_US:
            inst[(f["port"], f["gen"])].append(f)
    for v in inst.values():
        v.sort(key=lambda f: (f["fid"], f["frag"]))
    return inst


def lane(ax, y, frames, g, t_end, own, color):
    """Channel activity (data frames and ACKs) from g to t_end on one lane;
    own: {(frame id, fragment): label} of the MSDUs to highlight"""
    others = 0
    last_own = max((f["t"] for f in frames if f["kind"] == "data" and f["port"] == 5010
                    and (f["fid"], f["frag"]) in own), default=g)
    for f in frames:
        if f["end"] <= g or f["t"] >= t_end:
            continue
        x0, x1 = (f["t"] - g) / 1e3, (f["end"] - g) / 1e3
        mine = f["kind"] == "data" and f["port"] == 5010 and (f["fid"], f["frag"]) in own
        ax.barh(y, x1 - x0, left=x0, height=0.6, color=color if mine else "#c9c8c1",
                edgecolor="white")
        if mine and own[(f["fid"], f["frag"])]:
            narrow = x1 - x0 < 0.1
            ax.text((x0 + x1) / 2, y + (0.55 if narrow else 0), own[(f["fid"], f["frag"])],
                    ha="center", va="center", color=INK if narrow else "white", fontweight="bold")
        if not mine and f["kind"] == "data" and f["t"] < last_own:
            others += 1
    return others


def fig_example(pcaps):
    """The first eye buffer pair of station 0 after the warm up on the channel,
    and the first Poisson packet of station 0 after the warm up (other run)"""
    xr, po = pcaps["xr"], pcaps["poisson"]
    inst = burst_instants(xr)
    key = min(k for k in inst if k[0] == 5010)
    own = inst[key]
    g = key[1]
    t_end = own[-1]["end"] + SIFS + T_ACK
    p = next(f for f in po if f["kind"] == "data" and f["ac"] == "AC_VI" and f["port"] == 5010
             and f["gen"] >= WARMUP_US)
    span = t_end - g
    fig, ax = figure("s5_example.png")
    others = lane(ax, 1, xr, g, g + span + 60, {(f["fid"], f["frag"]): str(k)
                                                  for k, f in enumerate(own, 1)},
                  STYLE["xr"]["color"])
    lane(ax, 0, po, p["gen"], p["gen"] + span + 60, {(p["fid"], p["frag"]): ""},
         STYLE["poisson"]["color"])
    ax.axvline(0, color=INK, lw=2)
    ax.set_yticks([0, 1])
    ax.set_yticklabels(["Poisson", "XR"])
    ax.set_xlim(-0.05, span / 1e3 + 0.05)
    ax.set_ylim(-0.5, 1.9)
    ax.set_xlabel("Time after generation [ms]")
    ax.set_xticks([0, 0.5, 1.0, 1.5])
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.grid(axis="x", color=GRID)
    ax.set_axisbelow(True)
    save(fig, "s5_example.png")
    src = "results/example/xr-0-0.pcap, first eye buffer pair of station 0 after 2 s"
    note("5", f"{len(own)}", "MSDUs of the example eye buffer pair (2 eye buffers)", src)
    for k, f in enumerate(own, 1):
        note("5", f"{(f['t'] - g) / 1e3:.2f} ms", f"example: MSDU {k} starts on the channel", src)
    note("5", f"{others}", "example: data frames of other streams and ACs that start between "
         "the generation and the start of the last MSDU", src)
    note("5", f"{(own[-1]['end'] - g) / 1e3:.2f} ms", "example: last MSDU received (frame delay)",
         src)
    note("5", f"{(p['t'] - p['gen']) / 1e3:.2f} ms", "Poisson: the first AC_VI packet of station 0 "
         "after 2 s starts on the channel", "results/example/poisson-0-0.pcap")


def fig_trace_position(pcaps):
    inst = burst_instants(pcaps["xr"])
    pos = defaultdict(list)
    for v in inst.values():
        for k, f in enumerate(v, 1):
            pos[k].append((f["t"] - f["gen"]) / 1e3)
    pw = [(f["t"] - f["gen"]) / 1e3 for f in pcaps["poisson"] if f["kind"] == "data"
          and f["ac"] == "AC_VI" and f["gen"] >= WARMUP_US]
    ks = sorted(k for k in pos if len(pos[k]) >= 10)
    fig, ax = figure("b_trace_position.png")
    style_axes(ax)
    ax.plot(ks, [np.mean(pos[k]) for k in ks], color=STYLE["xr"]["color"],
            marker=STYLE["xr"]["marker"], ms=12, lw=2.5)
    ax.axhline(np.mean(pw), color=STYLE["poisson"]["color"], lw=2.5)
    ax.text(ks[-1], np.mean(pw) + 0.12, "Poisson", ha="right", color=INK)
    ax.text(ks[0], np.mean(pos[ks[0]]) + 0.35, "XR", ha="left", color=INK)
    ax.set_xticks(ks)
    ax.set_ylim(0, None)
    ax.set_xlabel("Position in the burst")
    ax.set_ylabel("Wait [ms]")
    save(fig, "b_trace_position.png")
    src = "results/example/{xr,poisson}-0-0.pcap, 2.0 to 2.5 s"
    note("B", f"{len(inst)}", "XR frame instants (3 stations) in the trace window", src)
    for k in ks:
        note("B", f"{np.mean(pos[k]):.2f} ms", f"XR: mean wait of the MSDU at position {k} "
             f"({len(pos[k])} MSDUs)", src)
    note("B", f"{np.mean(pw):.2f} ms", f"Poisson: mean wait ({len(pw)} MSDUs)", src)


def fig_load_metric(idx, metric, scale, name, ylabel, logy, slide, unit, fmt, at, labels,
                    callout, shade_y, spread_y):
    """AC_VI metric against the load, baseline and change. labels: {model: (x, y)}
    in data coordinates; callout: (x of the XR point, text, x and y of the text);
    spread_y: height (axes fraction) of the note on the spread, at the right"""
    loads = sorted({k[1] for k in idx if k[0] == BASE})
    fig, ax = figure(name)
    style_axes(ax)
    ax.axvspan(1.3, 4.9, color="#f3f2ec", zorder=0)
    ax.text(2.55, shade_y, "below saturation", transform=ax.get_xaxis_transform(), ha="center",
            va="top" if shade_y > 0.5 else "bottom", color=MUTED)
    for cfg in (BASE, CHANGE):
        st = STYLE[cfg[0]]
        m, lo, hi = series(idx, cfg, loads, "AC_VI", metric, scale)
        ax.errorbar(loads, m, yerr=[m - lo, hi - m], color=st["color"], marker=st["marker"],
                    ls=st["ls"], ms=11, lw=2.5, capsize=4, mew=2)
        for x in at:
            v = runs_of(idx, cfg, x, "AC_VI", metric) * scale
            mm, _, hh = mean_ci(list(v))
            note(slide, f"{mm:{fmt}} {unit}", f"{ylabel.split(' [')[0]} at {x:g} Mb/s, "
                 f"{st['label']} (95 % CI ± {hh:{fmt}}, runs 5 to 95 %: {np.percentile(v, 5):{fmt}} "
                 f"to {np.percentile(v, 95):{fmt}})", "results/factorial/summary.csv")
    ax.set_xscale("log")
    ax.set_xticks(XT)
    ax.set_xticklabels([f"{x:g}" for x in XT])
    ax.minorticks_off()
    if logy:
        ax.set_yscale("log")
        ticks = [1, 2, 5, 10, 20, 50, 100, 500]
        ax.set_yticks(ticks)
        ax.set_yticklabels([f"{t:g}" for t in ticks])
        ax.minorticks_off()
        ax.set_ylim(0.7, 800)
    else:
        ax.set_ylim(-3, 105)
    for vi, (x, y) in labels.items():  # direct labels instead of a legend
        ax.text(x, y, "Poisson" if vi == "poisson" else "XR", color=INK, ha="left", va="center")
    x, text, xt, yt = callout
    y = runs_of(idx, CHANGE, x, "AC_VI", metric).mean() * scale
    ax.annotate(text, (x, y), xytext=(xt, yt), textcoords="data", color=INK, ha="center",
                va="center", fontweight="bold",
                arrowprops=dict(arrowstyle="-", color=MUTED, lw=1.5, shrinkA=14, shrinkB=8))
    ax.text(0.98, spread_y, "mean of 100 runs\nbars: 5 to 95 %", transform=ax.transAxes,
            ha="right", va="center", color=MUTED, linespacing=1.2)
    ax.set_xlabel("Offered traffic per AC [Mb/s]")
    ax.set_ylabel(ylabel)
    save(fig, name)


def fig_split(idx):
    loads = (1.5, 3, 4.5)
    fig, ax = figure("s7_split.png")
    style_axes(ax)
    w = 0.36
    for i, x in enumerate(loads):
        for j, cfg in enumerate((BASE, CHANGE)):
            st = STYLE[cfg[0]]
            # packet delay: generation to the end of the data frame at the sink;
            # access delay: head of the queue to the received ACK, which comes
            # SIFS + ACK after the data frame. Waiting in the queue is the rest.
            d = runs_of(idx, cfg, x, "AC_VI", "mean_delay_ms").mean() + (SIFS + T_ACK) / 1e3
            a = runs_of(idx, cfg, x, "AC_VI", "mean_access_ms").mean()
            pos = i + (j - 0.5) * (w + 0.04)
            ax.bar(pos, a, w, color=st["color"], edgecolor="white")
            ax.bar(pos, d - a, w, bottom=a, color=st["color"], alpha=0.35, edgecolor="white",
                   hatch="//")
            name = "Poisson" if j == 0 else "XR"
            note("7", f"{a:.2f} ms", f"AC_VI mean access delay at {x:g} Mb/s, {name}",
                 "results/factorial/summary.csv (mean_access_ms)")
            note("7", f"{d - a:.2f} ms", f"AC_VI waiting in the queue at {x:g} Mb/s, {name}: "
                 "mean packet delay + SIFS + ACK (0.044 ms) − mean access delay",
                 "results/factorial/summary.csv (mean_delay_ms, mean_access_ms)")
    ax.set_xticks(range(len(loads)))
    ax.set_xticklabels([f"{x:g} Mb/s" for x in loads])
    ax.set_ylabel("AC_VI mean delay [ms]")
    ax.set_ylim(0, 4.6)
    from matplotlib.patches import Patch
    ax.legend([Patch(color=STYLE["poisson"]["color"]), Patch(color=STYLE["xr"]["color"]),
               Patch(color=MUTED), Patch(facecolor=MUTED, alpha=0.35, hatch="//", edgecolor="white")],
              ["Poisson", "XR", "access", "queue"], loc="upper left", ncols=2, frameon=False,
              columnspacing=1.0, handletextpad=0.4)
    save(fig, "s7_split.png")


def fig_sensitivity(idx):
    fig, ax = figure("b_sensitivity.png")
    style_axes(ax)
    ax.axhspan(-1, 1, color="#f3f2ec", zorder=0)
    ax.text(1.55, -0.6, "negligible (±1 ms)", color=MUTED, va="center")
    cells = [(0, "0", "-", "o", "pose off, TXOP 0"), (1, "0", "-", "s", "pose on, TXOP 0"),
             (0, "default", ":", "o", "pose off, TXOP default"),
             (1, "default", ":", "s", "pose on, TXOP default")]
    for pose, txop, ls, mk, lab in cells:
        ms, hs = zip(*[paired_diff(idx, ("xr", pose, txop), ("poisson", pose, txop), x, "AC_VI",
                                   "p99_delay_ms") for x in LOW])
        ax.errorbar(LOW, ms, yerr=hs, ls=ls, marker=mk, ms=11, lw=2.5, capsize=4, mew=2,
                    color=INK if txop == "0" else MUTED, mfc="white" if pose else None)
        for x, m, h in zip(LOW, ms, hs):
            note("B", f"{m:+.2f} ± {h:.2f} ms", f"AC_VI 99 % delay XR - Poisson at {x:g} Mb/s, "
                 f"{lab} (paired, 95 % CI)", "results/factorial/factorial.md (paired by run)")
    ax.set_xticks(LOW)
    ax.set_xticklabels([f"{x:g}" for x in LOW])
    ax.set_ylim(-1.3, 4.6)
    ax.text(2.05, 2.65, "TXOP 0", color=INK, ha="center")
    ax.text(3.15, 1.75, "TXOP default", color=MUTED, ha="center")
    ax.plot([], [], ls="none", marker="o", ms=11, color=INK, label="pose off")
    ax.plot([], [], ls="none", marker="s", ms=11, color=INK, mfc="white", mew=2, label="pose on")
    ax.legend(loc="lower right", frameon=False, handletextpad=0.2)
    ax.set_xlabel("Offered traffic per AC [Mb/s]")
    ax.set_ylabel("XR − Poisson [ms]")
    ax.set_title("AC_VI 99 % delay", loc="left", color=INK, fontsize=FONT)
    save(fig, "b_sensitivity.png")


def fig_throughput(idx):
    loads = sorted({k[1] for k in idx if k[0] == BASE})
    fig, ax = figure("b_throughput.png")
    style_axes(ax)
    for ac in ACS:
        for cfg in (BASE, CHANGE):
            m = series(idx, cfg, loads, ac, "throughput_mbps")[0]
            ax.plot(loads, m, color=COLOR[ac], marker=MARKER[ac], ms=9, mew=2, lw=2.5,
                    ls=STYLE[cfg[0]]["ls"], mfc="white" if cfg == CHANGE else None)
    ax.set_xlim(-0.5, 31)
    ax.set_ylim(-0.3, 14)
    ax.set_xticks([0, 3, 6, 9, 12, 15, 18, 30])
    ax.set_yticks([0, 2, 4, 6, 8, 10, 12, 14])
    ax.set_xlabel("Offered traffic per AC [Mb/s]")
    ax.set_ylabel("Throughput per AC [Mb/s]")
    for ac, dy in (("AC_VO", -22), ("AC_VI", 18)):
        m = series(idx, BASE, [30], ac, "throughput_mbps")[0][0]
        ax.annotate(ac.replace("AC_", ""), (30, m), xytext=(-8, dy), textcoords="offset points",
                    ha="right", va="center", color=INK)
    ax.annotate("BE, BK", (30, 0), xytext=(-8, 15), textcoords="offset points", ha="right",
                va="center", color=INK)
    ax.plot([], [], color=INK, lw=2.5, label="Poisson")
    ax.plot([], [], color=INK, lw=2.5, ls="--", label="XR")
    ax.legend(loc="center right", bbox_to_anchor=(1.0, 0.5), frameon=False)
    save(fig, "b_throughput.png")


def fig_model(pcaps):
    """Slide 3: topology (1 AP, 3 stations) and 50 ms of arrivals of one AC_VI
    stream, Poisson and XR, from the example traces"""
    fig = plt.figure(figsize=SIZE["s3_model.png"], layout="constrained")
    top, bot = fig.subfigures(2, 1, height_ratios=[1, 1.7])
    ax = top.subplots()
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 2)
    ax.set_aspect("equal", adjustable="datalim")
    ax.axis("off")
    ax.add_patch(plt.Circle((1.4, 1.0), 0.55, color=INK))
    ax.text(1.4, 1.0, "AP", color="white", ha="center", va="center", fontweight="bold")
    for k, y in enumerate((1.75, 1.0, 0.25)):
        ax.annotate("", (7.3, y), (2.05, 1.0), arrowprops=dict(arrowstyle="-|>", color=MUTED,
                                                                lw=2, mutation_scale=22))
        ax.add_patch(plt.Circle((7.75, y), 0.32, color=MUTED))
    ax.text(8.3, 1.0, "3 STA", color=INK, va="center")
    axes = bot.subplots(2, 1, sharex=True)
    t0 = WARMUP_US
    for a, vi in zip(axes, ("poisson", "xr")):
        gens = sorted(f["gen"] for f in pcaps[vi] if f["kind"] == "data" and f["ac"] == "AC_VI"
                      and f["port"] == 5010 and t0 <= f["gen"] < t0 + 50e3)
        stack = defaultdict(int)
        for g in gens:
            x = (g - t0) / 1e3
            stack[x] += 1
            a.plot(x, stack[x], marker=STYLE[vi]["marker"], color=STYLE[vi]["color"], ms=9)
        a.set_ylim(0.3, 6.5)
        a.set_yticks([])
        a.set_ylabel("Poisson" if vi == "poisson" else "XR", rotation=0, ha="right", va="center")
        for sp in ("top", "right", "left"):
            a.spines[sp].set_visible(False)
    axes[1].set_xlim(-1, 51)
    axes[1].set_xticks([0, 25, 50])
    axes[1].set_xlabel("Time [ms]")
    save(fig, "s3_model.png")


def fig_traffic_check(results):
    """Backup B5: eye buffer size at 6 Mb/s and jitter against the model"""
    import verify_xr
    r = verify_xr.analyse(os.path.join(results, "traffic", "raw", "xr_load_6.arrivals"), 6.0)
    fig, (a1, a2) = figure("b5_traffic.png", nrows=2, ncols=1)
    bins = np.linspace(0.6, 1.4, 41)
    a1.hist(r["sizes"] / r["m"], bins=bins, density=True, color=STYLE["xr"]["color"], alpha=0.55)
    a1.hist(r["sent"] / r["m"], bins=bins, density=True, histtype="step", color=INK, lw=1.5)
    a1.set_xlabel("Eye buffer size / mean")
    a1.text(0.02, 0.95, f"KS p = {r['ks'].pvalue:.2f}", transform=a1.transAxes, va="top", color=INK)
    xs = np.linspace(-4.5, 4.5, 300)
    a2.hist(r["jit"], bins=18, range=(-4.5, 4.5), density=True, color=STYLE["poisson"]["color"],
            alpha=0.55)
    a2.plot(xs, r["jmodel"].pdf(xs), color=INK, lw=1.5)
    a2.set_xlabel("Jitter [ms]")
    a2.text(0.02, 0.95, f"KS p = {r['ks_j'].pvalue:.2f}", transform=a2.transAxes, va="top",
            color=INK)
    for a in (a1, a2):
        style_axes(a)
        a.set_yticks([])
    save(fig, "b5_traffic.png")
    note("B", f"{r['ks'].pvalue:.2f}", "KS p value, eye buffer size at 6 Mb/s against the model "
         f"({r['n_units']} eye buffers)", "results/traffic/raw/xr_load_6.arrivals")
    note("B", f"{r['ks_j'].pvalue:.2f}", "KS p value, jitter against the model",
         "results/traffic/raw/xr_load_6.arrivals")


def write_numbers():
    lines = ["# Numbers of the slides and where they come from", "",
             "Written by `scripts/slide_figures.py`. Factorial values: mean over the 100 runs "
             "(seed 1, runs 1 to 100), TXOP 0, pose off unless stated. For the trace test: open "
             "the source and find the value.", "",
             "| Slide | Value | Meaning | Source |", "| :--- | ---: | :--- | :--- |"]
    lines += [f"| {s} | {v} | {m} | {src} |" for s, v, m, src in NUMBERS]
    with open(os.path.join(OUT, "numbers.md"), "w") as fh:
        fh.write("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--results", default=RESULTS)
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    idx = index(read_raw(os.path.join(a.results, "factorial")))
    pcaps = {vi: list(pcap_frames(os.path.join(a.results, "example", f"{vi}-0-0.pcap")))
             for vi in ("poisson", "xr")}
    for vi, fr in pcaps.items():
        if any(f.get("retry") for f in fr):
            print(f"note: retransmissions in the {vi} trace")
    fig_baseline(idx, overlay=False)
    fig_baseline(idx, overlay=True)
    fig_arrivals(pcaps)
    fig_model(pcaps)
    fig_example(pcaps)
    fig_load_metric(idx, "p99_delay_ms", 1.0, "s6_p99.png", "AC_VI 99 % delay [ms]", True, "6",
                    "ms", ".2f", (1.5, 3, 4.5), labels={"xr": (1.42, 3.1), "poisson": (2.1, 1.0)},
                    callout=(3, "2.2 → 4.8 ms", 2.4, 25), shade_y=0.97, spread_y=0.2)
    fig_load_metric(idx, "frames_in_10ms", 100.0, "s6plus_frames.png",
                    "Frames within 10 ms [%]", False, "6+", "%", ".1f", (4.5, 6),
                    labels={"poisson": (6.5, 76), "xr": (7.0, 38)},
                    callout=(6, "74 → 33 %", 2.6, 45), shade_y=0.03, spread_y=0.55)
    fig_split(idx)
    fig_trace_position(pcaps)
    fig_sensitivity(idx)
    fig_throughput(idx)
    fig_traffic_check(a.results)
    write_numbers()
    print(f"wrote {len(os.listdir(OUT))} files to {os.path.normpath(OUT)}")


if __name__ == "__main__":
    main()
