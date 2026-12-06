#!/usr/bin/env bash
set -euo pipefail

project_root="/root/autodl-tmp/arc-prize-2026-arc-agi-2"
target_pid="238215"
python_bin="/root/miniconda3/envs/kaggle/bin/python"

while kill -0 "${target_pid}" 2>/dev/null; do
  sleep 300
done

sleep 10
cd "${project_root}"

ARCX_PANEL_ROOT="${project_root}/research/targeted_support_panel" \
ARCX_OUTPUT="${project_root}/research/ARC2_TARGETED_SUPPORT_PANEL_20261031.json" \
ARCX_SOURCE_TASKS="7ed72f31,800d221b,80a900e0,8e5c0c38" \
"${python_bin}" src/run_arc2_transformed_support_panel.py --audit-only

ARCX_PANEL_ROOT="${project_root}/research/targeted_support_panel" \
ARCX_OVERLAY_OUTPUT="${project_root}/research/ARC2_TARGETED_DEPLOYABLE_OVERLAY_20261031.json" \
"${python_bin}" src/audit_arc2_transformed_deployable_overlay.py

date -u '+%Y-%m-%dT%H:%M:%SZ'
echo "targeted panel audits complete"
