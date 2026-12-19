#!/usr/bin/env bash
# Runs the final project experiments: every configuration x every run number.
#
# Usage (from anywhere):
#   NS3_DIR=~/ns-allinone-3.48/ns-3.48 ./run.sh <experiment> [results-root]
#
#   factorial  main experiment, full factorial on the Fig. 8 load axis:
#              AC_VI model {poisson, xr} x uplink pose {off, on}
#              x TXOP limit {0, ns-3 default} x 12 loads x RUNS
#              (poisson, off, 0 is the A4 baseline)
#   validate   validation ladder of the modification (scripts/analyse_validate.py):
#              pose alone, one saturated AC with TXOP, pose against saturated
#              downlink ACs (3 stations and 1 station), XR on AC_VI alone
#   traffic    arrival logs of the XR source alone (scripts/verify_xr.py)
#   a4check    the new program with A4 arguments, compared with the A4 raw
#              results by scripts/check_a4.py (must be identical)
#   pcap       PCAP trace of the AP for Wireshark: xr, pose on, TXOP default
#   cfend      PCAP traces of the AP at 4.5 Mb/s, pose off, {poisson, xr} x
#              {TXOP 0, default}: frames per TXOP and CF-End frames per AC
#              (scripts/count_cfend.py)
#   example    PCAP traces of the AP at 3 Mb/s, pose off, TXOP 0, poisson and
#              xr, run 1: one eye buffer step by step (scripts/slide_figures.py)
#   smoke      every factorial configuration at a few loads, one run, short
#              window: checks that all code paths run (not for results)
#   all        validate traffic a4check pcap cfend example factorial
#
# Environment variables (all optional):
#   NS3_DIR      ns-3 root, default ~/ns-allinone-3.48/ns-3.48
#   RUNS         run numbers for factorial, default 1 to 100
#   LOADS        factorial: offered traffic per AC [Mb/s], default: load points of Fig. 8
#   DELAY_LOADS  factorial: loads with delay histograms (CCDF plots), default "3 6 9"
#   VAL_RUNS     run numbers for validate, default 1 to 100
#   MEAS         measurement window per run [s], default 30 (a4check: always 30,
#                as in A4)
#   DRAIN        time after the window in which packets and frames generated
#                inside it are still counted [s], default 1 (> MSDU lifetime
#                of 500 ms). a4check and pcap always use 0 (A4 behaviour).
#   SMOKE_LOADS  smoke: loads, default "1.5 6 30"
#   SMOKE_MEAS   smoke: measurement window [s], default 2
#   JOBS         parallel simulations, default: number of CPU cores
#   EXTRA        extra arguments for edca-xr, e.g. "--queueSize=100p"
#
# Each run writes its own CSV to <results-root>/<experiment>/raw/, so the runs
# can be executed in parallel and an interrupted sweep can be resumed: existing
# files are skipped. Delete a file (or the folder) to repeat a point.
# The run number is the outer loop of factorial and validate, so an
# interrupted sweep has the same runs for every point. A run that fails leaves
# no CSV, the others continue, and the next call repeats it.
#
# All runs use seed 1 and run number r: independent replications on
# non-overlapping substreams of the ns-3 generator (MRG32k3a). The same run
# number in two configurations draws the same numbers (paired comparisons).
#
# The computer is kept awake while the script runs (systemd-inhibit, sleep and
# idle). Closing the lid of a laptop may still suspend it, depending on the
# desktop settings. NO_INHIBIT=1 switches this off.
set -euo pipefail

EXPERIMENT="${1:?usage: run.sh factorial|validate|traffic|a4check|pcap|cfend|example|smoke|all [results-root]}"
NS3_DIR="${NS3_DIR:-$HOME/ns-allinone-3.48/ns-3.48}"
RUNS="${RUNS:-$(seq -s ' ' 1 100)}"
LOADS="${LOADS:-1.5 3 3.6 4.2 4.5 6 7.5 9 12 15 18 30}"
DELAY_LOADS="${DELAY_LOADS:-3 6 9}"
VAL_RUNS="${VAL_RUNS:-$(seq -s ' ' 1 100)}"
MEAS="${MEAS:-30}"
DRAIN="${DRAIN:-1}"
SMOKE_LOADS="${SMOKE_LOADS:-1.5 6 30}"
SMOKE_MEAS="${SMOKE_MEAS:-2}"
JOBS="${JOBS:-$(nproc)}"
EXTRA="${EXTRA:-}"

