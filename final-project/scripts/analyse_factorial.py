"""Main results of the final project: the full factorial
AC_VI model {poisson, xr} x uplink pose {off, on} x TXOP limit {0, default}
on the 12 load points of Fig. 8 (scripts/run.sh factorial).

Writes to <results>:
  summary.csv            mean and 95 % CI of every metric, per configuration, load, row
  factorial.md           all tables (hypotheses H1 to H4, factor effects, checks);
                         differences classified against equivalence margins
                         (relevant / negligible / undecided), with a sensitivity
                         table at 0.5, 1 and 2 times the margins
  fig8_cells.png         throughput per AC, Poisson against XR, 2 x 2 grid (pose x TXOP)
  vi.png, vo.png         delay metrics of AC_VI and AC_VO, one column per TXOP level,
                         Poisson / XR (colour) x pose off / on (line style) in every panel
  pose.png               uplink pose stream (pose on), one column per TXOP level
  ccdf_load_<x>.png      delay CCDFs at the loads with delay histograms

A "cell" is one combination of the two factors that are not the traffic
model (pose, TXOP). Inside a cell the only difference is the AC_VI arrival
process, which is the comparison of the hypotheses.

  python scripts/analyse_factorial.py [--results results/factorial]
"""
import argparse
import csv
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from fplib import (ACS, BASELINE, COLOR, FACTORS, INK, MARKER, MUTED, NUMERIC, RESULTS,  # noqa: E402
                   ROWS, config_name, configs, fmt, index, loads, mean_ci, paired_diff,
                   read_delay, read_raw, stat, style_axes, write_md, ccdf)

CELLS = [(0, "0"), (0, "default"), (1, "0"), (1, "default")]
CELL_TITLE = {c: f"pose {'on' if c[0] else 'off'}, TXOP {c[1]}" for c in CELLS}
# traffic model: categorical slots 1 and 2 of the validated palette, with
# line style and marker as secondary encoding
VI_STYLE = {"poisson": dict(color="#257de0", ls="-", marker="o", label="Poisson"),
            "xr": dict(color="#f47230", ls="--", marker="^", label="XR (TR 26.926)")}
DERIVED = ("frame_loss", "pkt_loss", "frames_in_10ms", "frames_in_15ms", "frames_in_30ms",
           "timeouts_per_mpdu")
EFFECT_LOADS = (3.0, 6.0, 9.0, 30.0)
OVERLOAD = (9.0, 12.0, 15.0, 18.0, 30.0)
XTICKS = (1.5, 3, 4.5, 6, 9, 12, 18, 30)

# Equivalence margins: the smallest difference that counts as relevant, fixed
# per metric before reading the tables. Delays: 10 % of the 10 ms budget of the
# XR frames [R1] and of the pose uplink (TR 26.926 cl. 5.9.2). Throughput: 1 % of
# the about 13.5 Mb/s the channel delivers. Shares (frames within 10 ms, loss,
# ACK timeouts per MPDU): 1 percentage point.
MARGIN_DELAY, MARGIN_TPUT, MARGIN_SHARE = 1.0, 0.135, 0.01
SENSITIVITY = (0.5, 1.0, 2.0)  # factors on the margins for the sensitivity table
COUNTS = {}  # (table, factor) -> {class: count}, filled by mark()


def margin(metric):
    if metric == "throughput_mbps":
        return MARGIN_TPUT
    if metric.endswith("_ms"):
        return MARGIN_DELAY
    return MARGIN_SHARE


def classify(m, h, delta):
    """relevant: the 95 % CI lies entirely outside ±delta; negligible: entirely
    inside (equivalence, TOST); undecided: it overlaps a margin."""
    if math.isnan(m) or math.isnan(h):
        return "undecided"
    if abs(m) - h > delta:
        return "relevant"
    if abs(m) + h < delta:
        return "negligible"
    return "undecided"


