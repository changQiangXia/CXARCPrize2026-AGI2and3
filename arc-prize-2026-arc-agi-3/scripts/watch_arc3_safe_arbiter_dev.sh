#!/usr/bin/env bash
set -u

kernel="intoxicatinglips/arc3-agi-boys-tree-effect-safe-arbiter"
kaggle="/root/miniconda3/envs/kaggle/bin/kaggle"
root="/root/autodl-tmp/arc-prize-2026-arc-agi-3"
log_dir="$root/remote_outputs/arc3_safe_arbiter_dev_v3"
log="$log_dir/status_watch.log"
mkdir -p "$log_dir"

sleep 3300

for attempt in $(seq 1 36); do
    timestamp="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    status="$(timeout 90 "$kaggle" kernels status "$kernel" 2>&1 || true)"
    printf '%s attempt=%s status=%s\n' "$timestamp" "$attempt" "$status" >>"$log"
    case "$status" in
        *KernelWorkerStatus.COMPLETE*|*KernelWorkerStatus.ERROR*|*KernelWorkerStatus.CANCEL_ACKNOWLEDGED*|*KernelWorkerStatus.CANCELED*)
            exit 0
            ;;
    esac
    sleep 1200
done
