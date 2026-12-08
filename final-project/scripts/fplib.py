"""Shared helpers of the final project analysis scripts: reading the raw ns-3
results of edca-xr, paired confidence intervals, configuration names.

Statistics, colours and axis style come from the A4 library (a4lib.py), so
that A4 and the final project aggregate and plot in exactly the same way."""
import csv
import glob
import gzip
import math
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "A4-baseline", "scripts"))
from a4lib import (ACS, COLOR, GRID, INK, MARKER, MUTED, check_packet_balance,  # noqa: E402,F401
                   mean_ci, style_axes)

RESULTS = os.path.join(HERE, "..", "results")
ROWS = ACS + ["UL_POSE"]
COLOR = dict(COLOR, UL_POSE="#7a4fc9")
MARKER = dict(MARKER, UL_POSE="v")

# the A4 baseline is one cell of the factorial
BASELINE = ("poisson", 0, "0")
# factors in a fixed order: AC_VI model, uplink pose, TXOP limit
FACTORS = [(vi, pose, txop) for vi in ("poisson", "xr") for pose in (0, 1) for txop in ("0", "default")]
FACTOR_NAMES = {"vi": "AC_VI model", "pose": "uplink pose", "txop": "TXOP limit"}

NUMERIC = ("load_mbps", "offered_mbps", "throughput_mbps", "tx_pkts", "rx_pkts",
           "mean_delay_ms", "std_delay_ms", "drop_queue", "drop_lifetime", "drop_retry",
           "tx_frames", "rx_frames", "mean_frame_delay_ms", "queue_pkts",
           "ack_timeouts", "access_pkts", "mean_access_ms", "std_access_ms",
           "p99_delay_ms", "p99_frame_delay_ms", "p99_access_ms",
           "rx_frames_10ms", "rx_frames_15ms", "rx_frames_30ms", "rx_pkts_gen", "drain_s")


def config_name(cfg):
    """('xr', 1, 'default') -> 'xr, pose on, TXOP default'"""
    vi, pose, txop = cfg
    return f"{vi}, pose {'on' if pose else 'off'}, TXOP {txop}"


def config_key(r):
    return (r["vi_model"], int(r["uplink_pose"]), r["txop"])


def read_raw(results):
    """All rows of <results>/raw/*.csv as dicts, numeric columns as float,
    run and uplink_pose as int. One row is one (configuration, run, AC)."""
    files = sorted(glob.glob(os.path.join(results, "raw", "*.csv")))
    if not files:
        raise SystemExit(f"no raw results in {results}/raw, run scripts/run.sh first")
    rows = []
    for f in files:
        with open(f, newline="") as fh:
            for r in csv.DictReader(fh):
                for k in NUMERIC:
                    r[k] = float(r[k])
                r["run"] = int(r["run"])
                r["uplink_pose"] = int(r["uplink_pose"])
                check_packet_balance(r, f)
                derive(r)
                rows.append(r)
    return rows


def derive(r):
    """Metrics derived from the raw counters of one row"""
    sent = r["tx_frames"]
    r["frame_loss"] = 1 - r["rx_frames"] / sent if sent else float("nan")
    # packet loss on the same basis as the frame loss: of the packets generated
    # in the window, how many arrive (incl. the drain phase after the window)
    r["pkt_loss"] = 1 - r["rx_pkts_gen"] / r["tx_pkts"] if r["tx_pkts"] else float("nan")
    for b in (10, 15, 30):
        # share of the frames generated in the window that arrive complete
        # within the budget (a lost frame misses every budget)
        r[f"frames_in_{b}ms"] = r[f"rx_frames_{b}ms"] / sent if sent else float("nan")
    # data frames without ACK per delivered or dropped MPDU (collision ratio)
    tries = r["access_pkts"] + r["drop_retry"]
    r["timeouts_per_mpdu"] = r["ack_timeouts"] / tries if tries else float("nan")


def index(rows):
    """{(config, load, ac): {run: row}}"""
    out = defaultdict(dict)
    for r in rows:
        out[(config_key(r), r["load_mbps"], r["ac"])][r["run"]] = r
    return out


def stat(idx, cfg, load, ac, metric):
    """mean, half width of the 95 % CI over the runs (nan if missing)"""
    runs = idx.get((cfg, load, ac))
    if not runs:
        return float("nan"), float("nan")
    vals = [r[metric] for r in runs.values() if not math.isnan(r[metric])]
    if not vals:
        return float("nan"), float("nan")
    m, _, h = mean_ci(vals)
    return m, h


def paired_diff(idx, cfg, ref, load, ac, metric):
    """Mean difference cfg minus ref and its 95 % CI, paired by run number.
    Both configurations use the same seed and run number, so the downlink
    sources of AC_VO, AC_BE and AC_BK and the Wi-Fi random streams draw the
    same numbers (common random numbers): pairing removes this shared part
    of the run to run variation from the interval."""
    a, b = idx.get((cfg, load, ac), {}), idx.get((ref, load, ac), {})
    runs = sorted(set(a) & set(b))
    vals = [a[k][metric] - b[k][metric] for k in runs
            if not (math.isnan(a[k][metric]) or math.isnan(b[k][metric]))]
    if not vals:
        return float("nan"), float("nan")
    m, _, h = mean_ci(vals)
    return m, h


def loads(rows):
    return sorted({r["load_mbps"] for r in rows})


def configs(rows):
    present = {config_key(r) for r in rows}
    return [c for c in FACTORS if c in present]


def fmt(m, h, digits=3):
    """'1.234 ± 0.005', or '1.234' for a single run"""
    if math.isnan(m):
        return ""
    if math.isnan(h):
        return f"{m:.{digits}f}"
    return f"{m:.{digits}f} ± {h:.{digits}f}"


def read_delay(results, kinds=("packet", "frame", "access")):
    """Delay histograms of all runs, summed over the runs:
    {(config, load, ac, kind): {bin_upper_us: count}}"""
    hist = defaultdict(lambda: defaultdict(int))
    files = glob.glob(os.path.join(results, "raw", "*.delay"))
    files += glob.glob(os.path.join(results, "raw", "*.delay.gz"))
    for f in sorted(files):
        opener = gzip.open if f.endswith(".gz") else open
        with opener(f, "rt", newline="") as fh:
            for r in csv.DictReader(fh):
                if r["kind"] not in kinds:
                    continue
                cfg = (r["vi_model"], int(r["uplink_pose"]), r["txop"])
                key = (cfg, float(r["load_mbps"]), r["ac"], r["kind"])
                hist[key][float(r["bin_upper_us"])] += int(r["count"])
    return hist


def ccdf(h):
    """(x [ms], P(D > x)) from a histogram {bin_upper_us: count}"""
    xs = sorted(h)
    n = sum(h.values())
    out, above = [], n
    for x in xs:
        above -= h[x]
        out.append((x / 1e3, above / n))
    return out


def write_md(path, title, lines):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        fh.write(f"# {title}\n\n")
        fh.write("\n".join(lines).rstrip() + "\n")
    print(f"wrote {os.path.relpath(path)}")
