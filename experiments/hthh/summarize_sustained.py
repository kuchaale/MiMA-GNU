"""Check samples against MiMA progress messages and summarize timed thermal tests."""
import argparse
import csv
from datetime import datetime
import json
from pathlib import Path
import re
from statistics import mean, median

from hthh import require


def write_csv(path, rows):
    with path.open("w", newline="") as out:
        writer = csv.DictWriter(out, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def check(folder):
    run = json.loads((folder/"result.json").read_text())
    with (folder/"samples.csv").open() as f:
        rows = list(csv.DictReader(f))
    require(run["status"] in ("temperature cutoff", "duration reached"), "Failed launch")
    times = [float(r["elapsed_s"]) for r in rows]
    temps = [float(r["tctl_c"]) for r in rows]
    dt = [b-a for a,b in zip(times, times[1:])]
    require(min(dt) > 0 and times[-1] == run["elapsed_s"], "Inconsistent elapsed time")
    require(max(temps + [run["start_tctl_c"]]) == run["peak_tctl_c"], "Peak mismatch")
    require(max(temps[:-1]) < run["cutoff_c"], "Missed cutoff")
    if run["status"] == "temperature cutoff":
        require(temps[-1] >= run["cutoff_c"], "Cutoff missing")
    else:
        require(times[-1] >= run["target_s"], "Incomplete duration")
    for row in rows:
        require(datetime.fromisoformat(row["timestamp"]).tzinfo is not None, "Missing offset")
        require(sum(int(row[f"hours_{i}"]) for i in run["starts"]) == int(row["model_hours"]), "Bad work count")
    for i, count in zip(run["starts"], run["model_hours"]):
        sequence = [int(r[f"hours_{i}"]) for r in rows]
        require(sequence == sorted(sequence) and sequence[-1] == count, "Inconsistent progress")
        log = (folder/str(i)/"model.log").read_text(errors="replace")
        entries = re.findall(r"Integration completed through\s+(\d+)\s+(\w+)\s+(\d+)\s+(\d+):\s*(\d+):\s*(\d+)", log)
        require(len(entries) >= count > 0, "Missing progress")
        for h, (year, month, day, hour, minute, second) in enumerate(entries[:count], 1):
            month_num = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split().index(month)
            require(int(year) == i+2 and (month_num*30 + int(day)-1)*24+int(hour) == h
                    and int(minute) == int(second) == 0, "Incorrect model hour")
    return run, rows, times, temps, dt


def stats(folder):
    run, rows, times, temps, dt = check(folder)
    seconds = times[-1]
    hours = int(rows[-1]["model_hours"])
    summary = dict(layout=run["layout"], status=run["status"], elapsed_s=seconds,
                   samples=len(rows), median_gap_s=round(median(dt), 4), max_gap_s=round(max(dt), 4),
                   start_c=run["start_tctl_c"], peak_c=run["peak_tctl_c"], end_c=temps[-1],
                   first_90_s=next((x for x,t in zip(times, temps) if t >= 90), ""),
                   last_30s_mean_c=round(mean(t for x,t in zip(times, temps) if x >= seconds-30), 3),
                   min_available_mib=min(int(r["available_mib"]) for r in rows),
                   model_hours=hours, observed_years_per_day=round(hours*10/seconds, 3))
    intervals = []
    pos, previous, work = 0, 0, 0
    while pos < len(rows):
        begin = pos
        boundary = 60*(1+len(intervals))
        while pos < len(rows) and times[pos] <= boundary:
            pos += 1
        if pos == len(rows)-1 and times[-1]-boundary < 0.5:
            pos += 1
        require(pos > begin, "Empty minute")
        block = rows[begin:pos]
        end = times[pos-1]
        total = int(block[-1]["model_hours"])
        intervals.append(dict(layout=run["layout"], start_s=previous, end_s=end,
            mean_c=round(mean(temps[begin:pos]), 3), peak_c=max(temps[begin:pos]),
            mean_mhz=round(mean(float(r["active_mean_mhz"]) for r in block), 1),
            busy_pct=round(mean(float(r["cpu_busy_pct"]) for r in block if r["cpu_busy_pct"]), 2),
            min_available_mib=min(int(r["available_mib"]) for r in block),
            model_hours=total-work, observed_years_per_day=round(10*(total-work)/(end-previous), 3)))
        previous, work = end, total
    return summary, intervals


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    folder = cli.parse_args().folder
    summaries, intervals = [], []
    for layout in ("6x1", "3x4"):
        summary, blocks = stats(folder/layout)
        summaries.append(summary)
        intervals.extend(blocks)
        print(summary)
    write_csv(folder/"summary.csv", summaries)
    write_csv(folder/"minutes.csv", intervals)
