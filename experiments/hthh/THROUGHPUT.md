# Running multiple MiMA members on a Ryzen 5 3600

The [follow-up 30-minute test](SUSTAINED.md) found that 6 × 1 peaked at 91.375°C and 3 × 4 stopped after 104.85 seconds. The short trials below cover only the initial warm-up.

Three concurrent jobs with four MPI ranks each had the highest measured rate at **15.37 model years per day** over two simulated days. Only the 3 × 4 batch that started after several idle hours finished. Both other two-day attempts reached the benchmark cutoff. The rate excludes interrupted work and cooling time.

**For planning, use six one-rank jobs, each pinned to its own physical core.** Both groups finished, averaging 13.79 model years per day in the main loop, 21.9% above one eight-rank job. This reduces the estimate for 30 matched pairs by 9.5 days. The three two-rank jobs kept the peak temperature lower with less memory use. For one long continuous control, eight ranks on a single job still give the shortest tested time per member.

A one-rank job must use the larger domain buffer described below. Keep OMP_NUM_THREADS at 1. The test scripts use independent MPI launches and independent restart directories. The existing run.sh continues to use four ranks. Before a long campaign, check sustained temperatures, a monthly output interval and restart continuation. No host power or cooling settings were changed.

Across 18 completed batches, 62 simulations passed the output checks. Repeated inputs produced identical values for all 11 saved diagnostics at the same duration, including comparison against the original four-rank pilot for 0037. This checks short runs only.

## Two-day performance by layout

Throughput is the total number of 360-day model years per wall day. The two timing columns pool the model hours and elapsed seconds from completed batches. A temperature stop is reported separately. An interrupted job contributes no timing.

| Members × ranks each | Completed batches | Years/day including launch | Years/day in loop | Highest logged Tctl | Gain over 1 × 8 in loop |
|---|---:|---:|---:|---:|---:|
| 3 × 4 | 1 | 15.10 | 15.37 | 90.0°C | 35.8% |
| 6 × 1 | 2 | 13.70 | 13.79 | 88.9°C | 21.9% |
| 3 × 2 | 2 | 12.83 | 12.97 | 87.2°C | 14.6% |
| 1 × 8 | 2 | 10.95 | 11.32 | 87.9°C | 0.0% |

## Estimated elapsed days for 30 starts

| Members × ranks each | 30 perturbations | With separate 40-year CTRL | With 30 matched CTRL members | With matched CTRL and 20% margin |
|---|---:|---:|---:|---:|
| 3 × 4 | 19.5 | 23.0 | 39.0 | 46.8 |
| 6 × 1 | 21.8 | 25.3 | 43.5 | 52.2 |
| 3 × 2 | 23.1 | 26.7 | 46.3 | 55.5 |
| 1 × 8 | 26.5 | 30.0 | 53.0 | 63.6 |

These estimates use main-loop rates and assume equal CTRL and perturbation cost at each layout. The single continuous CTRL is budgeted as a separate eight-rank job. Each decade has 3600 days. Neither the 40-year CTRL nor the full ensemble was run. Merged diagnostic volume depends on the number of model years and fields. Allow extra scratch space for each concurrent job. A slower rate is possible with CPU contention, cooling pauses or frequent restarts.

## Individual two-day batches

| Trial | Members × ranks | Last exit (s) | Slowest loop (s) | Years/day in loop | Start → peak Tctl | Available RAM drop¹ |
|---|---|---:|---:|---:|---:|---:|
| repeat | 1 × 8 | 43.86 | 42.41 | 11.32 | 54.4 → 87.9°C | 0.94 GiB |
| verify | 1 × 8 | 43.85 | 42.43 | 11.31 | 54.8 → 87.6°C | 0.96 GiB |
| repeat | 3 × 2 | 111.00 | 109.81 | 13.11 | 55.0 → 87.2°C | 1.72 GiB |
| verify | 3 × 2 | 113.43 | 112.23 | 12.83 | 54.2 → 86.8°C | 1.74 GiB |
| cold | 3 × 4 | 95.37 | 93.67 | 15.37 | 39.2 → 90.0°C | 2.00 GiB |
| repeat | 6 × 1 | 213.16 | 211.87 | 13.59 | 54.1 → 88.8°C | 3.01 GiB |
| verify | 6 × 1 | 207.17 | 205.76 | 14.00 | 54.5 → 88.9°C | 3.00 GiB |

¹ Difference between available system memory at launch and the smallest value observed, including any other host activity. See [the complete CSV](throughput.csv) for the measurements. The two-day baseline uses the same eight-rank placement as the [single-job test](MPI-scaling.md).

## Eight-hour screen

| Members × ranks each | Placement | Years/day including launch | Years/day in loop |
|---|---|---:|---:|
| 3 × 4 | same-core pairs | 13.56 | 14.95 |
| 3 × 4 | same-core pairs | 13.24 | 14.52 |
| 3 × 4 | spread | 12.55 | 13.70 |
| 6 × 2 | spread | 12.63 | 13.22 |
| 6 × 2 | same-core pairs | 12.60 | 13.21 |
| 6 × 1 | standard | 12.14 | 12.55 |
| 3 × 2 | standard | 11.48 | 12.39 |
| 2 × 4 | standard | 10.47 | 11.73 |
| 1 × 8 | standard | 9.16 | 11.40 |
| 4 × 2 | standard | 10.44 | 11.02 |
| 2 × 2 | standard | 8.66 | 9.27 |

