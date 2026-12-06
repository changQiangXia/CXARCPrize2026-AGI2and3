"""Build minimal phase-aware repeat-guard matched arms."""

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
RUNTIME_MODULE = ROOT / "src" / "arc3_runtime_postprocess.py"
DEFAULT_OUTPUT = ROOT / "kaggle_kernels" / "arc3_phase_guard_arms"
ENV_PATTERN = re.compile(
    r'^os\.environ\.setdefault\("([^"]+)", "([^"]+)"\)$'
)


@dataclass(frozen=True)
class ArmSpec:
    key: str
    slug: str
    title: str
    retry: str
    guard: str


ARMS = (
    ArmSpec(
        key="probe_guard_off",
        slug="arc3-phase-guard-probe-control",
        title="ARC3 Phase Guard: Probe Control",
        retry="0",
        guard="0",
    ),
    ArmSpec(
        key="probe_guard_on",
        slug="arc3-phase-guard-probe-on",
        title="ARC3 Phase Guard: Probe Plus Guard",
        retry="0",
        guard="1",
    ),
    ArmSpec(
        key="retry_guard_off",
        slug="arc3-phase-guard-retry-control",
        title="ARC3 Phase Guard: Retry Control",
        retry="1",
        guard="0",
    ),
    ArmSpec(
        key="retry_guard_on",
        slug="arc3-phase-guard-retry-on",
        title="ARC3 Phase Guard: Retry Plus Guard",
        retry="1",
        guard="1",
    ),
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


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


def _direct_probe_activation(
    activation: str,
    switches: dict[str, str],
) -> str:
    output = []
    for line in activation.splitlines(keepends=True):
        newline = "\n" if line.endswith("\n") else ""
        body = line[:-1] if newline else line
        match = ENV_PATTERN.fullmatch(body)
        if not match:
            output.append(line)
            continue
        key = match.group(1)
        output.append(f'os.environ["{key}"] = "{switches[key]}"{newline}')
    return "".join(output)


def phase_activation(guard: str) -> str:
    return f'''# Install the minimal phase-aware repeat guard.
import sys as _phase_sys
from pathlib import Path as _PhasePath

_phase_sys.path.insert(0, "/kaggle")
os.environ["ARC3_RUNTIME_POSTPROCESS"] = "1"
os.environ["ARC3_IMMEDIATE_REPEAT_LATCH"] = "0"
os.environ["ARC3_FIRST_ACTION_GUARD"] = "0"
os.environ["ARC3_MAX_NO_ACTION_TURNS"] = "2"
os.environ["ARC3_PHASE_FAILURE_GUARD"] = "{guard}"
os.environ["ARC3_PHASE_FAILURE_HINTS"] = "0"
os.environ["ARC3_PHASE_FAILURE_HISTORY"] = "3"
os.environ["ARC3_PHASE_FAILURE_MAX_KEYS"] = "128"
os.environ["ARC3_PHASE_FAILURE_HINT_LIMIT"] = "2"

import arc3_runtime_postprocess as _phase
import inference.agent.tool_agent as _phase_tool_agent

_PHASE_CONFIG = _phase.RuntimeConfig.from_env()
_PHASE_STATUS = _phase.install(
    _phase_tool_agent.ToolAgent,
    strict=True,
    status_path=_PhasePath("/kaggle/working/phase_guard_install_status.json"),
)
if not _PHASE_STATUS.get("installed"):
    raise RuntimeError(f"phase guard failed to install: {{_PHASE_STATUS}}")
print("ARC3_PHASE_GUARD_STATUS", _PHASE_STATUS, flush=True)
'''


def _title(spec: ArmSpec) -> str:
    return (
        f"# {spec.title}\n\n"
        "Minimal matched arm for the phase-aware repeat guard. This notebook "
        "contains the scored solved-level memory, H14 probe, RESET exposure, "
        "and the selected retry setting. It does not contain the fork, "
        "frontier graph, episodic controller, prediction gate, recovery hints, "
        "immediate-repeat latch, or first-action guard.\n\n"
        "| Setting | Value |\n"
        "|---|---:|\n"
        "| Early fork | `0` |\n"
        f"| Level-1 retry | `{spec.retry}` |\n"
        f"| Phase failure guard | `{spec.guard}` |\n"
        "| Phase failure hints | `0` |\n"
        "| Immediate repeat latch | `0` |\n"
        "| First-action guard | `0` |\n\n"
        "Remote execution requires explicit approval. This notebook does not "
        "submit itself.\n"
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
    title_index = _find_single_cell(
        base_notebook,
        lambda cell: cell.get("cell_type") == "markdown"
        and source(cell).startswith(
            "# ARC3 Franzen Minimal Level-1 Fork + Retry"
        ),
        "minimal title",
    )
    module_index = _find_single_cell(
        base_notebook,
        lambda cell: source(cell).startswith(
            "%%writefile /kaggle/arc3_hypothesis_probe.py\n"
        ),
        "hypothesis module",
    )
    activation_index = _find_single_cell(
        base_notebook,
        lambda cell: "HYPOTHESIS_PROBE_STATUS" in source(cell)
        and "install_hypothesis_probe(" in source(cell),
        "hypothesis activation",
    )
    if output_dir.exists() and any(output_dir.iterdir()) and not force:
        raise RuntimeError(
            f"phase-guard output already exists: {output_dir}"
        )
    output_dir.mkdir(parents=True, exist_ok=True)
    created_at = datetime.now(timezone.utc).isoformat()
    arm_records = {}
    for spec in ARMS:
        notebook = copy.deepcopy(base_notebook)
        notebook["cells"][title_index]["source"] = [_title(spec)]
        switches = {
            str(key): str(value)
            for key, value in base_manifest["default_switches"].items()
        }
        switches["ARC3_HYPOTHESIS_PROBE"] = "1"
        switches["EXPOSE_RESET"] = "1"
        switches["ARC3_HP_EARLY_FORK"] = "0"
        switches["ARC3_HP_LEVEL1_RETRY"] = spec.retry
        notebook["cells"][activation_index]["source"] = (
            _direct_probe_activation(
                source(notebook["cells"][activation_index]),
                switches,
            ).splitlines(keepends=True)
        )
        new_cells = []
        for index, cell in enumerate(notebook["cells"]):
            if index == module_index:
                new_cells.append(
                    {
                        "cell_type": "code",
                        "metadata": {},
                        "outputs": [],
                        "execution_count": None,
                        "source": (
                            "%%writefile /kaggle/arc3_runtime_postprocess.py\n"
                            + RUNTIME_MODULE.read_text(encoding="utf-8")
                        ).splitlines(keepends=True),
                    }
                )
            new_cells.append(cell)
            if index == activation_index:
                new_cells.append(
                    {
                        "cell_type": "code",
                        "metadata": {},
                        "outputs": [],
                        "execution_count": None,
                        "source": phase_activation(spec.guard).splitlines(
                            keepends=True
                        ),
                    }
                )
        notebook["cells"] = new_cells
        arm_dir = output_dir / spec.key
        arm_dir.mkdir(parents=True, exist_ok=True)
        notebook_name = f"{spec.key}.ipynb"
        notebook_path = arm_dir / notebook_name
        metadata_path = arm_dir / "kernel-metadata.json"
        manifest_path = arm_dir / "candidate_manifest.json"
        notebook_path.write_text(
            json.dumps(notebook, ensure_ascii=False),
            encoding="utf-8",
        )
        metadata = copy.deepcopy(base_metadata)
        metadata.update(
            {
                "id": f"intoxicatinglips/{spec.slug}",
                "title": spec.title,
                "code_file": notebook_name,
            }
        )
        metadata_path.write_text(
            json.dumps(metadata, indent=2) + "\n",
            encoding="utf-8",
        )
        manifest = {
            "schema_version": 1,
            "created_at": created_at,
            "arm": spec.key,
            "retry": spec.retry,
            "phase_guard": spec.guard,
            "files": {
                "notebook_sha256": sha256(notebook_path),
                "metadata_sha256": sha256(metadata_path),
                "runtime_module_sha256": sha256(RUNTIME_MODULE),
            },
            "claim_boundary": (
                "Local matched arm only. No complete-game result or score "
                "gain is implied."
            ),
        }
        manifest_path.write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        readme_path = arm_dir / "README.md"
        readme_path.write_text(_title(spec), encoding="utf-8")
        arm_records[spec.key] = {
            **manifest["files"],
            "path": str(arm_dir),
            "retry": spec.retry,
            "phase_guard": spec.guard,
            "slug": spec.slug,
            "title": spec.title,
        }
    matrix = {
        "schema_version": 1,
        "created_at": created_at,
        "output_dir": str(output_dir),
        "base_candidate": str(BASE_DIR),
        "base_artifacts": {
            "notebook_sha256": sha256(BASE_NOTEBOOK),
            "metadata_sha256": sha256(BASE_METADATA),
            "runtime_module_sha256": sha256(RUNTIME_MODULE),
        },
        "arms": arm_records,
        "experiment": {
            "design": "retry x phase_guard with probe and RESET exposure fixed on",
            "fixed": {
                "ARC3_HYPOTHESIS_PROBE": "1",
                "EXPOSE_RESET": "1",
                "ARC3_HP_EARLY_FORK": "0",
                "ARC3_PHASE_FAILURE_HINTS": "0",
                "ARC3_IMMEDIATE_REPEAT_LATCH": "0",
                "ARC3_FIRST_ACTION_GUARD": "0",
            },
            "comparisons": [
                ["probe_guard_off", "probe_guard_on"],
                ["retry_guard_off", "retry_guard_on"],
                ["probe_guard_off", "retry_guard_off"],
                ["probe_guard_on", "retry_guard_on"],
            ],
            "target_passes_per_arm": 4,
        },
        "claim_boundary": (
            "Local four-arm packaging for a later matched phase-guard test. "
            "No kernel has been pushed or run remotely."
        ),
    }
    (output_dir / "matrix_manifest.json").write_text(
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
        "# ARC3 Phase Guard Matched Arms",
        "",
        f"Created: `{matrix['created_at']}`",
        "",
        matrix["claim_boundary"],
        "",
        "| Arm | Retry | Phase guard |",
        "|---|---:|---:|",
    ]
    for key, row in matrix["arms"].items():
        lines.append(
            f"| `{key}` | `{row['retry']}` | `{row['phase_guard']}` |"
        )
    lines.extend(
        [
            "",
            "## Design",
            "",
            "- Probe and RESET exposure are fixed on.",
            "- Early fork is off.",
            "- Hints, immediate-repeat latch, and first-action guard are off.",
            "- Four arms cross retry on/off with phase failure memory on/off.",
            "",
            "## Registration",
            "",
            "- Plan: "
            "`research/experiments/plans/phase_guard_factorial_4p.json`",
            "- Ledger: "
            "`research/experiments/PHASE_GUARD_ARMS_LEDGER.json`",
            "- Experiment card: "
            "`research/experiments/PHASE_GUARD_ARMS.md`",
            "- Readiness: "
            "`research/ARC3_PHASE_GUARD_ARMS_READINESS.json`",
            "",
            "No kernel has been pushed, run remotely, polled, or submitted.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            build_arms(args.output, force=args.force),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