def mark(s, m, h, metric, table):
    """Format a difference by its class at the margin, count the classes at the
    sensitivity factors: **relevant**, negligible, *undecided*."""
    for f in SENSITIVITY:
        c = COUNTS.setdefault((table, f), {"relevant": 0, "negligible": 0, "undecided": 0})
        c[classify(m, h, f * margin(metric))] += 1
    cls = classify(m, h, margin(metric))
    return {"relevant": f"**{s}**", "negligible": s, "undecided": f"*{s}*"}[cls]


LEGEND = ("95 % CI. Each difference is classified against an equivalence margin δ "
          f"(delays {MARGIN_DELAY:g} ms, throughput {MARGIN_TPUT:g} Mb/s, shares, loss and "
          f"timeouts per MPDU {MARGIN_SHARE:g}): **bold** relevant (the interval lies entirely "
          "outside ±δ), plain negligible (entirely inside ±δ), *italic* undecided (it overlaps "
          "±δ). See the section \"Margins\" at the end.")


# ---------------------------------------------------------------- tables

def summary_csv(idx, rows, path):
    keys = [k for k in NUMERIC if k not in ("load_mbps", "queue_pkts")] + list(DERIVED)
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["vi_model", "uplink_pose", "txop", "load_mbps", "ac", "runs"] +
                   [x for k in keys for x in (k, k + "_ci95")])
        for cfg in configs(rows):
            for load in loads(rows):
                for ac in ROWS:
                    runs = idx.get((cfg, load, ac))
                    if not runs:
                        continue
                    vals = []
                    for k in keys:
                        m, h = stat(idx, cfg, load, ac, k)
                        vals += [f"{m:.6g}", f"{h:.3g}"]
                    w.writerow([*cfg, load, ac, len(runs)] + vals)
    print(f"wrote {os.path.relpath(path)}")


def cell_cfg(vi, cell):
    return (vi, cell[0], cell[1])


def table_h1(idx, rows):
    """Throughput difference XR minus Poisson per AC, per cell (paired)"""
    out = ["## H1 Throughput: XR minus Poisson [Mb/s]", "",
           "Paired by run number. " + LEGEND, ""]
    for cell in CELLS:
        out += [f"### {CELL_TITLE[cell]}", "",
                "| Load per AC | " + " | ".join(ACS) + " | Total |",
                "| ---: |" + " ---: |" * (len(ACS) + 1)]
        for load in loads(rows):
            cells = []
            tot = 0.0
            for ac in ACS:
                m, h = paired_diff(idx, cell_cfg("xr", cell), cell_cfg("poisson", cell), load, ac,
                                   "throughput_mbps")
                tot += 0 if math.isnan(m) else m
                cells.append(mark(fmt(m, h), m, h, "throughput_mbps", "H1"))
            out.append(f"| {load:g} | " + " | ".join(cells) + f" | {tot:+.3f} |")
        out.append("")
    return out


def table_vi(idx, rows):
    """AC_VI delay and frame metrics, Poisson and XR per cell"""
    out = ["## H2 AC_VI delay and frames", "",
           "Mean ± 95 % CI over the runs. A frame is an eye buffer for XR and a packet for "
           "Poisson. In 10 ms: share of the frames generated in the window that arrive "
           "complete within 10 ms (TR 38.838 delay budget of the XR video stream).", ""]
    metrics = [("mean_delay_ms", "Mean packet delay [ms]", 3),
               ("p99_delay_ms", "99 % packet delay [ms]", 2),
               ("mean_frame_delay_ms", "Mean frame delay [ms]", 3),
               ("frames_in_10ms", "Frames in 10 ms", 3),
               ("mean_access_ms", "Mean access delay [ms]", 3),
               ("std_access_ms", "Access jitter [ms]", 3)]
    for cell in CELLS:
        out += [f"### {CELL_TITLE[cell]}", "",
                "| Load | Model | " + " | ".join(t for _, t, _ in metrics) + " |",
                "| ---: | :--- |" + " ---: |" * len(metrics)]
        for load in loads(rows):
            for vi in ("poisson", "xr"):
                vals = [fmt(*stat(idx, cell_cfg(vi, cell), load, "AC_VI", k), d) for k, _, d in metrics]
                out.append(f"| {load:g} | {vi} | " + " | ".join(vals) + " |")
        out.append("")
    return out


