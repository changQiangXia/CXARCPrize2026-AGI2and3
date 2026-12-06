"""Build local matched-arm notebooks for the minimal fork/retry candidate."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
BASE_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_duck_memory_fork_retry_minimal"
)
BASE_NOTEBOOK = (
    BASE_DIR / "candidate_duck_memory_fork_retry_minimal.ipynb"
)
BASE_METADATA = BASE_DIR / "kernel-metadata.json"
BASE_MANIFEST = BASE_DIR / "candidate_manifest.json"
PROBE_MODULE = ROOT / "src" / "arc3_level1_retry_probe.py"
DEFAULT_OUTPUT = (
    ROOT / "kaggle_kernels" / "arc3_minimal_fork_retry_arms"
)
ENV_PATTERN = re.compile(
    r'^os\.environ\.setdefault\("([^"]+)", "([^"]+)"\)$'
)


@dataclass(frozen=True)
class ArmSpec:
    key: str
    slug: str
    title: str
    role: str
    switch_overrides: dict[str, str]


ARMS = (
    ArmSpec(
        key="memory_control",
        slug="arc3-minimal-arm-memory-control",
        title="ARC3 Minimal Arm: Exact Memory Control",
        role=(
            "Exact scored-memory control. The H14 wrapper and RESET exposure "
            "are both disabled."
        ),
        switch_overrides={
            "ARC3_HYPOTHESIS_PROBE": "0",
            "EXPOSE_RESET": "0",
            "ARC3_HP_EARLY_FORK": "0",
            "ARC3_HP_LEVEL1_RETRY": "0",
        },
    ),
    ArmSpec(
        key="probe_reset_control",
        slug="arc3-minimal-arm-probe-reset-control",
        title="ARC3 Minimal Arm: Probe and RESET Exposure Control",
        role=(
            "H14 wrapper and RESET exposure control with fork and retry "
            "disabled."
        ),
        switch_overrides={
            "ARC3_HYPOTHESIS_PROBE": "1",
            "EXPOSE_RESET": "1",
            "ARC3_HP_EARLY_FORK": "0",
            "ARC3_HP_LEVEL1_RETRY": "0",
        },
    ),
    ArmSpec(
        key="fork_only",
        slug="arc3-minimal-arm-fork-only",
        title="ARC3 Minimal Arm: Early Fork Only",
        role=(
            "Probe and fixed RESET exposure are enabled; only the action-8 "
            "early fork is active."
        ),
        switch_overrides={
            "ARC3_HYPOTHESIS_PROBE": "1",
            "EXPOSE_RESET": "1",
            "ARC3_HP_EARLY_FORK": "1",
            "ARC3_HP_LEVEL1_RETRY": "0",
        },
    ),
    ArmSpec(
        key="retry_only",
        slug="arc3-minimal-arm-retry-only",
        title="ARC3 Minimal Arm: Level-1 Retry Only",
        role=(
            "Probe and fixed RESET exposure are enabled; only the one-shot "
            "140-action level-1 retry is active."
        ),
        switch_overrides={
            "ARC3_HYPOTHESIS_PROBE": "1",
            "EXPOSE_RESET": "1",
            "ARC3_HP_EARLY_FORK": "0",
            "ARC3_HP_LEVEL1_RETRY": "1",
        },
    ),
    ArmSpec(
        key="combined_stack",
        slug="arc3-minimal-arm-fork-retry-stack",
        title="ARC3 Minimal Arm: Fork and Retry Stack",
        role=(
            "Current P0 treatment: probe and fixed RESET exposure plus the "
            "action-8 fork and one-shot 140-action retry."
        ),
        switch_overrides={
            "ARC3_HYPOTHESIS_PROBE": "1",
            "EXPOSE_RESET": "1",
            "ARC3_HP_EARLY_FORK": "1",
            "ARC3_HP_LEVEL1_RETRY": "1",
        },
    ),
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _title_cell(spec: ArmSpec, switches: dict[str, str]) -> str:
    return (
        f"# {spec.title}\n\n"
        f"{spec.role}\n\n"
        "This notebook is a matched derivative of the scored-memory minimal "
        "fork/retry candidate. Every non-title, non-activation cell is "
        "unchanged. Matched switches are assigned directly so an inherited "
        "environment cannot silently select another arm.\n\n"
        "| Switch | Value |\n"
        "|---|---:|\n"
        f"| `ARC3_HYPOTHESIS_PROBE` | "
        f"`{switches['ARC3_HYPOTHESIS_PROBE']}` |\n"
        f"| `EXPOSE_RESET` | `{switches['EXPOSE_RESET']}` |\n"
        f"| `ARC3_HP_EARLY_FORK` | "
        f"`{switches['ARC3_HP_EARLY_FORK']}` |\n"
        f"| `ARC3_HP_LEVEL1_RETRY` | "
        f"`{switches['ARC3_HP_LEVEL1_RETRY']}` |\n\n"
        "Local build and validation are allowed. Any remote dev run requires "
        "explicit user approval; this notebook never submits itself.\n"
    )


def _activate_source(
    activation: str,
    switches: dict[str, str],
) -> tuple[str, list[str]]:
    lines = activation.splitlines(keepends=True)
    rendered = []
    replaced = []
    comment_written = False
    for line in lines:
        newline = "\n" if line.endswith("\n") else ""
        body = line[:-1] if newline else line
        match = ENV_PATTERN.fullmatch(body)
        if not match:
            rendered.append(line)
            continue
        key = match.group(1)
        if key not in switches:
            raise RuntimeError(f"activation switch missing from arm: {key}")
        if not comment_written:
            rendered.append(
                "# Matched-arm settings are direct assignments.\n"
            )
            comment_written = True
        rendered.append(f'os.environ["{key}"] = "{switches[key]}"{newline}')
        replaced.append(key)
    expected = {
        key for key, _ in (
            ENV_PATTERN.fullmatch(line.rstrip("\n")).groups()
            for line in activation.splitlines(keepends=True)
            if ENV_PATTERN.fullmatch(line.rstrip("\n"))
        )
    }
    if set(replaced) != expected:
        raise RuntimeError(
            f"activation replacement mismatch: {sorted(set(replaced))} != "
            f"{sorted(expected)}"
        )
    return "".join(rendered), replaced


def _find_single_cell(
    notebook: dict[str, Any],
    predicate: Any,
    description: str,
) -> int:
    matches = [
        index
        for index, cell in enumerate(notebook["cells"])
        if predicate(cell)
    ]
    if len(matches) != 1:
        raise RuntimeError(
            f"expected one {description} cell, found {matches}"
        )
    return matches[0]


def _readme(spec: ArmSpec, switches: dict[str, str]) -> str:
    rows = "\n".join(
        f"| `{key}` | `{value}` |"
        for key, value in switches.items()
    )
    return (
        f"# {spec.title}\n\n"
        f"{spec.role}\n\n"
        "All five arm notebooks share byte-identical non-title, "
        "non-activation cells. The activation cell uses direct environment "
        "assignments; all other switches remain fixed to the minimal "
        "candidate.\n\n"
        "| Switch | Value |\n"
        "|---|---:|\n"
        f"{rows}\n\n"
        "This is a local artifact. Do not push, run remote dev, or submit "
        "without explicit approval.\n"
    )


def build_arms(
    output_dir: Path = DEFAULT_OUTPUT,
    *,
    force: bool = False,
) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    base_notebook = json.loads(BASE_NOTEBOOK.read_text(encoding="utf-8"))
    base_metadata = json.loads(BASE_METADATA.read_text(encoding="utf-8"))
    base_manifest = json.loads(BASE_MANIFEST.read_text(encoding="utf-8"))
    base_switches = {
        str(key): str(value)
        for key, value in base_manifest["default_switches"].items()
    }
    title_index = _find_single_cell(
        base_notebook,
        lambda cell: cell.get("cell_type") == "markdown"
        and source(cell).startswith(
            "# ARC3 Franzen Minimal Level-1 Fork + Retry"
        ),
        "minimal title",
    )
    activation_index = _find_single_cell(
        base_notebook,
        lambda cell: "HYPOTHESIS_PROBE_STATUS" in source(cell)
        and "install_hypothesis_probe(" in source(cell),
        "probe activation",
    )
    if output_dir.exists() and any(output_dir.iterdir()) and not force:
        raise RuntimeError(
            f"matched-arm output already exists: {output_dir}"
        )
    output_dir.mkdir(parents=True, exist_ok=True)
    created_at = datetime.now(timezone.utc).isoformat()
    arm_records = {}
    stage_arms = {
        "stage1": [
            "memory_control",
            "probe_reset_control",
            "retry_only",
        ],
        "stage2": [
            "probe_reset_control",
            "fork_only",
            "retry_only",
            "combined_stack",
        ],
        "stage3": [
            "probe_reset_control",
            "retry_only",
            "combined_stack",
        ],
    }
    for spec in ARMS:
        switches = dict(base_switches)
        switches.update(spec.switch_overrides)
        notebook = copy.deepcopy(base_notebook)
        notebook["cells"][title_index]["source"] = [
            _title_cell(spec, switches)
        ]
        activation, replaced = _activate_source(
            source(notebook["cells"][activation_index]),
            switches,
        )
        notebook["cells"][activation_index]["source"] = activation.splitlines(
            keepends=True
        )
        arm_dir = output_dir / spec.key
        arm_dir.mkdir(parents=True, exist_ok=True)
        notebook_name = f"{spec.key}.ipynb"
        notebook_path = arm_dir / notebook_name
        metadata_path = arm_dir / "kernel-metadata.json"
        manifest_path = arm_dir / "candidate_manifest.json"
        readme_path = arm_dir / "README.md"
        notebook_path.write_text(
            json.dumps(notebook, ensure_ascii=False),
            encoding="utf-8",
        )
        metadata = copy.deepcopy(base_metadata)
        metadata["id"] = f"intoxicatinglips/{spec.slug}"
        metadata["title"] = spec.title
        metadata["code_file"] = notebook_name
        metadata_path.write_text(
            json.dumps(metadata, indent=2) + "\n",
            encoding="utf-8",
        )
        arm_manifest = {
            "schema_version": 1,
            "created_at": created_at,
            "arm": spec.key,
            "slug": spec.slug,
            "title": spec.title,
            "role": spec.role,
            "base_candidate": "candidate_duck_memory_fork_retry_minimal",
            "base_public_score": 30.23,
            "switches": switches,
            "direct_assignments": replaced,
            "files": {
                "notebook": {
                    "path": str(notebook_path),
                    "sha256": sha256(notebook_path),
                },
                "metadata": {
                    "path": str(metadata_path),
                    "sha256": sha256(metadata_path),
                },
            },
            "claim_boundary": (
                "Local matched arm only. No push, remote dev, submission, or "
                "score gain is implied."
            ),
        }
        manifest_path.write_text(
            json.dumps(arm_manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        readme_path.write_text(_readme(spec, switches), encoding="utf-8")
        arm_records[spec.key] = {
            "path": str(arm_dir),
            "notebook": notebook_name,
            "slug": spec.slug,
            "title": spec.title,
            "role": spec.role,
            "switches": switches,
            "notebook_sha256": arm_manifest["files"]["notebook"]["sha256"],
            "metadata_sha256": arm_manifest["files"]["metadata"]["sha256"],
        }
    matrix = {
        "schema_version": 1,
        "created_at": created_at,
        "output_dir": str(output_dir),
        "base_candidate": str(BASE_DIR),
        "base_artifacts": {
            "notebook_sha256": sha256(BASE_NOTEBOOK),
            "metadata_sha256": sha256(BASE_METADATA),
            "manifest_sha256": sha256(BASE_MANIFEST),
            "probe_module_sha256": sha256(PROBE_MODULE),
        },
        "shared_switches": base_switches,
        "arms": arm_records,
        "stages": {
            "stage1": {
                "purpose": (
                    "Three-arm screening against exact memory and "
                    "probe/RESET exposure."
                ),
                "arms": stage_arms["stage1"],
                "comparisons": [
                    ["memory_control", "probe_reset_control"],
                    ["probe_reset_control", "retry_only"],
                    ["memory_control", "retry_only"],
                ],
            },
            "stage2": {
                "purpose": (
                    "Fork/retry 2x2 with probe and RESET exposure fixed on."
                ),
                "fixed": {
                    "ARC3_HYPOTHESIS_PROBE": "1",
                    "EXPOSE_RESET": "1",
                },
                "arms": stage_arms["stage2"],
                "comparisons": [
                    ["probe_reset_control", "fork_only"],
                    ["probe_reset_control", "retry_only"],
                    ["probe_reset_control", "combined_stack"],
                    ["fork_only", "combined_stack"],
                    ["retry_only", "combined_stack"],
                ],
            },
            "stage3": {
                "purpose": (
                    "Eight-pass serious-finalist confirmation after Stage 2."
                ),
                "target_passes_per_arm": 8,
                "arms": stage_arms["stage3"],
                "comparisons": [
                    ["probe_reset_control", "retry_only"],
                    ["retry_only", "combined_stack"],
                ],
            },
        },
        "promotion_gate": {
            "mean_rhea_delta": 1.0,
            "score_gate_required": True,
            "completed_level_support_delta": 2,
            "completed_levels_cannot_bypass_score_gate": True,
            "max_game_loss_levels": 1,
            "requires_positive_cluster_bootstrap_lower": True,
            "requires_no_level1_coverage_regression": True,
            "requires_no_timeout_or_artifact_regression": True,
            "requires_reset_contract": True,
        },
        "claim_boundary": (
            "Local matched-arm packaging only. Remote execution requires "
            "explicit approval. No current arm has a matched remote score."
        ),
    }
    matrix_path = output_dir / "matrix_manifest.json"
    matrix_path.write_text(
        json.dumps(matrix, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (output_dir / "MATRIX.md").write_text(
        _render_matrix(matrix),
        encoding="utf-8",
    )
    return matrix


def _render_matrix(matrix: dict[str, Any]) -> str:
    lines = [
        "# ARC3 Minimal Fork/Retry Matched Arms",
        "",
        f"Created: `{matrix['created_at']}`",
        "",
        matrix["claim_boundary"],
        "",
        "## Unique arms",
        "",
        "| Arm | Probe | RESET exposed | Fork | Retry |",
        "|---|---:|---:|---:|---:|",
    ]
    for key, row in matrix["arms"].items():
        switches = row["switches"]
        lines.append(
            f"| `{key}` | `{switches['ARC3_HYPOTHESIS_PROBE']}` | "
            f"`{switches['EXPOSE_RESET']}` | "
            f"`{switches['ARC3_HP_EARLY_FORK']}` | "
            f"`{switches['ARC3_HP_LEVEL1_RETRY']}` |"
        )
    lines.extend(
        [
            "",
            "## Stage 1",
            "",
            "- `memory_control` vs `probe_reset_control`: measures H14 plus "
            "RESET exposure.",
            "- `probe_reset_control` vs `retry_only`: measures incremental "
            "level-1 retry.",
            "- `memory_control` vs `retry_only`: measures the retry-first "
            "candidate.",
            "",
            "## Stage 2",
            "",
            "Run only if Stage 1 survives. Hold probe and RESET exposure fixed "
            "on, then compare the four-arm fork/retry 2x2: "
            "`probe_reset_control`, `fork_only`, `retry_only`, "
            "`combined_stack`.",
            "",
            "## Stage 3",
            "",
            "Run only after Stage 2 produces a serious finalist. Increase the "
            "same kernels to eight passes per arm and compare "
            "`probe_reset_control`, `retry_only`, and `combined_stack`. Do not "
            "change games, scheduler, model, serving, or time budget.",
            "",
            "## Invariants",
            "",
            "All non-title, non-activation notebook cells are byte-identical "
            "to the minimal candidate. The activation cell makes every "
            "setting an explicit direct assignment; only the four staged "
            "switch values vary across arms.",
            "",
            "## Registration",
            "",
            "- Plan: "
            "`research/experiments/plans/minimal_fork_retry_stage1_to_stage3.json`",
            "- Ledger: "
            "`research/experiments/MINIMAL_FORK_RETRY_ARMS_LEDGER.json`",
            "- Experiment card: "
            "`research/experiments/MINIMAL_FORK_RETRY_ARMS.md`",
            "- Readiness: "
            "`research/ARC3_MINIMAL_FORK_RETRY_ARMS_READINESS.json`",
            "",
            "No kernel has been pushed, executed remotely, polled, or "
            "submitted.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    matrix = build_arms(args.output, force=args.force)
    print(json.dumps(matrix, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
