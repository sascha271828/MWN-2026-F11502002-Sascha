"""The final project program must be the A4 baseline when the factors are at
their default values. Compares the a4check runs (edca-xr with the arguments of
the A4 fig8 sweep) with the A4 raw files column by column: the 18 columns that
A4 writes must be identical as text, i.e. bit for bit.

Run on the machine that produced the A4 results: a different compiler or
build flags may change the last digits of floating point results.

  python scripts/check_a4.py [--new results/a4check] [--a4 ../A4-baseline/results/fig8]
"""
import argparse
import csv
import glob
import os
import sys

from fplib import HERE, RESULTS

A4_COLUMNS = 18


def rows(path):
    with open(path, newline="") as fh:
        reader = csv.reader(fh)
        header = next(reader)
        return header, list(reader)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--new", default=os.path.join(RESULTS, "a4check"))
    ap.add_argument("--a4", default=os.path.join(HERE, "..", "..", "A4-baseline", "results", "fig8"))
    args = ap.parse_args()

    files = sorted(glob.glob(os.path.join(args.new, "raw", "*.csv")))
    if not files:
        sys.exit(f"no runs in {args.new}/raw, run scripts/run.sh a4check first")
    lines = ["| Run | Rows | Identical columns (of 18) | Result |", "| :--- | ---: | ---: | :--- |"]
    ok = True
    for f in files:
        ref = os.path.join(args.a4, "raw", os.path.basename(f))
        if not os.path.exists(ref):
            sys.exit(f"no A4 file {ref}")
        h_new, r_new = rows(f)
        h_ref, r_ref = rows(ref)
        assert h_new[:A4_COLUMNS] == h_ref[:A4_COLUMNS], "column order differs from A4"
        same = sum(1 for c in range(A4_COLUMNS)
                   if all(a[c] == b[c] for a, b in zip(r_new, r_ref)))
        good = len(r_new) == len(r_ref) and same == A4_COLUMNS
        ok &= good
        lines.append(f"| {os.path.basename(f)[:-4]} | {len(r_new)} | {same} | "
                     f"{'identical' if good else 'DIFFERENT'} |")
        if not good:
            for a, b in zip(r_new, r_ref):
                diff = [(h_ref[c], b[c], a[c]) for c in range(A4_COLUMNS) if a[c] != b[c]]
                if diff:
                    print(f"{os.path.basename(f)} {a[4]}: " +
                          ", ".join(f"{k}: A4 {x} new {y}" for k, x, y in diff))
    out = os.path.join(args.new, "a4check.md")
    with open(out, "w") as fh:
        fh.write("# A4 baseline reproduced by the final project program\n\n")
        fh.write("Default factors (Poisson on AC_VI, no uplink pose, TXOP limit 0), "
                 "arguments of the A4 fig8 sweep, compared with "
                 "`A4-baseline/results/fig8/raw` as text.\n\n")
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"wrote {os.path.relpath(out)}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