def table_vo_pose(idx, rows):
    out = ["## H3 AC_VO and the uplink pose stream", "",
           "Difference XR minus Poisson, paired by run number. " + LEGEND, ""]
    metrics = [("AC_VO", "mean_delay_ms", "AC_VO mean delay [ms]"),
               ("AC_VO", "p99_delay_ms", "AC_VO 99 % delay [ms]"),
               ("UL_POSE", "mean_delay_ms", "Pose mean delay [ms]"),
               ("UL_POSE", "p99_delay_ms", "Pose 99 % delay [ms]"),
               ("UL_POSE", "timeouts_per_mpdu", "Pose ACK timeouts per MPDU"),
               ("UL_POSE", "pkt_loss", "Pose loss")]
    for cell in CELLS:
        ms = [m for m in metrics if cell[0] or m[0] != "UL_POSE"]
        out += [f"### {CELL_TITLE[cell]}", "",
                "| Load | " + " | ".join(t for _, _, t in ms) + " |",
                "| ---: |" + " ---: |" * len(ms)]
        for load in loads(rows):
            vals = []
            for ac, k, _ in ms:
                m, h = paired_diff(idx, cell_cfg("xr", cell), cell_cfg("poisson", cell), load, ac, k)
                vals.append(mark(fmt(m, h, 4 if k == "pkt_loss" else 3), m, h, k, "H3"))
            out.append(f"| {load:g} | " + " | ".join(vals) + " |")
        out.append("")
    out += ["### Absolute values of the pose stream", "",
            "| Load | Configuration | Mean delay [ms] | 99 % delay [ms] | Access delay [ms] | "
            "ACK timeouts per MPDU | Loss |", "| ---: | :--- | ---: | ---: | ---: | ---: | ---: |"]
    for load in loads(rows):
        for cfg in [c for c in FACTORS if c[1] == 1]:
            out.append(f"| {load:g} | {config_name(cfg)} | " + " | ".join(
                fmt(*stat(idx, cfg, load, "UL_POSE", k), d) for k, d in
                (("mean_delay_ms", 3), ("p99_delay_ms", 2), ("mean_access_ms", 3),
                 ("timeouts_per_mpdu", 3), ("pkt_loss", 4))) + " |")
    out.append("")
    return out


def table_h4(idx, rows):
    out = ["## H4 Frame loss against packet loss of AC_VI in overload", "",
           "Loss = 1 − delivered / generated, for the packets and the complete frames generated "
           "inside the window, delivered until the end of the drain phase.", "",
           "| Load | Configuration | Packet loss | Frame loss |", "| ---: | :--- | ---: | ---: |"]
    for load in [x for x in loads(rows) if x in OVERLOAD]:
        for cfg in configs(rows):
            out.append(f"| {load:g} | {config_name(cfg)} | "
                       f"{fmt(*stat(idx, cfg, load, 'AC_VI', 'pkt_loss'))} | "
                       f"{fmt(*stat(idx, cfg, load, 'AC_VI', 'frame_loss'))} |")
    out.append("")
    return out


