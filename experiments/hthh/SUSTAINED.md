# MiMA temperature under sustained load

**Six single-rank members completed 30 minutes. Three four-rank members reached the 92°C test cutoff in 104.85 seconds.** Of the two configurations tested on 17 December 2026, only 6 × 1 demonstrated sustained throughput. Even that configuration came within 0.625°C of the chosen stop. Keep monitoring active for longer tests. This run does not establish stability over weeks.

| Members × ranks each | Elapsed | Start Tctl | First ≥90°C | Peak Tctl | Completed model hours | Observed model years per day |
|---|---:|---:|---:|---:|---:|---:|
| 6 × 1 | 30 min | 41.875°C | 259.81 s | 91.375°C | 2789 | 15.49 |
| 3 × 4 | 104.85 s | 42.000°C | 52.14 s | 92.000°C | 159 | 15.16 |

The two rate columns in the earlier short tests used different timing conventions. Here the last column covers the actual time observed including launch. The durations differ, so the two entries cannot rank sustained speed. Over the first 104.85 seconds, 3 × 4 logged 159 model hours and 6 × 1 logged 142. At that point 6 × 1 was at 85°C. The three four-rank members made more progress initially but stopped before reaching two minutes.

Over the final ten minutes of 6 × 1, Tctl averaged 90.87°C and the six assigned logical CPUs averaged 3.959 GHz. The host averaged 50.35% busy across twelve logical CPUs in that interval. All six physical cores were in use. For 3 × 4 the whole-run average was 99.66% busy. The minimum system-wide available memory was 7712 MiB for 6 × 1 and 8721 MiB for 3 × 4.

The six-member run used restarts 0037 through 0032 in descending order. After 168 seconds of cooling the three-member run used 0037, 0036 and 0035. The monitor recorded 17762 and 1032 samples respectively, with a maximum gap of 0.109 seconds. The summary checks each member's progress messages against its calendar and accumulated counts. This was a thermal test only.

## What was measured

Both tests used the same patched GNU executable as the short WACCM tests on a six-core Ryzen 5 3600. They ran the 125 Tg perturbation with both prescribed gases, T42, 40 levels, 600-second steps and daily diagnostic output. Each job used its own MPI launcher, directory and one OpenMP thread per rank. The six single-rank members used CPUs 0 through 5 in order. The three four-rank jobs used groups (0,1,7,6), (2,3,9,8) and (4,5,11,10). Logical CPUs i and i+6 share a physical core on this host. Single-rank runs use an MPP domains stack of 800000 words as in the [short benchmark](THROUGHPUT.md).

The runner checks the staged inputs and uses a fresh directory. It waits for Tctl to reach 42°C before each launch, allowing a start at or below 55°C after ten minutes of waiting. The monitor checks Tctl during execution and stops all jobs in the current layout at the first sample of at least 92°C or 1800 seconds, whichever comes first. The 92°C limit is a benchmark choice. No fan, power or frequency settings were changed. Runs are sequential with no concurrent layouts.

The 100-day namelist keeps every member active until the wall limit. The runner requests progress messages every simulated hour using print_interval and unbuffered GNU Fortran output. The hourly messages are checked against the model calendar. The test stops ongoing MPI processes, so the resulting partial NetCDFs must be excluded from scientific analysis and restart workflows. Only progress observed by the last sample counts.

The measured rate is 10 × total completed model hours / elapsed seconds, in 360-day model years per wall day. That includes MPI start-up. The last partial simulated hour of each member is omitted. Each test is one observation. Shorter windows give noisier results. The [earlier measurements](THROUGHPUT.md) timed complete two-day integrations and used the slowest main loop for the planning rate. Elapsed-time rates here cannot be used directly for campaign sizing when the run stops early.

## Reproduce

Use the [GNU build with WACCM forcing](README.md) and check the CPU numbering and k10temp sensor first. The runner assumes this host's topology and accessible scaling_cur_freq files. Choose a new output directory. With the same pilot templates already staged, reuse the directory containing templates and choose a new label in both commands.

```bash
set -e
E=$PWD/experiments/hthh
A=/path/to/hthh_mima.tar
D=/path/to/new-benchmark
mkdir -p "$D/templates"
for i in 37 36 35 34 33 32; do
    python3 "$E/hthh.py" stage "$A" "$i" both pilot "$D/templates/$i"
done
python3 "$E/sustained.py" "$D" sustained
python3 "$E/summarize_sustained.py" "$D/sustained"
```

See [the runner](sustained.py), [the consistency checks](summarize_sustained.py), [the test summary](sustained_summary.csv) and [the minute intervals](sustained_minutes.csv). The last interval can be shorter than a minute. Clock and temperature means are sample means. The runner stores the following under each layout directory.

- `cooldown.csv` records pre-launch Tctl at two-second intervals.
- `samples.csv` records the wall timestamp including UTC offset, monotonic elapsed time, Tctl in °C, system-wide CPU busy percentage, mean reported clock for assigned logical CPUs, system-wide available memory in MiB, swap pages since launch, total and per-member completed model hours, and per-CPU clock readings in MHz. The loop sleeps 0.1 seconds between checks. OS sensor updates may be slower. Identical consecutive readings are retained.
- `result.json` records the CPU map, start and peak Tctl, elapsed time, model hours by restart and the stop reason. Each member's model.log preserves progress.
- The temperature comes from Linux k10temp temp1_input with the Tctl label. Clocks come from scaling_cur_freq. CPU busy excludes idle and I/O wait in /proc/stat. Memory and swap use /proc/meminfo and /proc/vmstat. Counters include unrelated activity. These readings cannot by themselves establish thermal throttling.
