#!/bin/bash
# Keep one parbench experiment config going until every run it plans has a run.json (finished runs are skipped
# on relaunch; unfinished ones are redone). Survives sleep; restarts parbench after crashes or stray signals.
# Usage: supervise.sh <config-name>   (configs/experiments/<config-name>.yaml; logs: ~/.parbench/runs/<config-name>.log)
C=$1; cd "${PARBENCH_REPO:-$(cd "$(dirname "$0")/../.." && pwd)}"
export PARBENCH_HOST_POOLS=$HOME/parbench_pools PARBENCH_AGY_SPREAD=1
L=$HOME/.parbench/runs/$C.log
CFG=configs/experiments/$C.yaml
NAME=$(awk '/^name:/{print $2; exit}' $CFG)
pending() {  # runs this config plans that have no run.json yet
  .venv/bin/parbench run $CFG --dry-run 2>/dev/null | tail -n +2 | while read s h m b r; do
    d=results/$NAME/$(echo "${s}__${h}__${m}__${b}__${r}" | sed 's/@/_/; s|/|_|g'); [ -f "$d/run.json" ] || echo x
  done | wc -l | tr -d ' '
  git checkout -q -- results 2>/dev/null  # the dry run rewrites tracked bundles.json/experiment.json
}
planned=$(.venv/bin/parbench run $CFG --dry-run 2>/dev/null | grep -oE '^[0-9]+ runs' | grep -oE '[0-9]+')
for attempt in 1 2 3 4 5 6 7 8; do
  echo "[supervise] $(date '+%F %T') attempt $attempt, planned=$planned, pending=$(pending)" >> $L
  caffeinate -ims .venv/bin/parbench run $CFG >> $L 2>&1
  left=$(pending)
  echo "[supervise] $(date '+%F %T') parbench exited, pending $left/$planned" >> $L
  [ "$left" -eq 0 ] && break
  sleep 120
done
echo "[supervise] $(date '+%F %T') stopped" >> $L
