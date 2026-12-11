"""TXOP use of the AP, from the PCAP traces of `run.sh cfend` (4.5 Mb/s per
AC, pose off, AC_VI Poisson or XR, TXOP limit 0 or ns-3 default).

With a TXOP limit > 0 ns-3 ends a TXOP whose limit is not used up with a
CF-End frame (TXOP truncation, 20 byte at the 6 Mb/s basic rate: 52 us plus
the SIFS before it). Counted per AC of the data frame that precedes it:
data frames, TXOPs (a data frame that follows the previous frame of the same
AC after more than SIFS + ACK + SIFS starts a new TXOP), frames per TXOP and
CF-End frames per data frame, and the channel time the CF-Ends take. A data
frame continues a TXOP if it starts one SIFS after the end of an ACK that
answered the previous data frame of the same AC; otherwise it starts a new
TXOP (this holds for any frame length, also for the short last MSDU of an
eye buffer).

The trace is the one of the AP (node 0): sent frames are stamped at their
start, received frames (the ACKs) at their end.

  python scripts/count_cfend.py [--results results/cfend]
"""
import argparse
import glob
import os
import struct
from collections import Counter

from fplib import RESULTS, write_md

AC_OF_TID = {6: "AC_VO", 7: "AC_VO", 4: "AC_VI", 5: "AC_VI", 0: "AC_BE", 3: "AC_BE",
             1: "AC_BK", 2: "AC_BK"}
T_CFEND = 16 + 52  # SIFS + CF-End at 6 Mb/s [us]
WARMUP_US = 2e6    # sources start at 1 s, 1 s warm up: count from 2 s on


def frames(path):
    """(time [us], kind, AC) of the frames in a radiotap PCAP"""
    data = open(path, "rb").read()
    off = 24
    while off < len(data):
        sec, usec, incl, _ = struct.unpack("<IIII", data[off:off + 16])
        pkt = data[off + 16:off + 16 + incl]
        off += 16 + incl
        t = sec * 1e6 + usec
        if t < WARMUP_US:
            continue
        rt = struct.unpack("<H", pkt[2:4])[0]
        fc0, fc1 = pkt[rt], pkt[rt + 1]
        typ, sub = (fc0 >> 2) & 3, (fc0 >> 4) & 15
        if typ == 2 and sub == 8 and (fc1 & 3) == 2:  # QoS data from the AP
            yield t, "data", AC_OF_TID[pkt[rt + 24] & 15]
        elif (typ, sub) == (1, 14):
            yield t, "cfend", None
        elif (typ, sub) == (1, 13):
            yield t, "ack", None


def analyse(path):
    data, txops, cfend = Counter(), Counter(), Counter()
    last_ac, ack_end = None, None  # AC of the last data frame, end of its ACK
    for t, kind, ac in frames(path):
        if kind == "data":
            data[ac] += 1
            # SIFS = 16 us after the ACK (received frames are stamped at their end)
            if not (ac == last_ac and ack_end is not None and abs(t - ack_end - 16) <= 1):
                txops[ac] += 1
            last_ac, ack_end = ac, None
        elif kind == "ack":
            ack_end = t
        else:
            cfend[last_ac] += 1
            last_ac, ack_end = None, None
    return data, txops, cfend


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--results", default=os.path.join(RESULTS, "cfend"))
    args = ap.parse_args()
    lines = ["AP traces of `run.sh cfend`: 4.5 Mb/s per AC, pose off, run 1, 1 s after the "
             "warm up. A TXOP is a run of data frames of one AC in which each frame starts one "
             "SIFS after the ACK of the previous one.", "",
             "| AC_VI model | TXOP limit | AC | Data frames | TXOPs | Frames per TXOP | "
             "CF-End per data frame | CF-End time [ms per s] |",
             "| :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: |"]
    for vi in ("poisson", "xr"):
        for txop in ("0", "default"):
            files = glob.glob(os.path.join(args.results, f"{vi}_txop{txop}-0-0.pcap"))
            if not files:
                continue
            data, txops, cfend = analyse(files[0])
            for ac in ("AC_VO", "AC_VI", "AC_BE", "AC_BK"):
                if not data[ac]:
                    continue
                lines.append(f"| {vi} | {txop} | {ac} | {data[ac]} | {txops[ac]} | "
                             f"{data[ac] / txops[ac]:.2f} | {cfend[ac] / data[ac]:.3f} | "
                             f"{cfend[ac] * T_CFEND / 1e3:.1f} |")
    write_md(os.path.join(args.results, "cfend.md"), "TXOP use and CF-End frames of the AP",
             lines)
    print("\n".join(lines[4:]))


if __name__ == "__main__":
    main()
