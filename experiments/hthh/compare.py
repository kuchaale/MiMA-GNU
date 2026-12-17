"""Check pairing, quantify changed fields and estimate single-job cost."""
import sys
import json
from pathlib import Path
import re
import netCDF4 as nc
import numpy as np
from hthh import STATE, require, FIELDS


def compare(control, perturbation):
    runs = [control, perturbation]
    a, b = [json.loads((d / "manifest.json").read_text()) for d in runs]
    require(a["arm"] == "ctrl" and b["arm"] == "both", "Expected ctrl then both")
    require(a["restart"] == b["restart"] and a["days"] == b["days"], "Different starts or lengths")
    for name in [f"INPUT/{s}" for s in STATE] + ["diag_table", "field_table"] + [
            s for s in a["sha256"] if s.startswith("INPUT/navy_")]:
        require(a["sha256"][name] == b["sha256"][name], name)
    hours = []
    for d in runs:
        log = (d / "model.log").read_text()
        seconds = float(re.search(r"^Main loop\s+([0-9.]+)", log, re.M)[1])
        hours.append(seconds / (10 * a["days"]))
    print("Main loop hours per 360-day year (CTRL, both)", *hours)
    for count, years in [(30, 40), (30, 300), (29, 40), (29, 290)]:
        print(count, "members and", years, "CTRL years:",
              round((hours[0]*years + 10*hours[1]*count)/24, 2), "days")
    with nc.Dataset(control / "atmos.nc") as c, nc.Dataset(perturbation / "atmos.nc") as p:
        for name in ["time", "time_bounds", "lat", "lon", "pfull"]:
            require(np.array_equal(c[name][:], p[name][:]), name)
        for names in FIELDS.values():
            for name in names:
                peak = 0.
                for j in range(len(c["time"])):
                    diff = p[name][j].astype("f8") - c[name][j]
                    peak = max(peak, np.max(np.abs(diff)))
                print(name, "max absolute difference", peak, c[name].units)
                if name in ("ozone", "q_rad", "olr"):
                    require(peak > 0, f"Identical {name}")


if __name__ == "__main__":
    compare(*map(Path, sys.argv[1:]))
