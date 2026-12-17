#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "$0")/MiMA" && pwd)
build=${BUILD_DIR:-$root/build-gnu}
# Use the MPI wrapper so the compiler sees the matching Fortran module paths.
cmake -S "$root" -B "$build" \
    -DCMAKE_Fortran_COMPILER=mpifort -DCMAKE_C_COMPILER=gcc \
    -DCMAKE_BUILD_TYPE=Release -DCMAKE_Fortran_FLAGS_RELEASE=-O2
cmake --build "$build" --parallel "${JOBS:-4}"
