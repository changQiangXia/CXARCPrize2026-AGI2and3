#!/usr/bin/env bash
set -euo pipefail

ROOT=/root/autodl-tmp/arc-prize-2026-arc-agi-2
PANEL_PIDS=(7349 7363 7402)
PYTHON=/root/miniconda3/envs/kaggle/bin/python
WORK="$ROOT/research/arc2_koushik_v1_stable_seed_local"
LOG="$ROOT/logs/arc2_stable_seed_after_panel.log"

mkdir -p "$ROOT/logs"

while true; do
    live=0
    for pid in "${PANEL_PIDS[@]}"; do
        if [ -r "/proc/$pid/cmdline" ]; then
            live=1
            break
        fi
    done
    [ "$live" -eq 0 ] && break
    sleep 30
done

cd "$ROOT"
printf '%s starting stable-seed local panel\n' "$(date -u +'%Y-%m-%dT%H:%M:%SZ')" >>"$LOG"
PYTHONPATH=. "$PYTHON" -m src.reproduce_arc2_koushik_stable_seed_local \
    --minutes 35 --work-dir "$WORK" >>"$LOG" 2>&1
PYTHONPATH=. "$PYTHON" -m src.audit_arc2_stable_seed_local \
    --work-dir "$WORK" \
    --control-work "$ROOT/kaggle_kernels/candidate_arc2_koushik_v1_astra_expert/local_work" \
    --output "$ROOT/research/ARC2_KOUSHI_V1_STABLE_SEED_AUDIT.json" \
    >>"$LOG" 2>&1
printf '%s stable-seed local panel complete\n' "$(date -u +'%Y-%m-%dT%H:%M:%SZ')" >>"$LOG"
