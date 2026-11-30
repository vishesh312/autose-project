#!/bin/bash
# One-screen health check of the detached parbench experiments (configs listed in priority order).
cd "${PARBENCH_REPO:-$(cd "$(dirname "$0")/../.." && pwd)}"
date '+%F %T'
for c in gemini_core gemini_k3 gemini_k4 gemini_core_extra s3v3_agy gptoss_core; do
  sup=$(pgrep -f "supervise.sh $c\$" >/dev/null && echo up || echo down)
  last=$(grep '^\[supervise\]' $HOME/.parbench/runs/$c.log 2>/dev/null | tail -1 | cut -c13-120)
  echo "$c: supervisor $sup | ${last:-never started}"
done
for e in gemini_core gemini_k3 gemini_k4 gptoss_core s3v3_agy; do echo -n "$e finished=$(ls results/$e/*/run.json 2>/dev/null | wc -l | tr -d ' ')  "; done; echo
echo "agy agents: $(pgrep -f 'agy --output' | wc -l | tr -d ' ')   $(memory_pressure | tail -1)"
for f in $HOME/.parbench/agy_exhausted/*; do [ -f "$f" ] && python3 -c "import time;t=float(open('$f').read().split()[0]);m=round((t-time.time())/60);print('quota ${f##*/}:', f'{m} min to reset' if m>0 else 'free')"; done
python3 - <<'PY'
import glob, json
for f in glob.glob("results/gemini_*/*/run.json") + glob.glob("results/gptoss_core/*/run.json") + glob.glob("results/s3v3_agy/*/run.json"):
    try:
        if not json.load(open(f)).get("valid", True): print("INVALID", f.split("/")[2][:70])
    except Exception as e: print("UNREADABLE", f, e)
PY
true