# keep the computer awake: run this script again under systemd-inhibit (once)
if [[ -z "${NO_INHIBIT:-}" ]]; then
    export NO_INHIBIT=1
    if command -v systemd-inhibit > /dev/null &&
        systemd-inhibit --what=sleep:idle --who=run.sh --why=test true 2> /dev/null; then
        exec systemd-inhibit --what=sleep:idle --who="run.sh $EXPERIMENT" \
            --why="ns-3 simulations running" "$0" "$@"
    fi
    echo "WARNING: systemd-inhibit not available, the computer may go to sleep" >&2
fi

# stock ns-3.48 countdown rule. A4 patched it for one sweep
# (A4-baseline/patches/legacy-countdown.patch), the final project must not.
STOCK_CAM_MD5="f762e6c0309a638162d05321a1bf9a5a"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(mkdir -p "${2:-$SCRIPT_DIR/../results}" && cd "${2:-$SCRIPT_DIR/../results}" && pwd)"

# the factors: <name> <arguments>
VI_MODELS="poisson xr"
POSE="0 1"
TXOP="0 default"

factor_args() { # vi pose txop
    local args="--viModel=$1"
    [[ "$2" == 1 ]] && args+=" --uplinkPose=true"
    [[ "$3" == default ]] && args+=" --defaultTxop=true"
    echo "$args"
}

# ---------------------------------------------------------------- job lists
# one line per simulation: <output stem> <arguments of edca-xr>
jobs_factorial() {
    for run in $RUNS; do
        for load in $LOADS; do
            for vi in $VI_MODELS; do
                for pose in $POSE; do
                    for txop in $TXOP; do
                        local stem="factorial/raw/${vi}_pose${pose}_txop${txop}_load_${load}_run_${run}"
                        local delay=""
                        [[ " $DELAY_LOADS " == *" $load "* ]] && delay=" --delayFile=$ROOT/$stem.delay"
                        echo "$stem --tag=factorial --load=$load --run=$run" \
                             "$(factor_args "$vi" "$pose" "$txop")$delay"
                    done
                done
            done
        done
    done
}

jobs_validate() {
    for run in $VAL_RUNS; do
        while read -r tag args; do
            echo "validate/raw/${tag}_run_${run} --tag=$tag --load=30 --run=$run $args"
        done < <(validate_cases)
    done
}

validate_cases() {
    cat <<CASES
pose-alone --loadVO=0 --loadVI=0 --loadBE=0 --loadBK=0 --uplinkPose=true
txop-VO --loadVO=30 --loadVI=0 --loadBE=0 --loadBK=0 --defaultTxop=true
txop-VI --loadVO=0 --loadVI=30 --loadBE=0 --loadBK=0 --defaultTxop=true
pose-VO --loadVO=30 --loadVI=0 --loadBE=0 --loadBK=0 --uplinkPose=true
pose-VO-1sta --loadVO=30 --loadVI=0 --loadBE=0 --loadBK=0 --uplinkPose=true --nSta=1
pose-all --uplinkPose=true
xr-alone --load=1 --nSta=1 --loadVO=0 --loadBE=0 --loadBK=0 --viModel=xr --delayFile=DELAY
xr-alone-txop --load=1 --nSta=1 --loadVO=0 --loadBE=0 --loadBK=0 --viModel=xr --defaultTxop=true --delayFile=DELAY
CASES
}

