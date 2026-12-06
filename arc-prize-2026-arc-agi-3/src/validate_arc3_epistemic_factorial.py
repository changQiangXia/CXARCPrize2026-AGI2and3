"""Validate the matched ARC3 epistemic factorial arms."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


OUTPUT_ROOT = ROOT / "kaggle_kernels" / "epistemic_factorial"
MODULE = ROOT / "src" / "arc3_epistemic_controller.py"
EFFECT_MODEL = (
    ROOT / "models" / "arc3_counterfactual_effect_logistic_v1.json"
)
CLICK_MODEL = ROOT / "models" / "arc3_click_effect_extratrees_v1.json"
SWITCHES = (
    "ARC3_EPISTEMIC_CONTROLLER",
    "ARC3_EPISTEMIC_ROLES",
    "ARC3_EPISTEMIC_GOALS",
    "ARC3_EPISTEMIC_ROUTING",
    "ARC3_EPISTEMIC_SUPERVISOR",
    "ARC3_EPISTEMIC_CANDIDATES",
    "ARC3_EPISTEMIC_WORLD_MODEL",
    "ARC3_EPISTEMIC_EFFECT_MODEL",
    "ARC3_EPISTEMIC_CLICK_MODEL",
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _module_source(notebook: dict[str, Any]) -> str:
    marker = "%%writefile /kaggle/arc3_epistemic_controller.py\n"
    values = [
        source(cell)
        for cell in notebook["cells"]
        if source(cell).startswith(marker)
    ]
    if len(values) != 1:
        raise RuntimeError(f"expected one module cell, found {len(values)}")
    return values[0][len(marker) :]


def _activation_source(notebook: dict[str, Any]) -> str:
    values = [
        source(cell)
        for cell in notebook["cells"]
        if "ARC3_EPISTEMIC_CONTROLLER_STATUS" in source(cell)
        and "epistemic_controller_install.json" in source(cell)
    ]
    if len(values) != 1:
        raise RuntimeError(f"expected one activation cell, found {len(values)}")
    return values[0]


def _environment_defaults(text: str) -> dict[str, str]:
    return dict(
        re.findall(
            r'os\.environ\.setdefault\("([^"]+)",\s*"([^"]*)"\)',
            text,
        )
    )


def validate_arm(arm_dir: Path) -> dict[str, Any]:
    manifest = json.loads(
        (arm_dir / "candidate_manifest.json").read_text(encoding="utf-8")
    )
    notebook_path = Path(manifest["files"]["notebook"]["path"])
    metadata_path = Path(manifest["files"]["metadata"]["path"])
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    module_source = _module_source(notebook)
    activation = _activation_source(notebook)
    defaults = _environment_defaults(activation)
    checks: dict[str, bool] = {}
    checks["correct_competition"] = (
        metadata.get("competition_sources") == ["arc-prize-2026-arc-agi-3"]
    )
    checks["correct_code_file"] = metadata.get("code_file") == notebook_path.name
    checks["private_kernel"] = bool(metadata.get("is_private"))
    checks["gpu_enabled"] = bool(metadata.get("enable_gpu"))
    checks["internet_disabled"] = not bool(metadata.get("enable_internet"))
    checks["rtx_pro_6000"] = metadata.get("machine_shape") == "NvidiaRtxPro6000"
    checks["notebook_hash"] = (
        manifest["files"]["notebook"]["sha256"] == sha256(notebook_path)
    )
    checks["metadata_hash"] = (
        manifest["files"]["metadata"]["sha256"] == sha256(metadata_path)
    )
    checks["module_embedded_exactly"] = (
        module_source == MODULE.read_text(encoding="utf-8")
    )
    checks["effect_model_hash"] = (
        manifest["files"]["effect_model"]["sha256"] == sha256(EFFECT_MODEL)
    )
    checks["click_model_hash"] = (
        manifest["files"]["click_model"]["sha256"] == sha256(CLICK_MODEL)
    )
    checks["frontier_stack_preserved"] = (
        "ARC3_FRONTIER_CONTROLLER_STATUS" in "\n".join(
            source(cell) for cell in notebook["cells"]
        )
    )
    checks["manifest_arm"] = manifest.get("arm") == arm_dir.name
    checks["manifest_switches"] = manifest.get("switches") == {
        key: defaults.get(key) for key in SWITCHES
    }
    checks["all_switches_present"] = all(key in defaults for key in SWITCHES)
    checks["no_action_execution"] = not re.search(
        r"\bruntime_globals\[[\"']action[\"']\]\s*=",
        module_source,
    )
    checks["no_submission_call"] = "competition_submit" not in "\n".join(
        source(cell) for cell in notebook["cells"]
    )
    checks["no_credentials"] = not any(
        item in "\n".join(source(cell) for cell in notebook["cells"])
        for item in ("KAGGLE_KEY", "KAGGLE_API_TOKEN", "kaggle.json")
    )
    try:
        compile(module_source, f"<{arm_dir.name}-module>", "exec")
        compile(activation, f"<{arm_dir.name}-activation>", "exec")
        checks["embedded_code_compiles"] = True
        compile_error = None
    except SyntaxError as exc:
        checks["embedded_code_compiles"] = False
        compile_error = str(exc)
    failed = [name for name, ok in checks.items() if not ok]
    return {
        "arm": arm_dir.name,
        "candidate": str(arm_dir),
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "switches": manifest.get("switches", {}),
        "notebook_sha256": sha256(notebook_path),
        "metadata_sha256": sha256(metadata_path),
        "compile_error": compile_error,
    }


def validate(
    output_root: Path = OUTPUT_ROOT,
    *,
    output: Path | None = None,
) -> dict[str, Any]:
    output_root = output_root.resolve()
    arm_dirs = sorted(
        path
        for path in output_root.iterdir()
        if path.is_dir() and (path / "candidate_manifest.json").exists()
    )
    arms = {path.name: validate_arm(path) for path in arm_dirs}
    expected = {
        "control",
        "role_goal",
        "routing_supervisor",
        "effect_model",
        "full",
        "deterministic_lean",
    }
    failed = [
        name
        for name, item in arms.items()
        if not item["ok"]
    ]
    if set(arms) != expected:
        failed.append("arm_set")
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "output_root": str(output_root),
        "expected_arms": sorted(expected),
        "arms": arms,
        "failed": failed,
        "ok": not failed,
        "ready_for_local_matrix": not failed,
        "ready_for_remote_dev": False,
        "remote_dev_blocker": (
            "No matched remote passes exist and explicit user approval is "
            "required before any kernel push."
        ),
    }
    target = output or (
        ROOT / "research" / "ARC3_EPISTEMIC_FACTORIAL_READINESS.json"
    )
    target.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-root", type=Path, default=OUTPUT_ROOT)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = validate(args.output_root, output=args.output)
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
