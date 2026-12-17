"""Small parallel HTHH benchmark for the 6-core, 12-thread Ryzen 5 3600."""
import argparse
import json
import os
from pathlib import Path
import re
import resource
import shutil
import signal
import subprocess as sp
import time

from hthh import ROOT, STATE, date, require

BUILD = ROOT / "MiMA/build-gnu"
LAYOUT = {
    "1x8": [[0, 1, 2, 3, 4, 5, 7, 6]],
    "2x2": [[0, 1], [3, 4]],
    "2x4": [[0, 1, 2, 6], [3, 4, 5, 9]],
    "3x2": [[0, 1], [2, 3], [4, 5]],
    "3x4": [[i, i+1, i+7, i+6] for i in [0, 2, 4]],
    "3x4-spread": [[0, 1, 8, 9], [2, 3, 10, 11], [4, 5, 6, 7]],
    "6x2-spread": [[i, 6 + (i // 3)*3 + (i+1)%3] for i in range(6)],
    "4x2": [[0, 1], [6, 2], [3, 4], [9, 5]],
    "6x2": [[i, i+6] for i in range(6)],
    "6x1": [[i] for i in range(6)],
    "12x1": [[i] for i in range(12)],
}
PIN = 'cpus=("$@"); exec taskset -c "${cpus[$OMPI_COMM_WORLD_RANK]}" "$0"'


def available():
    return int(re.search(r"MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text())[1]) // 1024


def temperature():
    for hw in Path("/sys/class/hwmon").glob("hwmon*"):
        if (hw/"name").read_text().strip() == "k10temp":
            return int((hw/"temp1_input").read_text()) / 1000
    return 0


def swaps():
    return {k: int(v) for k, v in re.findall(r"^(pswp\w+) (\d+)", Path("/proc/vmstat").read_text(), re.M)}


def prepare(template, dst, hours, ranks):
    m = json.loads((template / "manifest.json").read_text())
    require(m["days"] == 2 and m["arm"] == "both", "Expected a staged HTHH both pilot")
    require(m["restart"] == int(template.name), "Template index mismatch")
    dst.mkdir()
    (dst / "RESTART").mkdir()
    (dst / "INPUT").symlink_to((template / "INPUT").resolve(), target_is_directory=True)
    shutil.copyfile(template / "field_table", dst / "field_table")
    nml = (template / "input.nml").read_text()
    table = (template / "diag_table").read_text()
    require(re.search(r"(?m)^\s*days\s*=\s*2,", nml), "Check pilot duration")
    if ranks == 1:
        # A single domain needs 655360 words when writing the T42 restart.
        nml = re.sub(r"(domains_stack_size\s*=\s*)600000", r"\g<1>800000", nml)
    if hours == 8:
        nml = re.sub(r"(?m)^\s*days\s*=\s*2,", "   hours = 8,", nml)
        table = table.replace('"atmos", 1, "days"', '"atmos", 8, "hours"')
    (dst / "input.nml").write_text(nml)
    (dst / "diag_table").write_text(table)


def batch(root, label, name, hours, starts):
    maps = LAYOUT[name]
    folder = root / label / name
    folder.mkdir(parents=True, exist_ok=False)
    members = starts[:len(maps)]
    require(len(set(members)) == len(maps), "Need distinct templates")
    dirs = [folder / str(i) for i in members]
    for d in dirs:
        prepare(root / "templates" / d.name, d, hours, len(maps[0]))
    first = available()
    low = first
    initial = peak = temperature()
    swap = swaps()
    require(first > 1024 + len(maps) * {1: 520, 2: 610, 4: 850, 8: 1250}[len(maps[0])],
            f"Low available memory: {first} MiB")
    procs = []
    print(time.strftime("%T"), "starting", name, members, first, "MiB available", flush=True)
    start = time.monotonic()
    try:
        for d, cpus in zip(dirs, maps):
            cmd = ["mpiexec", "-n", str(len(cpus)), "--use-hwthread-cpus", "--bind-to", "none",
                   "bash", "-c", PIN, str(BUILD/"mima.x"), *map(str, cpus)]
            with (d/"model.log").open("xb") as log:
                procs.append(sp.Popen(cmd, cwd=d, stdout=log, stderr=sp.STDOUT, start_new_session=True))
        while any(p.poll() is None for p in procs):
            low = min(low, available())
            peak = max(peak, temperature())
            require(peak < 92, f"Benchmark temperature cutoff: {peak} C")
            require(low > 600, "Memory pressure")
            require(time.monotonic() - start < 900, "Pilot timed out")
            time.sleep(0.1)
        wall = time.monotonic() - start
        require(all(p.wait() == 0 for p in procs), "See individual model.log")
    finally:
        for p in procs:
            if p.poll() is None:
                os.killpg(p.pid, signal.SIGTERM)
    now = swaps()
    loops, totals, peaks = [], [], []
    for d, idx in zip(dirs, members):
        log = (d/"model.log").read_text()
        loops.append(float(re.search(r"^Main loop\s+[\d.]+\s+([\d.]+)", log, re.M)[1]))
        totals.append(float(re.search(r"^Total runtime\s+[\d.]+\s+([\d.]+)", log, re.M)[1]))
        peaks.append(float(re.search(r"Memory HiWaterMark\s+[\d.E+]+\s+([\d.E+]+)", log)[1]))
        end = date((d/"RESTART/coupler.res").read_text())
        require(end == [idx+2, 1, 1+hours//24, hours%24, 0, 0], str(end))
        for file in STATE:
            require((d/"RESTART"/file).stat().st_size > 0, file)
        if not (d/"atmos.nc").exists():
            tiles = sorted(d.glob("atmos.nc.????"))
            require(len(tiles) == len(maps[0]), "Unexpected shard count")
            sp.run([BUILD/"mppnccombine", "atmos.nc", *[p.name for p in tiles]], cwd=d, check=True)
    out = dict(layout=name, hours=hours, starts=members, cpus=maps, batch_seconds=wall,
               main_seconds=loops, total_seconds=totals, peak_rank_mb=peaks,
               start_tctl_c=initial or None, peak_tctl_c=peak or None,
               available_start_mib=first, available_min_mib=low,
               swap_pages={k: now[k]-swap[k] for k in swap},
               years_per_day=10*hours*len(maps)/max(loops),
               wall_years_per_day=10*hours*len(maps)/wall)
    (folder/"timing.json").write_text(json.dumps(out, indent=2)+"\n")
    print(time.strftime("%T"), json.dumps(out), flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("label")
    cli.add_argument("hours", type=int, choices=[8, 48])
    cli.add_argument("layouts", nargs="+", choices=LAYOUT)
    cli.add_argument("--starts", nargs="+", type=int, default=[37, 36, 35, 34, 33, 32, 31, 30, 40, 41, 42, 43])
    args = cli.parse_args()
    resource.setrlimit(resource.RLIMIT_STACK, (-1, -1))
    os.environ["OMP_NUM_THREADS"] = "1"
    failed = []
    for layout in args.layouts:
        if args.hours == 48:
            # Let this host cool between the longer batches, outside timing.
            wait_until = time.monotonic() + 180
            while temperature() > 55:
                require(time.monotonic() < wait_until, "Host still warm before benchmark")
                time.sleep(2)
        try:
            batch(args.root.resolve(), args.label, layout, args.hours, args.starts)
        except (ValueError, OSError, sp.CalledProcessError) as err:
            print("Failed", layout, err, flush=True)
            failed.append(layout)
            break
    if failed:
        raise SystemExit(f"Review unsuccessful layouts: {failed}")
