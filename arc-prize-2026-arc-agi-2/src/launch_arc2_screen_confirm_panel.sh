#!/usr/bin/env bash
set -euo pipefail

project_root="/root/autodl-tmp/arc-prize-2026-arc-agi-2"
python_bin="/root/miniconda3/envs/kaggle/bin/python"

active_gpu_pids="$(
  nvidia-smi \
    --query-compute-apps=pid \
    --format=csv,noheader \
    | sed '/^[[:space:]]*$/d'
)"
if [[ -n "${active_gpu_pids}" ]]; then
  echo "refusing to start: GPU compute already active: ${active_gpu_pids}" >&2
  exit 2
fi

cd "${project_root}"
exec "${python_bin}" \
  src/run_arc2_screen_confirm_support_panel.py \
  --stage all
