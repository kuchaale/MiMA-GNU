# MiMA with GNU Fortran

Build the [Model of an idealized Moist Atmosphere](https://github.com/mjucker/MiMA) on Linux with GNU Fortran and GCC. This repository pins [upstream commit 18d30f2](https://github.com/mjucker/MiMA/tree/18d30f29bff2e413896d89d483655863e9c061c1) and keeps the [GNU compatibility changes](MiMA-GNU.patch) separate so you can review or reapply them.

## Reference run

The first 360-day run used four MPI processes and one OpenMP thread per process. MiMA ran 62,208 steps of 500 seconds on a T42 grid with 40 vertical levels and RRTM radiation. It completed in 1 hour 40 minutes. All 57 file and numerical checks passed.

[Six-page report](reference/MiMA-validation.pdf) · [Daily global means](reference/daily.csv) · [Checks and SHA-256 hashes](reference/checks.json) · [Model log](reference/model.log)

![First-year global surface temperature, precipitation, column water vapor and pressure](reference/01-global.png)

| Global annual mean | Value |
| --- | ---: |
| Surface temperature | 285.02 K |
| Precipitation | 2.492 mm/day |
| Column water vapor | 16.93 mm |
| Surface pressure | 971.83 hPa |

[Surface maps](reference/02-surface.png) · [Seasonal evolution](reference/03-season.png) · [Vertical structure](reference/04-atmosphere.png) · [Extremes](reference/05-extremes.png) · [Validation summary](reference/06-checks.png)

These results include adjustment from a dry, uniform initial atmosphere. They show internal consistency over one model year. Equilibration, agreement with an Intel build, observational accuracy and continuation from restart remain untested.

## Build and run

From the repository root on Debian or Ubuntu, install any missing dependencies and run the five-hour smoke test.

```bash
sudo apt-get install git build-essential gfortran cmake pkg-config \
    openmpi-bin libopenmpi-dev libnetcdf-dev libnetcdff-dev netcdf-bin
mpifort -show
./prepare.sh
./build-gnu.sh
./run-gnu.sh short
```

Check that the MPI wrapper uses gfortran. The preparation script downloads the pinned source and inputs into a new `MiMA/` directory and applies the patch. It leaves existing checkouts and experiments untouched. Run it once per clone. With a local Git checkout containing the pinned commit, use `MIMA_SOURCE=/absolute/path/to/checkout ./prepare.sh` for offline preparation.

The short run uses two ranks and 36 timesteps. Check the printed run directory for `model.log`, `RESTART/coupler.res` and the merged NetCDF files. The short run changes the duration and diagnostic cadence only in its own copy of the inputs.

## Reproduce the full year

Allow at least 4 GB of free disk space. Keep the individual MPI files for validation. Each invocation writes to a new run directory.

```bash
RANKS=4 ./run-gnu.sh full
```

Use the printed directory in place of `MiMA/run-full.XXXXXX` below. Run the Python commands in an environment with the packages listed in [validation/requirements.txt](validation/requirements.txt).

```bash
python3 -m pip install -r validation/requirements.txt
python3 validation/validate.py MiMA/run-full.XXXXXX
```

The validator expects the four-rank full-year experiment. It writes the report, figures, daily data and check results to `results/<run-directory>/`. The archived results in `reference/` remain untouched. Compare the summary metrics across machines. The file hashes identify the original files and may change with the environment.

The [namelist](reference/input.nml), [diagnostic table](reference/diag_table), [field table](reference/field_table) and [end date](reference/coupler.res) document the reference run. Builds, generated NetCDF files and restart arrays stay outside Git. The reference experiment used Debian 11, GNU Fortran 9.3, GCC 10.2, CMake 3.18.4, Open MPI 4.1.0 and netCDF-Fortran 4.5.3. GNU Fortran 10.2 also compiled the source. Legacy argument warnings remain.

## Attribution

See [MiMA’s original README and citation guidance](UPSTREAM.md), the [license](LICENSE.txt), and the [upstream setup guide](https://mjucker.github.io/MiMA/GettingStarted.html). MiMA, AM2 and RRTM/RRTMG retain their respective upstream notices and terms.
