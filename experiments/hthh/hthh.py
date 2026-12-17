"""Inspect the author's uncompressed archive, stage a single run, or verify its output."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import tarfile

import netCDF4 as nc
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STATE = ["coupler.res"] + [f"{s}.res.nc" for s in (
    "atmos_coupled", "atmosphere", "physics_driver", "simple_surface",
    "spectral_dynamics", "spectral_physics")]
GASES = {"ctrl": ("init", "init"), "both": ("pert", "pert"),
         "wv": ("pert", "init"), "o3": ("init", "pert")}
FIELDS = {"dynamics": ["temp", "ucomp", "sphum", "ps"],
          "simple_surface": ["t_surf"], "moist": ["precip"],
          "rrtm_radiation": ["q_rad", "ozone", "olr", "flux_sw", "flux_lw"]}


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024**2), b""):
            digest.update(chunk)
    return digest.hexdigest()


def date(data):
    lines = data.splitlines()
    require(lines[0].split()[0] == "1", "Expected 360-day calendar")
    return list(map(int, lines[2].split()[:6]))


def members(archive, size):
    for entry in archive:
        if entry.offset_data + entry.size > size:
            print("Truncated entry excluded:", entry.name)
            return
        if entry.isfile():
            yield entry


def inspect_restart(inner, idx):
    files = {f.name: f for f in inner if f.isfile()}
    for name in STATE + ["q_pert.nc", "o3_pert.nc"]:
        require("RESTART/" + name in files, f"Missing {name} in {idx}")
    start = date(inner.extractfile(files["RESTART/coupler.res"]).read().decode())
    require(start == [idx + 2, 1, 1, 0, 0, 0], f"Wrong start for {idx}: {start}")
    return files


def inventory(path):
    good = []
    with tarfile.open(path, "r:") as outer:
        for entry in members(outer, path.stat().st_size):
            match = re.fullmatch(r"restarts/restart_(\d{4})\.tar", entry.name)
            if match:
                idx = int(match[1])
                require(idx not in good, "Duplicate restart")
                with tarfile.open(fileobj=outer.extractfile(entry), mode="r:") as inner:
                    inspect_restart(inner, idx)
                good.append(idx)
    print("Complete restart payloads with expected names and dates:", sorted(good))
    absent = sorted(set(range(29, 59)) - set(good))
    print("Missing from proposed 0029..0058:", absent)
    return int(bool(absent))


def copy_member(archive, entry, dest):
    require(entry.isfile(), f"Not a regular file: {entry.name}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with archive.extractfile(entry) as src, dest.open("xb") as out:
        shutil.copyfileobj(src, out, length=1024**2)
    require(dest.stat().st_size == entry.size, f"Incomplete: {dest}")


def gas_check(file, species, kind, idx):
    with nc.Dataset(file) as data:
        v = data[species]
        t = data["time"]
        require(t.calendar == "360", f"Calendar: {file}")
        require(v.dimensions == ("time", "pfull", "lat", "lon"), f"Axes: {file}")
        require(v.shape[1:] == (29, 95, 144), f"Grid: {file}")
        for key in ["pfull", "phalf", "lat", "lon", "latb", "lonb"]:
            require(np.all(np.diff(data[key][:]) > 0), f"Ordering: {key}")
        require(data["pfull"].units == data["phalf"].units == "hPa", "Pressure units")
        if kind == "init":
            require(t.units == "days since 0000-01-15 00:00:00" and
                    np.array_equal(t[:], np.arange(0, 360, 30)), "Unexpected CTRL dates")
        else:
            start = (idx + 1) * 360
            require(t.units.startswith("days since 0001-01-01") and len(t) == 144 and
                    t[0] < start and t[-1] > start + 3600 and
                    np.all((np.diff(t[:]) >= 27) & (np.diff(t[:]) <= 33)), "Forcing dates")
        require(getattr(v, "units", "") == "kg/kg" or
                (species == "o3" and kind == "init" and "48.0*o3/29.0" in data.history),
                f"Check mass units: {file}")
        low, high = np.inf, -np.inf
        for j in range(0, len(t), 6):
            a = v[j:j+6]
            require(not np.ma.is_masked(a) and np.isfinite(a).all(), f"Missing data: {file}")
            low, high = min(low, a.min()), max(high, a.max())
        require(0 <= low < high < 1, f"Range: {file}")
        return dict(first=float(t[0]), last=float(t[-1]), records=len(t),
                    minimum=float(low), maximum=float(high), units=t.units)


def stage(args):
    idx, arm, run = args.restart, args.arm, args.out
    days = {"pilot": 2, "month": 30, "decade": 3600, "control40": 14400}[args.duration]
    if days == 14400:
        require((idx, arm) == (29, "ctrl"), "40-year control starts at 0029")
    run.mkdir(parents=True, exist_ok=False)
    inp = run / "INPUT"
    (run / "RESTART").mkdir()
    want = dict(zip(("q", "o3"), GASES[arm]))
    base = "bench_SH_fix_" + ("ctrl" if arm == "ctrl" else "125Tg")
    paths = {f"{base}/{base}.nml": run / "original.nml"}
    for topo in ("navy_topography.data.nc", "navy_pctwater.data.nc"):
        name = "INPUT/navy_topography.data/" + topo
        paths[f"{base}/{name}"] = run / name
    for gas, kind in want.items():
        if kind == "init":
            paths[f"bench_SH_fix_ctrl/INPUT/{gas}_init.nc"] = inp / f"{gas}_init.nc"
    found = False
    with tarfile.open(args.archive, "r:") as outer:
        for entry in members(outer, args.archive.stat().st_size):
            if entry.name in paths:
                copy_member(outer, entry, paths.pop(entry.name))
            if entry.name == f"restarts/restart_{idx:04d}.tar":
                with tarfile.open(fileobj=outer.extractfile(entry), mode="r:") as inner:
                    files = inspect_restart(inner, idx)
                    for name in STATE + [f"{g}_pert.nc" for g in want if want[g] == "pert"]:
                        copy_member(inner, files["RESTART/" + name], inp / name)
                found = True
            if found and not paths:
                break
    require(found and not paths, f"Missing or incomplete restart {idx} or inputs {list(paths)}")
    gases = {g: gas_check(inp / f"{g}_{k}.nc", g, k, idx) for g, k in want.items()}
    if want["q"] == want["o3"]:
        with nc.Dataset(inp / f"q_{want['q']}.nc") as q, nc.Dataset(inp / f"o3_{want['o3']}.nc") as ozone:
            for axis in ("time", "pfull", "phalf", "lon", "lonb", "lat", "latb"):
                require(np.array_equal(q[axis][:], ozone[axis][:]), f"Different axes: {axis}")
    text = (run / "original.nml").read_text().replace("spectral_init_cont_nml", "spectral_init_cond_nml")
    text = re.sub(r"(?m)^(\s*gulf_k\s*=\s*)4\.0,", r"\g<1>4,", text)
    text, count = re.subn(r"(?m)^(\s*days\s*=\s*)\d+,", rf"\g<1>{days},", text)
    require(count == 1, "Duration edit failed")
    for gas, kind in want.items():
        text = text.replace(f"'{gas}_pert'", f"'{gas}_{kind}'")
        require(f"'{gas}_{kind}'" in text, "Check forcing names")
    (run / "input.nml").write_text(text)
    shutil.copyfile(ROOT / "reference/field_table", run / "field_table")
    interval = 1 if days == 2 else 30
    rows = ['"MiMA HTHH"', '0001 1 1 0 0 0',
            f'"atmos", {interval}, "days", 1, "days", "time",']
    for module, names in FIELDS.items():
        for name in names:
            rows.append(f'"{module}", "{name}", "{name}", "atmos", "all", .true., "none", 2,')
    (run / "diag_table").write_text("\n".join(rows) + "\n")
    hashes = {str(f.relative_to(run)): sha(f) for f in sorted(run.rglob("*")) if f.is_file()}
    info = dict(restart=idx, arm=arm, days=days, interval=interval, gases=gases, sha256=hashes)
    (run / "manifest.json").write_text(json.dumps(info, indent=2) + "\n")
    print(f"Prepared {run} for {days} days from year {idx+2}. No MPI launched.")


def check(run):
    meta = json.loads((run / "manifest.json").read_text())
    days, idx = meta["days"], meta["restart"]
    end = date((run / "RESTART/coupler.res").read_text())
    require(end == [idx+2+days//360, 1, 1+days%360, 0, 0, 0], f"End date: {end}")
    for name in STATE:
        require((run / "RESTART" / name).stat().st_size > 0, name)
    with nc.Dataset(run / "atmos.nc") as data:
        require(len(data["time"]) == days // meta["interval"], "Record count")
        edges = (idx + 1) * 360 + np.arange(0, days + 1, meta["interval"])
        require(np.array_equal(data["time_bounds"][:], np.stack([edges[:-1], edges[1:]], axis=1)),
                "Time bounds")
        require(np.array_equal(data["time"][:], edges[:-1] + meta["interval"]/2), "Time centres")
        for names in FIELDS.values():
            for name in names:
                v = data[name]
                vertical = name in ("temp", "ucomp", "sphum", "ozone", "q_rad")
                require(v.shape[1:] == ((40, 64, 128) if vertical else (64, 128)), name)
                lo, hi = np.inf, -np.inf
                for j in range(0, len(v), 12):
                    a = v[j:j+12]
                    require(not np.ma.is_masked(a) and np.isfinite(a).all(), name)
                    lo, hi = min(lo, a.min()), max(hi, a.max())
                if name in ("ozone", "q_rad"):
                    require(0 <= lo < hi < 1, f"Bad gas: {name}")
                print(name, v.shape, lo, hi)
    print("Verified", run, end)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="action", required=True)
    commands.add_parser("inventory").add_argument("archive", type=Path)
    prepare = commands.add_parser("stage")
    prepare.add_argument("archive", type=Path)
    prepare.add_argument("restart", type=int)
    prepare.add_argument("arm", choices=GASES)
    prepare.add_argument("duration", choices=["pilot", "month", "decade", "control40"])
    prepare.add_argument("out", type=Path)
    commands.add_parser("check").add_argument("out", type=Path)
    args = cli.parse_args()
    if args.action == "inventory":
        raise SystemExit(inventory(args.archive))
    if args.action == "stage":
        stage(args)
    else:
        check(args.out)