def effects(idx, load, ac, metric):
    """Main effects and two-way interactions of the 2^3 design, paired by run.
    Main effect of a factor: mean over the other two factors of (high - low).
    Interaction A x B: mean over the third factor of the difference of the
    A effect between the two levels of B."""
    lv = {"vi": ("poisson", "xr"), "pose": (0, 1), "txop": ("0", "default")}
    order = ("vi", "pose", "txop")
    cells = {}
    for cfg in FACTORS:
        cells[cfg] = idx.get((cfg, load, ac), {})
    runs = set.intersection(*[set(v) for v in cells.values()]) if all(cells.values()) else set()
    if ac == "UL_POSE":  # only defined with pose on
        return {}
    res = {}
    for i, a in enumerate(order):
        vals = []
        for run in sorted(runs):
            def y(levels):
                return cells[tuple(levels)][run][metric]
            d = []
            for cfg in FACTORS:
                if cfg[i] == lv[a][0]:
                    hi = list(cfg)
                    hi[i] = lv[a][1]
                    d.append(y(hi) - y(cfg))
            vals.append(sum(d) / len(d))
        if vals and not any(math.isnan(v) for v in vals):
            res[a] = mean_ci(vals)
    for i, a in enumerate(order):
        for j, b in enumerate(order):
            if j <= i:
                continue
            vals = []
            for run in sorted(runs):
                d = []
                for cfg in FACTORS:
                    if cfg[i] == lv[a][0] and cfg[j] == lv[b][0]:
                        def lv_(ia, ib):
                            c = list(cfg)
                            c[i] = lv[a][ia]
                            c[j] = lv[b][ib]
                            return cells[tuple(c)][run][metric]
                        d.append((lv_(1, 1) - lv_(0, 1)) - (lv_(1, 0) - lv_(0, 0)))
                vals.append(sum(d) / len(d))
            if vals and not any(math.isnan(v) for v in vals):
                res[f"{a} x {b}"] = mean_ci(vals)
    return res


def table_effects(idx, rows):
    metrics = [("AC_VI", "throughput_mbps", "AC_VI throughput [Mb/s]", 3),
               ("AC_VI", "mean_delay_ms", "AC_VI mean delay [ms]", 3),
               ("AC_VI", "p99_delay_ms", "AC_VI 99 % delay [ms]", 2),
               ("AC_VI", "frames_in_10ms", "AC_VI frames in 10 ms", 3),
               ("AC_VO", "mean_delay_ms", "AC_VO mean delay [ms]", 3),
               ("AC_VO", "p99_delay_ms", "AC_VO 99 % delay [ms]", 2),
               ("AC_BE", "throughput_mbps", "AC_BE throughput [Mb/s]", 3),
               ("AC_BK", "throughput_mbps", "AC_BK throughput [Mb/s]", 3)]
    names = ["vi", "pose", "txop", "vi x pose", "vi x txop", "pose x txop"]
    out = ["## Factor effects", "",
           "2³ design, paired by run. Main effect: change when the factor goes from its first "
           "to its second level (Poisson → XR, pose off → on, TXOP 0 → default), averaged over "
           "the levels of the two other factors. Interaction A x B: how much the effect of A "
           "changes when B goes to its second level. " + LEGEND, ""]
    for load in [x for x in loads(rows) if x in EFFECT_LOADS]:
        out += [f"### {load:g} Mb/s per AC", "",
                "| Metric | " + " | ".join(names) + " |", "| :--- |" + " ---: |" * len(names)]
        for ac, k, title, d in metrics:
            e = effects(idx, load, ac, k)
            if not e:
                continue
            vals = []
            for n in names:
                if n not in e:
                    vals.append("")
                    continue
                m, _, h = e[n]
                vals.append(mark(fmt(m, h, d), m, h, k, "Factor effects"))
            out.append(f"| {title} | " + " | ".join(vals) + " |")
        out.append("")
    return out


