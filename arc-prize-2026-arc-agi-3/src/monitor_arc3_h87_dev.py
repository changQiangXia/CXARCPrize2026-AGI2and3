"""Monitor H87 matched dev without polling Kaggle more often than requested."""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path


DEFAULT_OUTPUT = (
    Path(__file__).resolve().parents[1]
    / "logs"
    / "arc3_h87_dev_monitor.jsonl"
)
TERMINAL = {
    "COMPLETE",
    "ERROR",
    "CANCEL_ACKNOWLEDGED",
    "CANCEL_REQUESTED",
}


def status_name(value: object) -> str:
    if isinstance(value, dict):
        value = value.get("status", value)
    elif isinstance(value, str) and value.lstrip().startswith("{"):
        try:
            payload = json.loads(value)
            if isinstance(payload, dict):
                value = payload.get("status", value)
        except json.JSONDecodeError:
            pass
    text = str(value).strip()
    return text.rsplit(".", 1)[-1].strip('"')


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--kernel",
        action="append",
        dest="kernels",
        default=[],
    )
    parser.add_argument("--initial-delay", type=int, default=3600)
    parser.add_argument("--interval", type=int, default=600)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    kernels = args.kernels or [
        "intoxicatinglips/arc3-adaptive-toolkit-click-guard",
        "intoxicatinglips/arc3-qwen-action-advisor",
    ]

    from kaggle.api.kaggle_api_extended import KaggleApi

    api = KaggleApi()
    api.authenticate()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    time.sleep(max(0, args.initial_delay))
    while True:
        statuses = {}
        for kernel in kernels:
            try:
                statuses[kernel] = status_name(api.kernels_status(kernel))
            except Exception as exc:
                statuses[kernel] = f"ERROR:{type(exc).__name__}:{exc}"[:300]
        row = {
            "timestamp_utc": datetime.now(timezone.utc)
            .isoformat(timespec="seconds")
            .replace("+00:00", "Z"),
            "statuses": statuses,
        }
        with args.output.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, sort_keys=True) + "\n")
        if statuses and all(
            value.rsplit(".", 1)[-1] in TERMINAL
            for value in statuses.values()
        ):
            break
        time.sleep(max(60, args.interval))


if __name__ == "__main__":
    main()
