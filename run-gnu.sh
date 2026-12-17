#!/usr/bin/env bash
# Run from a fresh directory so existing output and source inputs stay intact.
set -euo pipefail
root=$(cd "$(dirname "$0")/MiMA" && pwd)
build=$(cd "${BUILD_DIR:-$root/build-gnu}" && pwd)
ranks=${RANKS:-2}
mode=${1:-short}
case "$mode" in
    short|full) ;;
    *) echo "Usage: $0 [short|full]" >&2; exit 2 ;;
esac
test -x "$build/mima.x" || { echo "Build mima.x first" >&2; exit 1; }
run=$(mktemp -d "$root/run-$mode.XXXXXX")
echo "Run directory: $run"
cp -R "$root/input/." "$run/"
cd "$run"
mkdir RESTART
if [[ $mode == short ]]; then
    # Five hours is exactly 36 original timesteps and four radiation intervals.
    sed -i -E 's/^[[:space:]]*days[[:space:]]*=[[:space:]]*360,/   hours = 5,/' input.nml
    grep -q '^   hours = 5,' input.nml || { echo "Unexpected input.nml" >&2; exit 1; }
    sed -i 's/24, "hours"/5, "hours"/g' diag_table
fi
# OpenMP puts large Fortran arrays on the stack.
ulimit -s unlimited
export OMP_NUM_THREADS=1
if ! mpiexec -n "$ranks" "$build/mima.x" >model.log 2>&1; then
    tail -40 model.log >&2
    exit 1
fi
for base in atmos_daily atmos_avg atmos_davg atmos_dext; do
    if [[ -f $base.nc.0000 && ! -f $base.nc ]]; then
        "$build/mppnccombine" "$base.nc" "$base.nc."*
    fi
done
ncdump -h atmos_avg.nc > atmos_avg.header
ls -lh atmos*.nc
