# Hunga Tonga experiment with WACCM water vapour and ozone

**Status** — A matched two-day CTRL and 125 Tg pilot passed on four MPI processes. Short pilot and performance tests have been run. The monthly stream, year boundaries, original author code equivalence, decadal stability and agreement with the published results remain unverified.

[Jucker, Lucas and Dutta (2024)](https://doi.org/10.1175/JCLI-D-23-0437.1) prescribed monthly WACCM gases in MiMA radiation. Moist dynamics remain interactive. The 125 Tg injection belongs to the source WACCM experiment. Do not inject a second pulse into MiMA. Use T42, 128 × 64 points, 40 levels, a 360-day calendar, 600 s steps, full-longitude RRTMG, 390 ppm CO₂ and a 1370 W/m² solar constant. The author-supplied SH benchmark namelists set the surface, ocean heat transport, topography and gravity-wave drag.

## Inputs and provenance

Obtain the uncompressed author archive separately. Keep it and the run directories outside Git. The archive is needed even if you have the public analysis datasets. For each restart N the model date is 1 January of year N+2. Read it from RESTART/coupler.res. For example, 0029 starts year 31 after spin-up and 0037 starts year 39. The local pilot used 0037. Its forcing histories refer to 0039.

- Both bench_SH_fix_ctrl and bench_SH_fix_125Tg provide a namelist and a navy_topography.data directory with two NetCDF files.
- CTRL provides q_init.nc and o3_init.nc. The 12 records are a repeating WACCM F2000 cycle.
- Each restarts/restart_NNNN.tar supplies six NetCDF state files, coupler.res and member-specific q_pert.nc and o3_pert.nc under RESTART. Copy the state into INPUT. Create an empty RESTART for output. Use the gases associated with that exact restart. The 144 monthly records bracket the 120-month experiment. Retain the padding and absolute dates.
- The [WACCM analysis archive](https://doi.org/10.5061/dryad.gxd2547v6) contains 241.88 GB of postprocessed products. It is unnecessary for running these prepared inputs. Use [MiMA output](https://doi.org/10.5061/dryad.sbcc2frfx) and [analysis code](https://doi.org/10.5061/dryad.0zpc8675t) for comparison.

## Reproduce the pilot

Start from a fresh clone of this branch. Follow the [GNU toolchain instructions](../../README.md) first. Use Bash, Python 3.9+, NumPy and netCDF4. The pilot used GNU Fortran 9.3, Open MPI 4.1.0, Python 3.9.2, NumPy 1.19.5 and netCDF4 1.5.5.1. The source pin is mjucker/MiMA at 18d30f29bff2e413896d89d483655863e9c061c1. The baseline GNU wrapper is b4cb23e00fa0dd1766e3d1765823d983c4f96e69. Existing baseline experiments can continue to use an unmodified build.

```bash
git clone -b codex/hthh-waccm-reproduction https://github.com/kuchaale/MiMA-GNU.git
cd MiMA-GNU
git rev-parse HEAD
E=$PWD/experiments/hthh
./prepare.sh
git -C MiMA apply --check "$E/forcing.patch"
git -C MiMA apply "$E/forcing.patch"
./build-gnu.sh
# Set these to the archive and a new output directory on your filesystem.
A=/path/to/hthh_mima.tar
D=/path/to/new-output
mkdir -p "$D"
sha256sum "$A" > "$D/archive.sha256"
python3 "$E/hthh.py" inventory "$A"
```

Inventory returns a nonzero status if any requested ID from 0029 through 0058 is missing. It checks nested file names, byte extent and start dates. Record any shortfall. For a partial archive only stage individually verified complete entries. Never fill gaps by repeating another member. A structural check cannot replace a checksum from the sender.

```bash
set -e
for arm in ctrl both; do
    run="$D/pilot-0037-$arm"
    python3 "$E/hthh.py" stage "$A" 37 "$arm" pilot "$run"
    bash "$E/run.sh" "$run"
    (cd "$run" && sha256sum -c output.sha256)
done
python3 "$E/compare.py" "$D/pilot-0037-ctrl" "$D/pilot-0037-both"
```

Staging reads selected regular files directly from the tar into a fresh directory. It checks grid, pressure units, dates, finite values and gas ranges, keeps the original namelist, and records SHA-256 hashes. The launcher checks those hashes, sets unlimited stack and one thread per MPI rank, launches four ranks, merges with mppnccombine, and retains the tiles. Output checks include end date, restart presence, record count, time bounds, field shapes and finite values. The pair check matches initial state, topography and tables and requires differences in q_rad, ozone and outgoing longwave radiation. A failed stage or launch should be investigated and retried in a fresh directory.

## Changes and scientific checks

- The baseline supports both external gases but looks up fields by file stem. The optional [source patch](forcing.patch) accepts h2o_name and ozone_name, selects q and o3 explicitly, and adds q_rad after the humidity floor. The original source and standard GNU patch remain separate. The published authors' exact code revision is unknown.
- The date-only perturbation epoch is interpreted as midnight. The patch treats 33-day gaps as contiguous because the archived month centres include 27–33 day intervals. This changes the gap threshold for this build. No field or timestamp is resampled. The baseline ignores the month/day in year-zero climatology epochs and uses the numeric offsets 0, 30, …, 330 modulo the year. The CTRL metadata says 15 January. Confirm the intended phase with the authors before production. An alternative midmonth phase would be a separate sensitivity test.
- The staged namelist corrects spectral_init_cont_nml to spectral_init_cond_nml and writes gulf_k as integer 4. GNU Fortran rejected 4.0 with IOSTAT 5010. Preserve dt_rad and dt_rad_avg at 4500 s. The elapsed-time test on a 600 s step gives an effective 4800 s interval, with the original 4500 s solar averaging window. Confirm the author branch used the same scheduling.
- q is specific humidity in kg/kg. o3 is mass mixing ratio. CTRL ozone lacks a units attribute but its history records conversion by 48/29, also present in the perturbation history. Avoid converting twice. The compiled nomcica shortwave and longwave routines convert internally. Check q_rad independently of the model tracer sphum.
- The archive lacks an author diagnostic table. This workflow uses the GNU tracer table and writes means of temp, ucomp, sphum, q_rad, ozone, ps, t_surf, precip, olr, flux_sw and flux_lw. Pilot records are daily. Longer modes write 30-day means. Surface fluxes cannot substitute for the downward 200 hPa radiative flux diagnostics in Dryad. Reproducing those products requires additional radiation outputs. Monthly means also omit daily variability and extremes.

## Run design after the pilot

First stage a matched month with duration `month` in new directories, check both logs, verify a 30-day average and compare with the reference products. Test an annual transition, continuation and the climatology phase before committing the full allocation. Do not concatenate the pilot into a production run.

| Arm | Radiation humidity | Radiation ozone |
|---|---|---|
| ctrl | q_init | o3_init |
| both | q_pert | o3_pert |
| wv | q_pert | o3_init |
| o3 | q_init | o3_pert |

The two single-gas cases are derived by changing only the other gas back to CTRL. Their inputs were staged for testing. They have not been integrated. Reuse an identical CTRL only after checking the member mapping for each published experiment.

**Matched design.** Use duration `decade` for both arms from each restart. This overrides the one-year CTRL duration and preserves the 3600-day perturbation duration. A one-year CTRL restart alone cannot provide ten paired lead years. Example for one pair after choosing a destination and confirming the budget:

```bash
for arm in ctrl both; do
    run="$D/0037-$arm"
    python3 "$E/hthh.py" stage "$A" 37 "$arm" decade "$run"
    bash "$E/run.sh" "$run"
done
python3 "$E/compare.py" "$D/0037-ctrl" "$D/0037-both"
```

**Continuous design.** Stage one 14400-day CTRL from 0029 and a separate decade of `both` for each selected ID. The staging command below prepares only the control.

```bash
python3 "$E/hthh.py" stage "$A" 29 ctrl control40 "$D/ctrl-31-70"
```

Launch that directory with the same run.sh. From 480 CTRL months, use zero-based slice `[12*(N-29):12*(N-29)+120]` for restart N. For 30 starts use years 31–40 through 60–69. Year 70 is spare. Forty years permit 31 windows. The windows overlap, and trajectory drift from the supplied states can affect pairing. A monolithic 40-year job only checkpoints at the end. Confirm large-file merging on the target filesystem and test segmented restart equivalence before using segments for resilience.

**Member count and verification.** The paper's statistical methods describe 29 members. The requested 30 pairs are a separate planning scenario. Check actual member coordinates in the Dryad MiMA files and the author archive before selecting IDs. Do not silently drop a particular ID. Align lead months before computing perturbation minus CTRL. Compare the surface temperature and precipitation anomalies for years 3–7 by season with bench_SH_fix_125Tg products, matching DJF boundaries, units, averaging and masks to Part 1. Convert precipitation from kg m⁻² s⁻¹ to mm/day by multiplying by 86400. Reproduce the two-sided test on member differences and report the overlap dependence of rolling controls. A two-day radiation response cannot establish the climate signal.

## Timing and capacity

For the later tests on the same host, see [single-member scaling](MPI-scaling.md), [concurrent ensemble throughput](THROUGHPUT.md) and [30-minute temperature tests](SUSTAINED.md). The estimates below describe the original four-rank pilot.

A Ryzen 5 3600 with six physical cores, four MPI ranks and one OpenMP thread per rank ran the two cases sequentially. The 0037 pilot advanced from 0039-01-01 to 0039-01-03, 288 steps per arm. Main-loop seconds were 54.462 for CTRL and 54.754 for both. Multiply by 180 and divide by 3600 to obtain 2.72 and 2.74 hours per 360-day year. Peak reported memory was about 212 MB per rank. These are short extrapolations. Allow at least 20% extra time for planning, then update after longer tests. Running more concurrent jobs on the same host may increase contention.

| Scenario | Model years | Elapsed days | Monthly merged GB | Default daily merged GB |
|---|---:|---:|---:|---:|
| One 125 Tg decade | 10 | 1.14 | 0.81 | 14.9 |
| 30 perturbation decades only | 300 | 34.2 | 24.3 | 447 |
| 40-year CTRL only | 40 | 4.5 | 3.2 | 60 |
| 30 perturbations + continuous CTRL | 340 | 38.8 | 27.5 | 507 |
| 30 matched pairs | 600 | 68.3 | 48.6 | 894 |
| 29 perturbations + continuous CTRL | 330 | 37.6 | 26.7 | 492 |
| 29 matched pairs | 580 | 66.0 | 47.0 | 864 |

Decimal GB. Monthly payload per model year is 12 × 128 × 64 × (5 × 40 + 6) × 4 bytes, about 81 MB. Each pilot merged file was 13,507,588 bytes for two records. The stock GNU diagnostic table uses a different set of fields, about 1.49 GB/year measured in the reference run. Keeping the MPI tiles roughly doubles diagnostic storage. The entire input tar is expected to be near 30 GB for 30 bundles. Staged inputs cost about 1.009 GB per perturbation or 0.171 GB per control. End states cost 0.0765 GB per job. With the full archive, staged inputs, tiles, merged output and final states, plan for 118 GB continuous or 167 GB matched. Reserve about 145 or 205 GB including margin, before extra analyses or backups. With verified archival and removal of redundant tiles and staged copies after each job, 80 or 110 GB is a more economical working budget. The launcher never deletes them automatically.

## Later SOCOLv4 experiment

[The SOCOLv4 study, Appendix A1](https://acp.copernicus.org/articles/25/3623/2025/#sectionA1) describes ten members per arm with and without HT. Preserve that pairing and label the forcing change separately. Obtain absolute monthly three-dimensional H₂O and O₃ fields for both arms with native coordinates and pressure information. Zonal anomalies and percentage plots alone cannot supply them. Confirm available years and endpoint padding before choosing duration. Check wet versus dry mole fractions, humidity definition, ozone mass units and surface pressure before conversion. Regrid horizontal cells and pressure layers to the prepared gas convention, including bounds, and record the 360-day mapping. Check integrated anomalies, vertical profiles, seasonal phase and endpoint interpolation against the source. A chemistry-driven HT scenario may include aerosol effects in the supplied gas response. Prescribing those gases alone omits direct aerosol forcing. A SOCOLv4 converter requires the actual files and their metadata.