jobs_traffic() {
    # AC_VI alone (the source does not depend on the other ACs), every MSDU
    # logged. 10 s per load keep the logs small.
    for load in 1.5 6 30; do
        echo "traffic/raw/xr_load_${load} --tag=traffic --load=$load --run=1" \
             "--loadVO=0 --loadBE=0 --loadBK=0 --viModel=xr --measTime=10" \
             "--arrivalFile=$ROOT/traffic/raw/xr_load_${load}.arrivals"
    done
}

jobs_a4check() {
    # A4 arguments (fig8 sweep, 30 s window), default factors: must equal the A4 raw files
    for load in 3.6 30; do
        for run in 1 2; do
            echo "a4check/raw/load_${load}_run_${run} --tag=fig8 --load=$load --run=$run" \
                 "--measTime=30 --drainTime=0"
        done
    done
}

jobs_pcap() {
    echo "pcap/raw/load_6 --tag=pcap --load=6 --run=1 --warmup=0.2 --measTime=0.5 --drainTime=0" \
         "--viModel=xr --uplinkPose=true --defaultTxop=true --pcapPrefix=$ROOT/pcap/edca-xr-load6"
}

jobs_example() {
    # the A4 baseline conditions (pose off, TXOP 0) at 3 Mb/s per AC, both
    # AC_VI models, same run number: the worked example of the slides
    for vi in $VI_MODELS; do
        echo "example/raw/${vi} --tag=example --load=3 --run=1 --warmup=1 --measTime=0.5" \
             "--drainTime=0 $(factor_args "$vi" 0 0) --pcapPrefix=$ROOT/example/${vi}"
    done
}

jobs_cfend() {
    for vi in $VI_MODELS; do
        for txop in $TXOP; do
            echo "cfend/raw/${vi}_txop${txop} --tag=cfend --load=4.5 --run=1 --warmup=1 --measTime=1" \
                 "--drainTime=0 $(factor_args "$vi" 0 "$txop") --pcapPrefix=$ROOT/cfend/${vi}_txop${txop}"
        done
    done
}

jobs_smoke() {
    for load in $SMOKE_LOADS; do
        for vi in $VI_MODELS; do
            for pose in $POSE; do
                for txop in $TXOP; do
                    local stem="smoke/raw/${vi}_pose${pose}_txop${txop}_load_${load}_run_1"
                    echo "$stem --tag=smoke --load=$load --run=1 --measTime=$SMOKE_MEAS" \
                         "$(factor_args "$vi" "$pose" "$txop") --delayFile=$ROOT/$stem.delay"
                done
            done
        done
    done
}

case "$EXPERIMENT" in
    factorial|validate|traffic|a4check|pcap|cfend|example|smoke) EXPERIMENTS="$EXPERIMENT" ;;
    all) EXPERIMENTS="validate traffic a4check pcap cfend example factorial" ;;
    *) echo "unknown experiment: $EXPERIMENT" >&2; exit 1 ;;
esac

cd "$NS3_DIR"
CAM_MD5="$(md5sum src/wifi/model/channel-access-manager.cc | cut -d' ' -f1)"
if [[ "$CAM_MD5" != "$STOCK_CAM_MD5" && "${ALLOW_PATCHED:-0}" != 1 ]]; then
    echo "ERROR: channel-access-manager.cc is not stock ns-3.48 (md5 $CAM_MD5)." >&2
    echo "  Revert A4-baseline/patches/legacy-countdown.patch first (or set ALLOW_PATCHED=1)." >&2
    exit 1
fi
./ns3 build edca-xr
# The program is called directly instead of through ./ns3 run, whose start
# costs about a second per run. Its path for the configured build profile is
# listed in the lock file that ./ns3 writes.
BIN="$(python3 - <<'PY'
import glob, os
d = {}
exec(open(glob.glob(".lock-ns3_*_build")[0]).read(), {}, d)
print(next(p for p in d["ns3_runnable_programs"]
           if os.path.basename(p).startswith("ns") and "-edca-xr" in os.path.basename(p)))
PY
)"
[[ -x "$BIN" ]] || { echo "ERROR: edca-xr program not found ($BIN)" >&2; exit 1; }

