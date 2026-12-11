"""Verification of the XR source (TR 26.926 cl. 6.5.3) as it runs in edca-xr:
AC_VI alone, every generated MSDU logged (scripts/run.sh traffic).

Checks, per load:
  1. eye buffer size: truncated normal, mean M, STD 10.5 % of M, bound +-50 %
     (KS test against the model, M recomputed here independently of ns-3)
  2. two eye buffers per frame instant, sent at the same time
  3. frame instants: periodic at 60 frames/s plus truncated normal jitter
     (STD 2 ms, |J| <= 4 ms)
  4. packetisation: full 512 byte MSDUs, one partial MSDU per eye buffer
  5. mean MSDU load equals the target (the Poisson load it replaces)
and the side effect of the packetisation: the mean MSDU size and the
airtime per offered Mb/s against the Poisson source (512 byte MSDUs).

  python scripts/verify_xr.py [--results results/traffic]
"""
import argparse
import csv
import glob
import math
import os
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from scipy import stats  # noqa: E402

from fplib import INK, MUTED, RESULTS, style_axes, write_md  # noqa: E402

FPS, EYES, STD_PCT, BOUND_PCT = 60.0, 2, 10.5, 50.0
JIT_STD, JIT_MAX = 2.0, 4.0  # [ms]
MSDU, OVERHEAD, HDR = 512, 36, 16
PAYLOAD = MSDU - OVERHEAD
N_STREAMS = 3
# 802.11a, 24 Mb/s: frame exchange without contention (A4 study note, step 1)
SLOT, SIFS, T_ACK = 9.0, 16.0, 28.0


def t_data(msdu):
    """PPDU duration [us] of a QoS data frame with an MSDU of msdu bytes"""
    return 20 + 4 * math.ceil((16 + 8 * (msdu + 30) + 6) / 96)


