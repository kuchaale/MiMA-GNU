#!/usr/bin/env bash
# Materialize the exact MiMA source version for the GNU port in a new directory.
set -euo pipefail
cd "$(dirname "$0")"
rev=18d30f29bff2e413896d89d483655863e9c061c1
source_repo=${MIMA_SOURCE:-https://github.com/mjucker/MiMA.git}
if [[ -e MiMA ]]; then
    echo "MiMA already exists. Leaving the existing checkout and runs untouched." >&2
    exit 1
fi
stage=$(mktemp -d .prepare.XXXXXXXX)
git init -q "$stage"
git -C "$stage" fetch --no-tags --depth=1 "$source_repo" "$rev"
git -C "$stage" checkout -q --detach "$rev"
git -C "$stage" apply --check ../MiMA-GNU.patch
git -C "$stage" apply ../MiMA-GNU.patch
mv "$stage" MiMA
printf '%s\n' "Prepared MiMA at $rev with the GNU changes."
