"""Time bounded thermal tests for the Ryzen 5 3600 on impr. Discard partial model output."""
import argparse
import csv
from datetime import datetime
import json
import os
from pathlib import Path
import re
import resource
import shutil
import signal
import subprocess as sp
import time

from throughput import BUILD, LAYOUT, PIN, available, prepare, swaps
from hthh import require, sha

CPU = Path("/sys/devices/system/cpu")
LIMIT = 92
SECONDS = 1800
IDS = [37, 36, 35, 34, 33, 32]


def sensor():
    for hw in Path("/sys/class/hwmon").glob("hwmon*"):
        if (hw/"name").read_text().strip() == "k10temp":
            require((hw/"temp1_label").read_text().strip() == "Tctl", "Wrong sensor")
            return hw/"temp1_input"
    raise RuntimeError("Missing k10temp")


def temperature(path):
    t = int(path.read_text()) / 1000
    require(0 < t < 130, "Invalid Tctl")
    return t


def counters():
    c = list(map(int, Path("/proc/stat").read_text().splitlines()[0].split()[1:9]))
    return sum(c), c[3] + c[4]


def stamp():
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def stop(procs):
    for p in procs:
        if p.poll() is None:
            try:
                os.killpg(p.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
    for p in procs:
        try:
            p.wait(timeout=5)
        except sp.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()


def run(root, dest, name, thermometer):
    cpus = LAYOUT[name]
    ids = IDS[:len(cpus)]
    active = sorted(sum(cpus, []))
    dest.mkdir()
    dirs = [dest/str(i) for i in ids]
    for d in dirs:
        prepare(root/"templates"/d.name, d, 48, len(cpus[0]))
        f = d/"input.nml"
        s = re.sub(r"(?m)^\s*days\s*=\s*2,", "   days = 100,", f.read_text())
        s = s.replace("&spectral_dynamics_nml", "&spectral_dynamics_nml\n   print_interval = 0, 3600,")
        require("days = 100," in s and "print_interval" in s, "Invalid template")
        f.write_text(s)
    require(available() > 5200 and shutil.disk_usage(dest).free > 10**10, "Memory or disk low")
    deadline = time.monotonic() + 600
    print(stamp(), "cooling before", name, flush=True)
    with (dest/"cooldown.csv").open("x", buffering=1) as f:
        print("timestamp,tctl_c", file=f)
        while True:
            temp = temperature(thermometer)
            print(stamp(), temp, sep=",", file=f)
            if temp <= 42 or (time.monotonic() >= deadline and temp <= 55):
                break
            require(time.monotonic() < deadline, "CPU still warm")
            time.sleep(2)
    procs = []
    peak = initial = temperature(thermometer)
    require(initial <= 55, "CPU warm")
    print(stamp(), name, initial, "C at launch", flush=True)
    prev, idle = counters()
    swap = swaps()
    status = "error"
    hours = [0]*len(ids)
    next_print = 30
    with (dest/"samples.csv").open("x", buffering=1) as out:
        writer = csv.writer(out)
        writer.writerow(["timestamp", "elapsed_s", "tctl_c", "cpu_busy_pct", "active_mean_mhz",
                         "available_mib", "swapin_pages", "swapout_pages", "model_hours"]
                        + [f"hours_{i}" for i in ids] + [f"cpu{i}_mhz" for i in active])
        start = time.monotonic()
        try:
            for d, group in zip(dirs, cpus):
                cmd = ["mpiexec", "-n", str(len(group)), "--use-hwthread-cpus", "--bind-to", "none",
                       "bash", "-c", PIN, str(BUILD/"mima.x"), *map(str, group)]
                with (d/"model.log").open("xb") as log:
                    procs.append(sp.Popen(cmd, cwd=d, stdout=log, stderr=sp.STDOUT, start_new_session=True))
            while True:
                t = temperature(thermometer)
                elapsed = time.monotonic() - start
                peak = max(t, peak)
                total, wait = counters()
                busy = round(100*(1-(wait-idle)/(total-prev)), 2) if total > prev else ""
                prev, idle = total, wait
                mhz = [int((CPU/f"cpu{i}/cpufreq/scaling_cur_freq").read_text())/1000 for i in active]
                mem, pages = available(), swaps()
                hours = [(d/"model.log").read_bytes().count(b"Integration completed through") for d in dirs]
                writer.writerow([stamp(), round(elapsed, 4), t, busy, round(sum(mhz)/len(mhz), 2),
                                 mem, pages["pswpin"]-swap["pswpin"], pages["pswpout"]-swap["pswpout"],
                                 sum(hours), *hours, *mhz])
                if t >= LIMIT:
                    status = "temperature cutoff"
                    break
                require(mem > 600, "Memory pressure")
                require(all(p.poll() is None for p in procs), "Unexpected MPI exit, check model logs")
                require(elapsed < 45 or min(hours) > 0, "No model progress")
                if elapsed >= SECONDS:
                    status = "duration reached"
                    break
                if elapsed >= next_print:
                    print(stamp(), name, round(elapsed), "s", t, "C, peak", peak, "C, hours", hours, flush=True)
                    next_print += 30
                time.sleep(min(0.1, SECONDS-elapsed))
        finally:
            stop(procs)
            info = dict(layout=name, starts=ids, cpus=cpus, start_tctl_c=initial, peak_tctl_c=peak,
                        status=status, elapsed_s=round(elapsed, 4) if 'elapsed' in locals() else None,
                        model_hours=hours, cutoff_c=LIMIT, target_s=SECONDS)
            (dest/"result.json").write_text(json.dumps(info, indent=2)+"\n")
            print(stamp(), info, flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("label")
    args = cli.parse_args()
    root = args.root.resolve()
    require(re.fullmatch(r"[a-z0-9_-]+", args.label), "Bad label")
    dest = root/args.label
    dest.mkdir()
    resource.setrlimit(resource.RLIMIT_STACK, (-1, -1))
    os.environ.update(OMP_NUM_THREADS="1", GFORTRAN_UNBUFFERED_ALL="1")
    for i in range(6):
        require((CPU/f"cpu{i}/topology/thread_siblings_list").read_text().strip() == f"{i},{i+6}", "Check topology")
    path = sensor()
    print(stamp(), path, "validating inputs", flush=True)
    for idx in IDS:
        directory = root/"templates"/str(idx)
        for file, digest in json.loads((directory/"manifest.json").read_text())["sha256"].items():
            require(sha(directory/file) == digest, f"Changed input {idx}/{file}")
    (dest/"binary.sha256").write_text(sha(BUILD/"mima.x")+"  mima.x\n")
    for layout in ("6x1", "3x4"):
        run(root, dest/layout, layout, path)