def msdu_bytes(x):
    """MSDU bytes of one eye buffer drawn as x (as XrTrafficApp packetises it)"""
    s = max(int(round(x)), HDR)
    n = -(-s // PAYLOAD)
    last = max(s - (n - 1) * PAYLOAD, HDR)
    return (n - 1) * PAYLOAD + last + n * OVERHEAD


def mean_unit_size(target):
    """M with E[msdu_bytes(S)] = target, S truncated normal: the same equation
    as XrMeanUnitSize() in edca-xr.cc, solved independently (scipy)"""
    def expected(m):
        sd, b = m * STD_PCT / 100, m * BOUND_PCT / 100
        x = np.linspace(m - b, m + b, 40001)
        w = np.exp(-0.5 * ((x - m) / sd) ** 2)
        return float(np.sum(w * np.vectorize(msdu_bytes)(x)) / np.sum(w))
    lo, hi = HDR, target
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if expected(mid) < target else (lo, mid)
    return 0.5 * (lo + hi)


def truncnorm(mean, sd, bound):
    a = -bound / sd
    return stats.truncnorm(a, -a, loc=mean, scale=sd)


def analyse(arrivals, load):
    # unit = one eye buffer, key (stream, frame id)
    units = defaultdict(list)
    with open(arrivals, newline="") as fh:
        for r in csv.DictReader(fh):
            units[(int(r["stream"]), int(r["frame_id"]))].append(
                (int(r["time_ns"]), int(r["msdu_bytes"])))
    # the window cuts eye buffers at its edges: keep complete ones only (the
    # first and last instant of every stream are dropped)
    by_stream = defaultdict(dict)
    for (s, fid), msdus in units.items():
        by_stream[s][fid] = msdus
    sizes, n_msdu, msdu_sizes, partial, instants, pair_ok, pair_n = [], [], [], [], {}, 0, 0
    for s, frames in by_stream.items():
        ids = sorted(frames)
        ids = [i for i in ids if ids[0] < i < ids[-1]]
        for fid in ids:
            m = frames[fid]
            sizes.append(sum(b - OVERHEAD for _, b in m))
            n_msdu.append(len(m))
            msdu_sizes += [b for _, b in m]
            partial.append(sum(1 for _, b in m if b < MSDU))
        # eye buffers 2k and 2k+1 form frame instant k
        inst = {}
        for fid in ids:
            inst.setdefault(fid // EYES, set()).add(frames[fid][0][0])
        for k, ts in inst.items():
            if len([f for f in ids if f // EYES == k]) == EYES:
                pair_n += 1
                pair_ok += len(ts) == 1
        instants[s] = sorted((k, min(ts)) for k, ts in inst.items())
    sizes = np.array(sizes, float)

    target_unit = load * 1e6 / N_STREAMS / 8 / (FPS * EYES)
    m = mean_unit_size(target_unit)
    model = truncnorm(m, m * STD_PCT / 100, m * BOUND_PCT / 100)
    # the sent size differs from the drawn one: rounded to whole bytes, and a
    # last fragment shorter than the XrHeader is padded to 16 byte. The test
    # therefore compares with a large sample of the model passed through the
    # same packetisation (two sample KS test).
    draw = np.rint(model.rvs(size=400000, random_state=np.random.default_rng(1)))
    sent = np.vectorize(lambda x: msdu_bytes(x) - OVERHEAD * -(-max(int(x), HDR) // PAYLOAD))(draw)
    ks = stats.ks_2samp(sizes, sent)

    # jitter: residual of the instants against a 1/F grid; the grid offset
    # (start + phase) is unknown and estimated per stream as the mean residual
    jit = []
    for s, inst in instants.items():
        k = np.array([i for i, _ in inst], float)
        t = np.array([ts for _, ts in inst], float) / 1e6  # [ms]
        res = t - k * 1e3 / FPS
        jit += list(res - res.mean())
    jit = np.array(jit)
    jmodel = truncnorm(0.0, JIT_STD, JIT_MAX)
    ks_j = stats.kstest(jit, jmodel.cdf)

    msdu_sizes = np.array(msdu_sizes, float)
    mean_msdu = msdu_sizes.mean()
    # airtime of the frame exchanges (DATA + SIFS + ACK) per offered bit,
    # against Poisson MSDUs of 512 byte, contention (AIFS, backoff) excluded
    air_xr = np.mean([t_data(b) + SIFS + T_ACK for b in msdu_sizes]) / (8 * mean_msdu)
    air_po = (t_data(MSDU) + SIFS + T_ACK) / (8 * MSDU)
    # with the mean contention time of a saturated AC_VI per MSDU added
    cont = SIFS + 2 * SLOT + 3.5 * SLOT
    air_xr_c = (np.mean([t_data(b) + SIFS + T_ACK for b in msdu_sizes]) + cont) / (8 * mean_msdu)
    air_po_c = (t_data(MSDU) + SIFS + T_ACK + cont) / (8 * MSDU)
    return dict(load=load, target_unit=target_unit, m=m, sizes=sizes, model=model, ks=ks, sent=sent,
                n_units=len(sizes), mean_n=np.mean(n_msdu), partial=np.mean(partial),
                pair_ok=pair_ok, pair_n=pair_n, jit=jit, jmodel=jmodel, ks_j=ks_j,
                mean_msdu=mean_msdu, msdu_full=np.mean(msdu_sizes == MSDU),
                air=air_xr / air_po, air_c=air_xr_c / air_po_c)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--results", default=os.path.join(RESULTS, "traffic"))
    args = ap.parse_args()

    out = []
    for f in sorted(glob.glob(os.path.join(args.results, "raw", "xr_load_*.arrivals")),
                    key=lambda p: float(p.split("_load_")[1][:-9])):
        load = float(f.split("_load_")[1][:-9])
        res = analyse(f, load)
        with open(f[:-9] + ".csv", newline="") as fh:
            row = next(r for r in csv.DictReader(fh) if r["ac"] == "AC_VI")
        res["offered"] = float(row["offered_mbps"])
        out.append(res)

    lines = [
        "Source: AC_VI alone, XR model, 3 streams, 10 s, run 1 per load (`run.sh traffic`). "
        "Eye buffers cut by the window edges are excluded.",
        "",
        "| Check | " + " | ".join(f"{r['load']:g} Mb/s" for r in out) + " |",
        "| :--- |" + " ---: |" * len(out),
        "| Target MSDU bytes per eye buffer | " + " | ".join(f"{r['target_unit']:.1f}" for r in out) + " |",
        "| Mean eye buffer size M, model [byte] | " + " | ".join(f"{r['m']:.1f}" for r in out) + " |",
        "| Eye buffers analysed | " + " | ".join(f"{r['n_units']}" for r in out) + " |",
        "| Measured mean size [byte] | " + " | ".join(f"{r['sizes'].mean():.1f}" for r in out) + " |",
        "| Measured STD / model STD | " + " | ".join(
            f"{r['sizes'].std(ddof=1):.1f} / {r['model'].std():.1f}" for r in out) + " |",
        "| Min / max against bounds [byte] | " + " | ".join(
            f"{r['sizes'].min():.0f} / {r['sizes'].max():.0f} ({0.5 * r['m']:.0f} / {1.5 * r['m']:.0f})"
            for r in out) + " |",
        "| KS p value, size (model packetised as in ns-3) | " + " | ".join(f"{r['ks'].pvalue:.2f}" for r in out) + " |",
        "| Frame instants with both eye buffers at the same time | " + " | ".join(
            f"{r['pair_ok']} of {r['pair_n']}" for r in out) + " |",
        "| Jitter STD / model STD [ms] (same draws at every load) | " + " | ".join(
            f"{r['jit'].std(ddof=1):.3f} / {r['jmodel'].std():.3f}" for r in out) + " |",
        "| Jitter range [ms] | " + " | ".join(f"{r['jit'].min():.2f} to {r['jit'].max():.2f}" for r in out) + " |",
        "| KS p value, jitter | " + " | ".join(f"{r['ks_j'].pvalue:.2f}" for r in out) + " |",
        "| MSDUs per eye buffer | " + " | ".join(f"{r['mean_n']:.2f}" for r in out) + " |",
        "| Partial MSDUs per eye buffer | " + " | ".join(f"{r['partial']:.2f}" for r in out) + " |",
        "| Offered MSDU load, target / measured [Mb/s] | " + " | ".join(
            f"{r['load']:g} / {r['offered']:.3f}" for r in out) + " |",
        "| Mean MSDU size [byte] (Poisson: 512) | " + " | ".join(f"{r['mean_msdu']:.0f}" for r in out) + " |",
        "| Airtime per offered bit vs Poisson, frame exchange only | " + " | ".join(
            f"{r['air']:.2f}" for r in out) + " |",
        "| Same, with AIFS and mean backoff of AC_VI per MSDU | " + " | ".join(
            f"{r['air_c']:.2f}" for r in out) + " |",
        "",
        "The jitter is measured against a 1/F grid whose offset is estimated per stream, so the "
        "measured range can exceed ±4 ms by the estimation error of the offset. "
        "The jitter stream has the same RNG stream index at every load, so the three jitter "
        "samples are identical; the size test compares the sent eye buffer sizes with the model "
        "after rounding and the 16 byte padding of a too short last fragment.",
        "",
        "![Eye buffer size and jitter against the model](xr_source.png)",
    ]
    write_md(os.path.join(args.results, "traffic.md"), "XR source verification", lines)

    fig, axes = plt.subplots(1, len(out) + 1, figsize=(3.6 * (len(out) + 1), 3.0))
    for ax, r in zip(axes, out):
        # the model is drawn after the same packetisation as in ns-3 (rounding,
        # 16 byte padding of a too short last fragment): the spikes and gaps
        # next to multiples of 476 byte are part of the model, not outliers
        bins = np.linspace(0.45, 1.55, 89)
        ax.hist(r["sizes"] / r["m"], bins=bins, density=True, color="#eb6834", alpha=0.55,
                label=f"ns-3 (n = {r['n_units']})")
        ax.hist(r["sent"] / r["m"], bins=bins, density=True, histtype="step", color=INK, lw=1.0,
                label="model, packetised")
        ax.set_title(f"{r['load']:g} Mb/s per AC, M = {r['m']:.0f} B, KS p = {r['ks'].pvalue:.2f}",
                     fontsize=9, color=INK)
        ax.set_xlabel("eye buffer size / M")
        ax.set_xlim(0.6, 1.4)
        style_axes(ax)
    axes[0].set_ylabel("density")
    axes[0].legend(frameon=False, fontsize=8)
    ax = axes[-1]
    # the jitter stream draws the same numbers at every load: one load is shown
    r = out[0]
    ax.hist(r["jit"], bins=24, range=(-4.5, 4.5), density=True, color="#2a78d6", alpha=0.55,
            label=f"ns-3 (n = {len(r['jit'])})")
    xs = np.linspace(-4.5, 4.5, 300)
    ax.plot(xs, r["jmodel"].pdf(xs), color=INK, lw=1.2, label="model")
    ax.set_title(f"jitter, KS p = {r['ks_j'].pvalue:.2f}", fontsize=9, color=INK)
    ax.set_xlabel("jitter [ms]")
    ax.legend(frameon=False, fontsize=8, loc="lower center")
    style_axes(ax)
    fig.tight_layout()
    path = os.path.join(args.results, "xr_source.png")
    fig.savefig(path, dpi=300)
    print(f"wrote {os.path.relpath(path)}")


if __name__ == "__main__":
    main()
