# Reproducing every figure and number

Scripts, configuration, seeds and commit for the final presentation and the
report. Every number on the slides is listed with its source file in
[slides/figures/numbers.md](slides/figures/numbers.md).

**Commit:** the submitted state is tagged `final-presentation`
(`git checkout final-presentation`; hash: `git rev-parse --short final-presentation`).

**Seeds:** every run uses seed 1 and run number r (`--run=r`): factorial and
validation runs 1 to 100, all single run experiments run 1. Different run
numbers select independent substreams of the ns-3 generator (MRG32k3a); the
same run number in two configurations draws the same numbers, so differences
are paired by run (report section 4, [N1]).

## Setup

| Item | Version |
| :--- | :--- |
| ns-3 | 3.48 (ns-allinone), build profile `optimized` (release with native optimisations), stock `channel-access-manager.cc` (`run.sh` checks its md5) |
| Program | `src/edca-xr/` linked to `ns-3.48/scratch/edca-xr` |
| Python | 3 with the packages of `../requirements.txt` (numpy, scipy, matplotlib) |
| Tools | `pdftoppm` (poppler) for the crop of the paper figure |

```
cd ~/ns-allinone-3.48/ns-3.48
./ns3 configure --build-profile=optimized
ln -s ~/projects/MWN-2026-F11502002-Sascha/final-project/src/edca-xr scratch/edca-xr
./ns3 build edca-xr
cd ~/projects/MWN-2026-F11502002-Sascha/final-project
```

## Simulations

`scripts/run.sh <experiment>` writes `results/<experiment>/raw/` and
`results/<experiment>/sweep.txt` (date, ns-3 version, compiler, host, seed,
window, runs, wall time). Existing results are skipped, so a call repeats only
what is missing.

| Experiment | Command | Runs | Wall time (8 cores) |
| :--- | :--- | ---: | ---: |
| Factorial | `./scripts/run.sh factorial` | 8 configurations × 12 loads × 100 = 9600 | 18.2 h |
| Validation | `./scripts/run.sh validate` | 8 cases × 100 = 800 | 40 min |
| Example trace | `./scripts/run.sh example` | 2 (Poisson, XR; 3 Mb/s; TXOP 0; pose off) | seconds |
| Traffic, A4 check, PCAP, CF-End | `./scripts/run.sh traffic` (… `a4check`, `pcap`, `cfend`) | 3, 4, 1, 4 | seconds |
| All of them | `./scripts/run.sh all` | | 18 h 55 min |

## Figures and tables

| Output | Used in | Script | Command | Input |
| :--- | :--- | :--- | :--- | :--- |
| `slides/figures/s6_p99.png` | slide 6 | `scripts/slide_figures.py` | `python scripts/slide_figures.py` | `results/factorial/raw/` |
| `slides/figures/s6plus_frames.png` | slide 6+ | same | same | `results/factorial/raw/` |
| `slides/figures/s7_split.png` | slide 7 | same | same | `results/factorial/raw/` |
| `slides/figures/s4_baseline.png`, `s4_baseline_overlay.png` | slide 4 | same | same | `results/factorial/raw/`, `../A4-baseline/reference/mangold_fig8.csv` |
| `slides/figures/s3_model.png` | slide 3 | same | same | `results/example/*.pcap` |
| `slides/figures/s3_traffic.png` | not used (wide version of the arrivals) | same | same | `results/example/*.pcap` |
| `slides/figures/s5_example.png` | slide 5 | same | same | `results/example/*.pcap` |
| `slides/figures/b_throughput.png`, `b_sensitivity.png` | backup B3, B4 | same | same | `results/factorial/raw/` |
| `slides/figures/b5_traffic.png` | backup B5, left | same | same | `results/traffic/raw/xr_load_6.arrivals` (`run.sh traffic`) |
| `slides/figures/b_trace_position.png` | backup B5, right | same | same | `results/example/*.pcap` |
| `slides/figures/numbers.md` | trace test | same | same | all of the above |
| `slides/figures/s4_paper_fig8.png` | slide 4 | crop of [P1], page 9 | `pdftoppm -f 9 -l 9 -r 300 -x 166 -y 125 -W 1300 -H 925 -png -singlefile <paper>.pdf s4_paper_fig8` | the paper PDF (IEEE Xplore) |
| `results/traffic/xr_source.png`, `traffic.md` | backup B5, report 6.1 | `scripts/verify_xr.py` | `python scripts/verify_xr.py` | `results/traffic/raw/` |
| `results/validate/validate.md` | report 6.5 | `scripts/analyse_validate.py` | `python scripts/analyse_validate.py` | `results/validate/raw/` |
| `results/a4check/a4check.md` | report 5 | `scripts/check_a4.py` | `python scripts/check_a4.py` | `results/a4check/raw/`, A4 raw |
| `results/cfend/cfend.md` | report 7.1 | `scripts/count_cfend.py` | `python scripts/count_cfend.py` | `results/cfend/*.pcap` (not in git: `run.sh cfend`) |
| `results/factorial/*.png`, `factorial.md`, `summary.csv` | report 7 | `scripts/analyse_factorial.py` | `python scripts/analyse_factorial.py` | `results/factorial/raw/` |

Order after a full rerun: `run.sh all`, then the scripts in the order of the
table from the bottom up (`slide_figures.py` last). The scripts only read the
raw results, so they can be repeated at any time; the outputs are identical
for identical raw files (the PNG files can differ in the font rendering of
another machine).

## Determinism check

The raw results are byte identical across machines and compilers for the same
seed and run number: the runs 1 to 10 of the factorial and 1 to 5 of the
validation were identical before and after the 100 run sweep, and the A4
check, the traffic logs and the PCAP trace reproduced byte for byte on a
second machine (12 December 2026). To check one point:

```
./scripts/run.sh example /tmp/check
cmp /tmp/check/example/raw/xr.csv results/example/raw/xr.csv
```