def table_margins():
    out = ["## Margins", "",
           "With many runs almost every difference between two configurations excludes zero, "
           "so a test against zero says more about the number of runs than about the network, "
           "and it cannot show that something does not change. The differences are therefore "
           "classified against an equivalence margin δ per metric, fixed before reading the "
           "tables (equivalence test, two one sided tests; with the 95 % instead of the 90 % "
           "interval the test is conservative).", "",
           "| Metric | δ | Reason |", "| :--- | ---: | :--- |",
           f"| Delays (mean, 99 %, all ACs and pose) | {MARGIN_DELAY:g} ms | 10 % of the 10 ms "
           "budget of the XR frames [R1] and of the pose uplink (TR 26.926 cl. 5.9.2) |",
           f"| Throughput | {MARGIN_TPUT:g} Mb/s | 1 % of the about 13.5 Mb/s the channel delivers |",
           f"| Frames within 10 ms, loss, ACK timeouts per MPDU | {MARGIN_SHARE:g} | "
           "1 percentage point |", "",
           "Sensitivity: number of differences per class with the margins scaled by the factor.",
           "", "| Table | Factor | Relevant | Negligible | Undecided |",
           "| :--- | ---: | ---: | ---: | ---: |"]
    for (table, f), c in sorted(COUNTS.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        out.append(f"| {table} | {f:g} δ | {c['relevant']} | {c['negligible']} | {c['undecided']} |")
    out.append("")
    return out


def table_checks(idx, rows):
    out = ["## Checks", "",
           "Offered MSDU load of AC_VI against the target (the load on the x axis), per "
           "source, and the mean MSDU size of the XR source (offered bytes / generated "
           "MSDUs; Poisson: 512 byte). Packet balance (generated = delivered + dropped, up "
           "to the queue content) is asserted for every row when the raw files are read.", "",
           "| Load | Offered Poisson − target [Mb/s] | Offered XR − target [Mb/s] | XR mean MSDU [byte] |",
           "| ---: | ---: | ---: | ---: |"]
    for load in loads(rows):
        dev = {}
        for vi in ("poisson", "xr"):
            vals = [r["offered_mbps"] - load for cfg in FACTORS if cfg[0] == vi
                    for r in idx.get((cfg, load, "AC_VI"), {}).values()]
            m, _, h = mean_ci(vals) if vals else (float("nan"), 0, float("nan"))
            dev[vi] = fmt(m, h)
        # offered [Mb/s] = MSDU bytes * 8 / T, with T the window. T follows
        # from the AC_VO row of the same run, whose MSDUs are all 512 byte.
        msdu_b = []
        for cfg in [c for c in FACTORS if c[0] == "xr"]:
            for run, r in idx.get((cfg, load, "AC_VI"), {}).items():
                vo = idx.get((cfg, load, "AC_VO"), {}).get(run)
                if vo and vo["tx_pkts"] and r["tx_pkts"]:
                    t = vo["tx_pkts"] * 512 * 8 / (vo["offered_mbps"] * 1e6)
                    msdu_b.append(r["offered_mbps"] * 1e6 * t / 8 / r["tx_pkts"])
        mb = sum(msdu_b) / len(msdu_b) if msdu_b else float("nan")
        out.append(f"| {load:g} | {dev['poisson']} | {dev['xr']} | {mb:.0f} |")
    out.append("")
    return out


# ---------------------------------------------------------------- figures

def series(idx, rows, cfg, ac, metric, scale=1.0):
    xs, ys, hs = [], [], []
    for load in loads(rows):
        m, h = stat(idx, cfg, load, ac, metric)
        if not math.isnan(m):
            xs.append(load)
            ys.append(m * scale)
            hs.append(0 if math.isnan(h) else h * scale)
    return xs, ys, hs


TXOPS = ("0", "default")
TXOP_TITLE = {"0": "TXOP limit 0", "default": "TXOP limit default (AC_VO 2.08 ms, AC_VI 4.10 ms)"}
POSE_LS = {0: "-", 1: "--"}
POSE_NAME = {0: "pose off", 1: "pose on"}


def line_style(vi, pose):
    """colour and marker: traffic model; line style and hollow marker: pose on"""
    st = VI_STYLE[vi]
    return dict(color=st["color"], ls=POSE_LS[pose], marker=st["marker"], ms=5, lw=1.8,
                mfc="white" if pose else st["color"], mec=st["color"],
                label=f"{st['label']}, {POSE_NAME[pose]}")


def fig_fig8(idx, rows, path):
    """2 x 2 grid: rows pose off / on, columns TXOP 0 / default"""
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.6), sharex=True, sharey=True)
    for i, pose in enumerate((0, 1)):
        for j, txop in enumerate(TXOPS):
            ax = axes[i][j]
            cell = (pose, txop)
            for ac in ACS:
                for vi in ("poisson", "xr"):
                    xs, ys, hs = series(idx, rows, cell_cfg(vi, cell), ac, "throughput_mbps")
                    ax.errorbar(xs, ys, yerr=hs, color=COLOR[ac], marker=MARKER[ac], ms=5,
                                ls="-" if vi == "poisson" else "--", lw=1.6, capsize=2,
                                mfc="white" if vi == "xr" else COLOR[ac],
                                label=f"{ac}, {VI_STYLE[vi]['label']}")
            if i == 0:
                ax.set_title(TXOP_TITLE[txop], fontsize=10, color=INK)
            if j == 0:
                ax.set_ylabel(f"{POSE_NAME[pose]}\nthroughput per AC [Mb/s]")
            if i == 1:
                ax.set_xlabel("offered traffic per AC [Mb/s]")
            style_axes(ax)
    handles, labels = axes[0][0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=4, frameon=False, fontsize=8)
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    fig.savefig(path, dpi=300)
    plt.close(fig)
    print(f"wrote {os.path.relpath(path)}")


