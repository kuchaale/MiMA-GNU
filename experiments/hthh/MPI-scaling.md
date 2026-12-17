# MiMA scaling on a Ryzen 5 3600

The eight-rank test cut elapsed integration time by **23.1%** versus the original four-rank pilot. This is a 1.30× throughput increase for one job. There was one timing sample per configuration. Only the eight-rank 125 Tg case was added in this comparison.

| Identical two-day experiment | Four ranks | Eight ranks |
|---|---:|---:|
| Latitude rows per rank | 16 | 8 |
| MiMA total seconds | 55.495 | 43.060 |
| Main-loop seconds, maximum | 54.754 | 42.091 |
| Estimated hours per 360-day year | 2.74 | 2.10 |
| Estimated hours per 10-year member | 27.38 | 21.05 |
| 30 perturbation decades, days | 34.2 | 26.3 |
| With 40-year CTRL, days | 38.8 | 29.8 |
| With 30 matched CTRL decades, days | 68.3 | 52.6 |

The four-rank totals use the measured CTRL timing. Eight-rank totals assume the same rate for CTRL as for the perturbation. Divide the two-day main-loop seconds by 20 for hours per 360-day year. These estimates omit staging, merging, downtime, and contention. A 20% planning margin gives roughly 36 or 63 days for the two complete designs. Output volume is effectively unchanged after merging. No production jobs were launched.

## Reproduction

Use the [pilot workflow](https://github.com/kuchaale/MiMA-GNU/tree/4d394655be5638071381e9db498d6662f38e9d74/experiments/hthh) at the linked commit. The four-rank baseline used its standard launcher and default Open MPI placement. The eight-rank benchmark used the same executable, the same 0037 initial conditions, both transient gases, 288 steps of 600 seconds and daily averages. Input hashes matched. The eight-rank run passed the output checks. Time bounds and coordinates agreed. Maximum absolute differences were zero across all saved values for temp, ucomp, sphum, ps, t_surf, precip, q_rad, ozone, olr, flux_sw and flux_lw. This does not establish equivalence of unsaved state or long integrations.

On this six-core host Linux CPU IDs 0–5 are on distinct physical cores and IDs 6–11 are their sibling threads. The source in src/atmos_spectral/tools/spec_mpp.f90 requires equal latitude partitions. Six and twelve MPI ranks fail this constraint for 64 rows. The eight-rank test places ranks 0 and 7 on the first core, 1 and 6 on the second and the four middle ranks on separate cores. Rank count and binding changed together. Check the CPU numbering before reusing this assignment elsewhere.

From the prepared repository root with A and D set as in the pilot guide, use a fresh directory. This is the placement tested on Open MPI 4.1.0.

```bash
set -euo pipefail
E=$PWD/experiments/hthh
build=$PWD/MiMA/build-gnu
run="$D/scale8-0037-both"
python3 "$E/hthh.py" stage "$A" 37 both pilot "$run"
cd "$run"
ulimit -s unlimited
export OMP_NUM_THREADS=1
mpiexec -n 8 --use-hwthread-cpus --bind-to none bash -c '
  cpus=(0 1 2 3 4 5 7 6)
  exec taskset -c "${cpus[$OMPI_COMM_WORLD_RANK]}" "$1"
' _ "$build/mima.x" > model.log 2>&1
"$build/mppnccombine" atmos.nc atmos.nc.????
python3 "$E/hthh.py" check .
grep -E 'Main loop|Total runtime' model.log
```

The existing run.sh continues to use four ranks. Repeat the comparison over a longer interval before fixing the production configuration. The short experiment covers only early January with a particular hemispheric radiation workload. Other seasons and concurrent jobs could change the relative speed.
