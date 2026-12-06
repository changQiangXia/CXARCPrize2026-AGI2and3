"""Install each ARC3 frontier factorial arm in an isolated subprocess."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.build_arc3_frontier_factorial import ARMS


CHILD_SOURCE = r'''
import json
import os
import sys
from pathlib import Path
root = Path(os.environ["ARC3_PROJECT_ROOT"])
vendor = root / "research" / "work" / "dprime-base" / "ARC3-Inference"
sys.path.insert(0, str(vendor))
sys.path.insert(0, str(root))
from inference.agent import tool_agent
from inference.agent.runtime_state import load_runtime_state
from src import arc3_episodic_controller as episodic
from src import arc3_prediction_gate as prediction
from src import arc3_runtime_postprocess as runtime

cleanup = runtime.install_sandbox_process_cleanup()

def enabled(name):
    return os.environ.get(name, "0").strip().lower() not in {
        "0", "false", "off", "no",
    }

if enabled("ARC3_PREDICTION_GATE"):
    prediction_status = prediction.install()
    prediction_test = prediction.run_self_test()
else:
    prediction_status = prediction.install()
    prediction_test = {"ok": True, "skipped": True, "installed": False}

episodic_status = episodic.install(
    tool_agent.ToolAgent,
    load_runtime_state,
    strict=True,
)
runtime_status = runtime.install(
    tool_agent.ToolAgent,
    strict=True,
)
print(json.dumps({
    "sandbox_process_cleanup": cleanup,
    "prediction": prediction_status,
    "prediction_test": prediction_test,
    "episodic": episodic_status,
    "runtime": runtime_status,
}, sort_keys=True))
'''


def run_arm(arm: str) -> dict:
    switches = ARMS[arm]["switches"]
    environment = dict(os.environ)
    environment.update(switches)
    environment["ARC3_PROJECT_ROOT"] = str(ROOT)
    completed = subprocess.run(
        [sys.executable, "-c", CHILD_SOURCE],
        cwd=ROOT,
        env=environment,
        text=True,
        capture_output=True,
        timeout=60,
        check=False,
    )
    if completed.returncode != 0:
        return {
            "arm": arm,
            "ok": False,
            "returncode": completed.returncode,
            "stdout": completed.stdout,
            "stderr": completed.stderr,
        }
    payload = json.loads(completed.stdout.splitlines()[-1])
    expected = {
        "prediction": switches["ARC3_PREDICTION_GATE"] == "1",
        "episodic": switches["ARC3_EPISODIC_MEMORY"] == "1",
        "runtime": switches["ARC3_RUNTIME_POSTPROCESS"] == "1",
    }
    checks = {
        "sandbox_process_cleanup": bool(
            payload["sandbox_process_cleanup"].get("installed")
        ),
        "prediction_installed": bool(
            payload["prediction"].get("installed")
        ) == expected["prediction"],
        "episodic_installed": bool(
            payload["episodic"].get("installed")
        ) == expected["episodic"],
        "runtime_installed": bool(
            payload["runtime"].get("installed")
        ) == expected["runtime"],
        "prediction_self_test": bool(
            payload["prediction_test"].get("ok")
        ),
    }
    return {
        "arm": arm,
        "switches": switches,
        "expected": expected,
        "payload": payload,
        "checks": checks,
        "ok": all(checks.values()),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output",
        type=Path,
        default=(
            ROOT
            / "research"
            / "ARC3_FRONTIER_FACTORIAL_INTEGRATION.json"
        ),
    )
    args = parser.parse_args()
    arms = {
        arm: run_arm(arm)
        for arm in ARMS
    }
    report = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "schema_version": 1,
        "arms": arms,
        "ok": all(item["ok"] for item in arms.values()),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
