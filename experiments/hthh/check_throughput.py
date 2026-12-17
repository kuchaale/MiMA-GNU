"""Verify every completed throughput batch. Run after the last batch."""
import argparse
import csv
import json
from hashlib import sha256
from pathlib import Path

import netCDF4 as nc
import numpy as np

from hthh import FIELDS, STATE, date, require, sha


def verify(root, reference=None):
    rows = []
    fingerprints = {}
    seen = set()
    for path in sorted(root.glob("*/*/timing.json")):
        r = json.loads(path.read_text())
        group = path.parent
        h = r["hours"]
        n = len(r["starts"])
        ranks = len(r["cpus"][0])
        require(len(set(r["starts"])) == n, "Repeated start")
        require(len(set(sum(r["cpus"], []))) == ranks*n, "CPUs overlap")
        for idx in r["starts"]:
            template = root/"templates"/str(idx)
            d = group/str(idx)
            if idx not in seen:
                manifest = json.loads((template/"manifest.json").read_text())
                for file, digest in manifest["sha256"].items():
                    require(sha(template/file) == digest, f"Changed input {idx}/{file}")
                seen.add(idx)
            require((d/"INPUT").samefile(template/"INPUT"), "Wrong restart")
            end = date((d/"RESTART/coupler.res").read_text())
            require(end == [idx+2, 1, 1+h//24, h%24, 0, 0], str(end))
            for file in STATE:
                require((d/"RESTART"/file).stat().st_size > 0, file)
            with nc.Dataset(d/"atmos.nc") as data:
                edges = (idx+1)*360 + (np.arange(3) if h == 48 else np.array([0, h/24]))
                bounds = np.stack([edges[:-1], edges[1:]], axis=1)
                require(np.allclose(data["time_bounds"][:], bounds, rtol=0, atol=1e-8), "Bad bounds")
                require(np.allclose(data["time"][:], bounds.mean(axis=1), rtol=0, atol=1e-8), "Bad time")
                for name in sum(FIELDS.values(), []):
                    arr = data[name][:]
                    dims = (40, 64, 128) if name in ("temp", "ucomp", "sphum", "q_rad", "ozone") else (64, 128)
                    require(arr.shape == (len(edges)-1,) + dims, name)
                    require(not np.ma.is_masked(arr) and np.isfinite(arr).all(), name)
                    if name in ("q_rad", "ozone"):
                        require(0 <= arr.min() < arr.max() < 1, name)
                    key = (idx, h, name)
                    value = sha256(arr.tobytes()).hexdigest()
                    require(value == fingerprints.setdefault(key, value), f"Field differs: {d} {name}")
            if reference and h == 48 and idx == 37:
                with nc.Dataset(reference) as ref:
                    for name in sum(FIELDS.values(), []):
                        require(fingerprints[idx, h, name] == sha256(ref[name][:].tobytes()).hexdigest(),
                                f"Reference mismatch: {name}")
        rows.append(dict(test=group.parent.name, layout=r["layout"], model_hours_each=h,
                         members=n, ranks_each=ranks, starts=" ".join(map(str, r["starts"])),
                         seconds_to_last_exit=round(r["batch_seconds"], 3),
                         slowest_loop_s=max(r["main_seconds"]),
                         years_per_day_with_launch=round(r["wall_years_per_day"], 4),
                         years_per_day_main_loop=round(r["years_per_day"], 4),
                         peak_tctl_c=r.get("peak_tctl_c"), min_available_mib=r["available_min_mib"],
                         **r["swap_pages"]))
        print(group, "passed")
    require(rows, "No completed batches")
    with (root/"summary.csv").open("w") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    print(sum(r["members"] for r in rows), "jobs checked across", len(rows), "batches")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("--reference", type=Path, help="Four-rank pilot 0037 both atmos.nc")
    args = cli.parse_args()
    verify(args.root, args.reference)
