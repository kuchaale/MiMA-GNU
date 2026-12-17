#!/usr/bin/env bash
# Launch exactly one freshly staged member. Keep shards for independent checks.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
build=$(cd "${BUILD_DIR:-$here/../../MiMA/build-gnu}" && pwd)
cd "${1:?Supply the path to one staged run}"
test -f manifest.json && test -f INPUT/coupler.res || exit 1
test -x "$build/mima.x" && test -x "$build/mppnccombine" || exit 1
if [[ -e model.log || -e atmos.nc || -e RESTART/coupler.res ]]; then
    echo "This directory has already been used." >&2
    exit 1
fi
python3 - "$here" <<'PY'
import sys
sys.path.insert(0,sys.argv[1])
from hthh import *
info = json.loads(Path("manifest.json").read_text())
for name, expected in info["sha256"].items():
    require(sha(Path(name)) == expected, f"Input changed: {name}")
year_bytes = 12 * 128 * 64 * (40 * 5 + 6) * 4
need = 2 * year_bytes * info["days"] / 360 + 500_000_000
require(shutil.disk_usage(".").free > need, "Insufficient space for output and merge")
print(info["arm"], "restart", info["restart"], "days", info["days"])
PY
ulimit -s unlimited
export OMP_NUM_THREADS=1
sha256sum "$build/mima.x" "$build/mppnccombine" > binaries.sha256
set -C
mpiexec -n 4 "$build/mima.x" > model.log 2>&1 || { tail -50 model.log >&2; exit 1; }
if [[ ! -e atmos.nc ]]; then
    "$build/mppnccombine" atmos.nc atmos.nc.????
fi
python3 "$here/hthh.py" check . | tee checks.txt
sha256sum atmos.nc RESTART/* > output.sha256
grep -E 'Total runtime|Main loop|Memory HiWaterMark' model.log