The two 3 × 4 same-core results are separate trials. The initial 48-hour repeat of that configuration reached the 92°C stop during day two. The 12 × 1 configuration reached it during the eight-hour test. Neither aborted measurement is ranked.

## How to read the measurements

Each job runs a separate MiMA process group in a new directory, with its own start date, WACCM q and O₃ fields, model state and output. All jobs use the same GNU executable, applied forcing patch, T42 grid, 40 levels, 600 s step, lonstep 1, and one OpenMP thread per MPI rank. The verify batches used restarts 0037, 0036, 0035, 0034, 0033, 0032. The repeat batches used 0031, 0030, 0040, 0041, 0042, 0043. Each batch took the first N starts from its list. The cold 3 × 4 trial used 0031, 0030 and 0040 after several idle hours. Its initial Tctl reading was 39.25°C. The warm trial repeated the verify starts at the usual 55°C start threshold. The arguments for that last batch were `"$D" warm 48 3x4`. Different members and host conditions can both affect timing.

The CPU was a Ryzen 5 3600 with six physical cores, two hardware threads per core, two three-core L3 groups and about 15.5 GiB RAM. Linux CPU i and i+6 share a physical core for i from 0 to 5. Each rank was pinned via taskset, using the order in [throughput.py](throughput.py). The regular 3×4 layout assigns two complete cores per job with CPU lists (0,1,7,6), (2,3,9,8), (4,5,11,10). In the spread variant each of those jobs uses four different cores and shares cores with other jobs. For 6×2, both ranks of one member share a core in the regular layout and use different cores within an L3 group in the spread layout.

**Timing.** The host launched all jobs in each batch together. Wall time starts before the first mpiexec launch and stops after the last exit, sampled every 0.1 seconds. It includes startup, model output and final restart writes. Directory preparation, input staging, cooling between tests, post-run tile merging and validation are outside this time. For a batch of N members advancing H simulated hours each, aggregate model years per wall day equal `10 × N × H / elapsed_seconds` under the 360-day calendar. The full-batch result uses measured wall time. The long-run estimate replaces that time with the slowest main-loop time reported by MiMA, including the integration's diagnostic writes. That avoids multiplying one-off launch and final checkpoint costs by thousands. This calculation assumes a barrier between batches. Continuously replenishing finished members may yield different results.

**Limits.** Small timing differences can reflect scheduling, temperature and member-to-member variability. Only early January in the combined 125 Tg experiment was measured. These are short workstation tests, with no attempt to set a fixed CPU frequency, change the fan curve or adjust kernel settings. Neither annual throughput nor stability over weeks is established. The 92°C limit is a conservative test stop chosen for this comparison. It is not a hardware rating. The monitor samples k10temp Tctl, available system RAM and system-wide swap counters. The first screen and alternate placements predate automatic temperature logging, so their CSV temperature entries are empty. Swap counters also include unrelated activity. The interrupted attempts have no valid throughput and are excluded from the completed-batch CSV.

## Reproduce the comparison

Follow the [pilot build and input instructions](README.md) with the optional forcing patch and Open MPI 4.1.0. Use a fresh directory on local storage. Check the host numbering with `lscpu -e=CPU,CORE,SOCKET` before using these CPU maps. The scripts use Linux, Bash, taskset, NumPy and netCDF4. This CPU layout is machine-specific. The timed launch only accepts the short pilot templates. It leaves the original four-rank run.sh and any production jobs alone.

```bash
set -e
E=$PWD/experiments/hthh
A=/path/to/hthh_mima.tar
D=/path/to/fresh-benchmark
mkdir -p "$D/templates"
for i in 37 36 35 34 33 32 31 30 40 41 42 43; do
    python3 "$E/hthh.py" stage "$A" "$i" both pilot "$D/templates/$i"
done
python3 "$E/throughput.py" "$D" screen 8 1x8 2x4 3x2 3x4 6x2 4x2 2x2
python3 "$E/throughput.py" "$D" placement 8 6x1 3x4-spread 6x2-spread 3x4
python3 "$E/throughput.py" "$D" verify 48 3x2 1x8 6x1
python3 "$E/throughput.py" "$D" repeat 48 6x1 3x2 1x8 --starts 31 30 40 41 42 43
python3 "$E/check_throughput.py" "$D"
```

Pass `--reference /path/to/pilot-0037-both/atmos.nc` to the final command to include the four-rank reference comparison. The 12×1 screen and 48-hour 3×4 attempts reached the temperature stop on this host and are omitted from the routine recipe. For the completed cold trial, the arguments after the benchmark script name were `"$D" cold 48 3x4 --starts 31 30 40`. The final script stops on a failed batch and permits up to three minutes to cool to 55°C before each 48-hour batch. Use a new label on a retry. The single-rank run initially failed while writing the restart because 600000 MPP stack words were insufficient. The retry sets domains_stack_size to 800000 for single-rank jobs. No physical parameter was changed.

The eight-hour runs cover 48 steps and output one mean. The two-day runs cover 288 steps and output two daily means. Each completed folder has timing.json, per-member logs, merged output and restart files. The checker verifies source checksums, restart dates and presence, output time bounds, field shapes, finite values and gas ranges. It compares all 11 diagnostic arrays for each repeated combination of restart and duration. Exact agreement of saved fields over these intervals does not establish bit-for-bit equivalence of unsaved state or long-term climate.