one() {
    local stem="$1"; shift
    local f="$ROOT/$stem.csv"
    [[ -s "$f" ]] && return 0
    # the validate cases write their delay histograms next to their CSV
    local args="${*//--delayFile=DELAY/--delayFile=$ROOT/$stem.delay}"
    rm -f "$f.tmp"
    # window and drain come first, so that a job can override them
    # shellcheck disable=SC2086 # args and EXTRA are lists of arguments
    if ! "$BIN" --measTime="$MEAS" --drainTime="$DRAIN" --verbose=false --outFile="$f.tmp" \
            $args $EXTRA > /dev/null; then
        # the other runs continue, the next call of run.sh repeats this one
        echo "FAILED $stem" >&2
        rm -f "$f.tmp" "$ROOT/$stem.delay"
        return 0
    fi
    # delay histograms are compressed (about a fifth of the size)
    [[ -f "$ROOT/$stem.delay" ]] && gzip -9 -f "$ROOT/$stem.delay"
    mv "$f.tmp" "$f"
    echo "done $stem"
}
export -f one
export ROOT MEAS DRAIN EXTRA BIN

for exp in $EXPERIMENTS; do
    mkdir -p "$ROOT/$exp/raw"
    # record what was run, so that it can be repeated
    {
        echo "date=$(date -Iseconds)"
        echo "ns3=$(cat VERSION 2>/dev/null || echo unknown)"
        echo "channel_access_manager_md5=$CAM_MD5"
        echo "profile=$(sed -n 's/^CMAKE_BUILD_TYPE:[A-Z]*=//p' cmake-cache/CMakeCache.txt 2>/dev/null)"
        echo "native_optimizations=$(sed -n 's/^NS3_NATIVE_OPTIMIZATIONS:[A-Z]*=//p' cmake-cache/CMakeCache.txt 2>/dev/null)"
        echo "compiler=$(c++ --version 2>/dev/null | head -1)"
        echo "host=$(uname -srm), $(nproc) cores, jobs=$JOBS"
        echo "seed=1"
        echo "measTime=$MEAS"
        echo "drainTime=$DRAIN (a4check, pcap: 0)"
        echo "program=$BIN"
        echo "extra=$EXTRA"
        case "$exp" in
            factorial) echo "runs=$RUNS"; echo "loads=$LOADS"; echo "delayLoads=$DELAY_LOADS"
                       echo "factors: vi={$VI_MODELS} pose={$POSE} txop={$TXOP}" ;;
            validate)  echo "runs=$VAL_RUNS" ;;
            traffic)   echo "runs=1"; echo "trafficMeasTime=10" ;;
            a4check)   echo "runs=1 2"; echo "loads=3.6 30" ;;
            pcap)      echo "runs=1"; echo "warmup=0.2"; echo "pcapMeasTime=0.5" ;;
            cfend)     echo "runs=1"; echo "load=4.5"; echo "warmup=1"; echo "cfendMeasTime=1" ;;
            example)   echo "runs=1"; echo "load=3"; echo "warmup=1"; echo "exampleMeasTime=0.5" ;;
            smoke)     echo "runs=1"; echo "loads=$SMOKE_LOADS"; echo "smokeMeasTime=$SMOKE_MEAS" ;;
        esac
    } > "$ROOT/$exp/sweep.txt"
    START=$(date +%s)
    "jobs_$exp" | xargs -P "$JOBS" -L 1 bash -c 'one "$@"' _
    echo "wall_time_s=$(( $(date +%s) - START ))" >> "$ROOT/$exp/sweep.txt"
    n_csv=$(ls "$ROOT/$exp/raw" | grep -c '\.csv$' || true)
    n_jobs=$("jobs_$exp" | wc -l)
    echo "Raw results in $ROOT/$exp/raw ($n_csv runs)"
    if (( n_csv < n_jobs )); then
        echo "WARNING: $exp has $n_csv of $n_jobs runs. Call run.sh again to repeat the failed runs." >&2
    fi
done