def fig_cells(idx, rows, path, ac, panels, poses=(0, 1)):
    """rows of panels (metric, ylabel, log, scale), one column per TXOP level,
    in every panel the traffic models x pose levels"""
    fig, axes = plt.subplots(len(panels), 2, figsize=(11, 2.9 * len(panels) + 0.6),
                             sharex=True, sharey="row", squeeze=False)
    for i, (metric, ylabel, log, scale) in enumerate(panels):
        for j, txop in enumerate(TXOPS):
            ax = axes[i][j]
            for pose in poses:
                for vi in ("poisson", "xr"):
                    xs, ys, hs = series(idx, rows, cell_cfg(vi, (pose, txop)), ac, metric, scale)
                    if not xs:
                        continue
                    # on a log axis a symmetric interval can reach below zero: the
                    # lower whisker is cut at 10 % of the mean (only with few runs)
                    lo = [min(h, 0.9 * y) for y, h in zip(ys, hs)] if log else hs
                    ax.errorbar(xs, ys, yerr=[lo, hs], capsize=2, **line_style(vi, pose))
            if log:
                ax.set_yscale("log")
            if metric.startswith("frames_in") or metric == "pkt_loss":
                ax.set_ylim(-0.03, 1.03)
            if metric.endswith("delay_ms") and ac in ("AC_VI", "UL_POSE") and "frames" not in metric:
                ax.axhline(10, color=MUTED, lw=1, ls=":")
            ax.set_xscale("log")
            ax.set_xticks(XTICKS)
            ax.set_xticklabels([f"{x:g}" for x in XTICKS])
            ax.minorticks_off() if not log else None
            if i == 0:
                ax.set_title(TXOP_TITLE[txop], fontsize=10, color=INK)
            if j == 0:
                ax.set_ylabel(ylabel, fontsize=9)
            if i == len(panels) - 1:
                ax.set_xlabel("offered traffic per AC [Mb/s]")
            style_axes(ax)
    handles, labels = axes[0][0].get_legend_handles_labels()
    title = ac if ac != "UL_POSE" else "uplink pose stream (AC_VO of the stations)"
    fig.suptitle(title + ("   (dotted: 10 ms)" if ac in ("AC_VI", "UL_POSE") else ""),
                 fontsize=11, color=INK, x=0.01, ha="left")
    fig.legend(handles, labels, loc="upper right", ncol=len(handles), frameon=False, fontsize=8)
    fig.tight_layout(rect=(0, 0, 1, 1 - 0.3 / (2.9 * len(panels) + 0.6)))
    fig.savefig(path, dpi=300)
    plt.close(fig)
    print(f"wrote {os.path.relpath(path)}")


