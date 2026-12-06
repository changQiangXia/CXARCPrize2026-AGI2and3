#!/usr/bin/env bash
set -euo pipefail

ROOT=/root/autodl-tmp/arc-prize-2026-arc-agi-2
PYTHON=/root/miniconda3/envs/kaggle/bin/python
export PATH=/root/miniconda3/envs/kaggle/bin:$PATH
SOURCE="$ROOT/research/public_refresh_20261101/trm_source_cd"
CHECKPOINT="$ROOT/research/public_refresh_20261101/trm_data/step_723914"
CHALLENGE="${TRM_PANEL:-$ROOT/research/trm_screen_20261101/arc-agi_test_challenges.json}"
WORK="${TRM_WORK_ROOT:-$ROOT/research/trm_screen_20261101/run}"
LOG="${TRM_LOG:-$ROOT/logs/arc2_trm_screen.log}"
AUDIT_OUTPUT="${TRM_AUDIT_OUTPUT:-$ROOT/research/ARC2_TRM_SCREEN_AUDIT_20261101.json}"

mkdir -p "$ROOT/logs" "$WORK" "$(dirname "$AUDIT_OUTPUT")"

if [[ ! -f "$CHALLENGE" ]]; then
    echo "Missing TRM challenge panel: $CHALLENGE" >&2
    exit 2
fi
if [[ ! -f "$CHECKPOINT" ]]; then
    echo "Missing TRM checkpoint: $CHECKPOINT" >&2
    exit 2
fi
if find "$WORK" -mindepth 1 -maxdepth 1 -print -quit | grep -q .; then
    echo "Refusing to overwrite non-empty TRM work directory: $WORK" >&2
    exit 2
fi

if nvidia-smi --query-compute-apps=pid --format=csv,noheader,nounits | grep -q '[0-9]'; then
    echo "Refusing to start: another GPU process is active." >&2
    exit 2
fi

cd "$ROOT"
ARC_INPUT_ROOT="$SOURCE" \
ARC_WORKING_ROOT="$WORK" \
ARC_CHALLENGE_FILE="$CHALLENGE" \
TRM_CHECKPOINT="$CHECKPOINT" \
TRM_WORLD_SIZE=1 \
TRM_EPOCHS=4000 \
TRM_EVAL_INTERVAL=2000 \
TRM_GLOBAL_BATCH_SIZE=112 \
TRM_LR=0.0000875 \
TRM_WARMUP_STEPS=229 \
TRM_NUM_AUG=128 \
OMP_NUM_THREADS=8 \
"$PYTHON" "$SOURCE/trm_runtime.py" >>"$LOG" 2>&1

"$PYTHON" "$ROOT/src/audit_arc2_trm_panel.py" \
    --work-root "$WORK" \
    --panel "$CHALLENGE" \
    --output "$AUDIT_OUTPUT" >>"$LOG" 2>&1

echo "ARC2 TRM panel complete" >>"$LOG"
