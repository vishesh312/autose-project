#!/usr/bin/env python3
"""List runs whose agents were running while the Mac slept (their wall-clock times are inflated; tokens and
pass/fail are unaffected). Sleep intervals come from `pmset -g log` (macOS keeps a few days of it), and are
also appended to results/_sleep_intervals.json so they survive log rotation.
Usage: scripts/flag_sleep.py results/<exp> [...]"""
import json, re, subprocess, sys
from datetime import datetime
from pathlib import Path

STORE = Path("results/_sleep_intervals.json")
pat = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d [+-]\d{4}) (Sleep|Wake|DarkWake)\s")
log = subprocess.run(["pmset", "-g", "log"], capture_output=True, text=True).stdout
known = {tuple(x) for x in json.loads(STORE.read_text())} if STORE.exists() else set()
start = None
for line in log.splitlines():
    m = pat.match(line)
    if not m or (m.group(2) != "Sleep" and "Wake from" not in line):  # skip "Wake Requests" lines
        continue
    t = datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S %z").timestamp()
    if m.group(2) == "Sleep":
        start = start or t
    elif start is not None:
        if t - start > 60:  # ignore sub-minute maintenance blips
            known.add((start, t))
        start = None
STORE.write_text(json.dumps(sorted(known)))
for exp in sys.argv[1:]:
    for f in sorted(Path(exp).glob("*/run.json")):
        d = json.loads(f.read_text())
        spans = [(a["started"], a["ended"]) for a in d["agents"] if a.get("started") and a.get("ended")]
        lost = sum(max(0, min(e, b) - max(s, a)) for a, b in spans for s, e in known)
        if lost > 60:
            print(f"{f.parent.name}\tslept_during_agents_s={lost:.0f}")