def fig_ccdf(hist, load, path):
    """rows: AC_VI frame, AC_VO packet, pose packet delay; columns: TXOP level;
    log delay axis shared by every panel of a row"""
    panels = [("AC_VI", "frame", "AC_VI frame (eye buffer)"),
              ("AC_VO", "packet", "AC_VO packet"),
              ("UL_POSE", "packet", "pose packet")]
    fig, axes = plt.subplots(len(panels), 2, figsize=(11, 9.2), sharex="row", sharey=True,
                             squeeze=False)
    for i, (ac, kind, title) in enumerate(panels):
        for j, txop in enumerate(TXOPS):
            ax = axes[i][j]
            for pose in (0, 1):
                for vi in ("poisson", "xr"):
                    h = hist.get((cell_cfg(vi, (pose, txop)), load, ac, kind))
                    if not h:
                        continue
                    pts = ccdf(h)
                    st = line_style(vi, pose)
                    ax.step([p[0] for p in pts], [max(p[1], 1e-6) for p in pts], where="post",
                            color=st["color"], ls=st["ls"], lw=1.8, label=st["label"])
            ax.set_xscale("log")
            ax.set_yscale("log")
            ax.set_ylim(1e-5, 1.5)
            if ac in ("AC_VI", "UL_POSE"):
                ax.axvline(10, color=MUTED, lw=1, ls=":")
            if i == 0:
                ax.set_title(TXOP_TITLE[txop], fontsize=10, color=INK)
            if j == 0:
                ax.set_ylabel(f"{title}\nP(delay > x)", fontsize=9)
            ax.set_xlabel("delay x [ms]")
            style_axes(ax)
    handles, labels = axes[0][0].get_legend_handles_labels()
    fig.suptitle(f"Delay CCDF at {load:g} Mb/s per AC, all runs pooled (dotted: 10 ms budget)",
                 fontsize=11, color=INK, x=0.01, ha="left")
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.965), ncol=4,
               frameon=False, fontsize=8)
    fig.tight_layout(rect=(0, 0, 1, 0.955))
    fig.savefig(path, dpi=300)
    plt.close(fig)
    print(f"wrote {os.path.relpath(path)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--results", default=os.path.join(RESULTS, "factorial"))
    args = ap.parse_args()
    rows = read_raw(args.results)
    idx = index(rows)
    n_runs = len({r["run"] for r in rows})
    missing = [c for c in FACTORS if c not in configs(rows)]

    summary_csv(idx, rows, os.path.join(args.results, "summary.csv"))
    lines = [f"Generated by `scripts/analyse_factorial.py` from {len(rows)} rows, {n_runs} run(s) "
             f"per point, loads {', '.join(f'{x:g}' for x in loads(rows))} Mb/s per AC. "
             "All numbers per configuration, load and row are in [summary.csv](summary.csv)." +
             (f" Missing configurations: {missing}." if missing else ""), ""]
    lines += table_checks(idx, rows)
    lines += table_h1(idx, rows)
    lines += table_vi(idx, rows)
    lines += table_vo_pose(idx, rows)
    lines += table_h4(idx, rows)
    lines += table_effects(idx, rows)
    lines += table_margins()
    write_md(os.path.join(args.results, "factorial.md"), "Final project: factorial results", lines)

    fig_fig8(idx, rows, os.path.join(args.results, "fig8_cells.png"))
    fig_cells(idx, rows, os.path.join(args.results, "vi.png"), "AC_VI",
              [("mean_delay_ms", "mean packet delay [ms]", True, 1),
               ("p99_delay_ms", "99 % packet delay [ms]", True, 1),
               ("frames_in_10ms", "frames within 10 ms", False, 1),
               ("mean_access_ms", "mean access delay [ms]", False, 1)])
    fig_cells(idx, rows, os.path.join(args.results, "vo.png"), "AC_VO",
              [("mean_delay_ms", "mean packet delay [ms]", True, 1),
               ("p99_delay_ms", "99 % packet delay [ms]", True, 1),
               ("mean_access_ms", "mean access delay [ms]", False, 1)])
    fig_cells(idx, rows, os.path.join(args.results, "pose.png"), "UL_POSE",
              [("mean_delay_ms", "mean delay [ms]", False, 1),
               ("p99_delay_ms", "99 % delay [ms]", False, 1),
               ("timeouts_per_mpdu", "ACK timeouts per MPDU", False, 1)],
              poses=(1,))
    hist = read_delay(args.results, kinds=("packet", "frame"))
    for load in sorted({k[1] for k in hist}):
        fig_ccdf(hist, load, os.path.join(args.results, f"ccdf_load_{load:g}.png"))


if __name__ == "__main__":
    main()