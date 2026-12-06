"""Build the score-first deterministic ARC3 composite candidate."""

from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import json
import re
import zlib
from datetime import datetime, timezone
from pathlib import Path

from src.build_arc3_top3_action_prior_candidate import (
    build_metadata as build_top3_metadata,
    build_notebook as build_top3_notebook,
    patched_memory_source,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_duck_memory_composite_top3_phase_goal_epistemic_lean"
)
NOTEBOOK_NAME = "candidate_duck_memory_fork_retry_frontier_epistemic.ipynb"
GOAL_MODULE = ROOT / "src" / "arc3_goal_predicate_verifier.py"
EPISTEMIC_MODULE = ROOT / "src" / "arc3_epistemic_controller.py"
MEMORY_MODULE = ROOT / "src" / "solved_level_memory.py"
RUNTIME_MODULE = ROOT / "src" / "arc3_runtime_postprocess.py"
HARNESS_PATCH = ROOT / "research" / "dprime_harness_changes.patch"
EFFECT_MODEL = (
    ROOT / "models" / "arc3_counterfactual_effect_logistic_v1.json"
)
CLICK_MODEL = ROOT / "models" / "arc3_click_effect_extratrees_v1.json"

PHASE_ANCHOR = 'os.environ.setdefault("ARC3_GUARDS_FROM_LEVEL", "2")'
GOAL_MARKER = "%%writefile /kaggle/arc3_goal_predicate_verifier.py\n"
EPISTEMIC_MARKER = "%%writefile /kaggle/arc3_epistemic_controller.py\n"
COMPRESSED_MARKER = "# ARC3_EMBEDDED_FILE_V1 "


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def find_unique(cells: list[dict], predicate) -> int:
    matches = [
        index for index, cell in enumerate(cells) if predicate(source(cell))
    ]
    if len(matches) != 1:
        raise RuntimeError(f"expected exactly one cell, found {len(matches)}")
    return matches[0]


def _replace_once(
    text: str,
    before: str,
    after: str,
    label: str,
) -> str:
    if text.count(before) != 1:
        raise RuntimeError(f"{label} must occur exactly once")
    return text.replace(before, after, 1)


def goal_activation() -> str:
    return r'''
# Install the advisory observed-goal predicate verifier.
import json as _goal_json
import os as _goal_os
import sys as _goal_sys
from pathlib import Path as _GoalPath

_goal_os.environ.setdefault("ARC3_GOAL_PREDICATE_VERIFIER", "1")
_GOAL_ENABLED = (
    _goal_os.environ.get("ARC3_GOAL_PREDICATE_VERIFIER", "1")
    .strip()
    .lower()
    not in {"0", "false", "off", "no"}
)
_goal_sys.path.insert(0, "/kaggle")
import arc3_goal_predicate_verifier as _goal_verifier
import inference.agent.tool_agent as _goal_tool_agent
from inference.agent import python_tool_sandbox as _goal_sandbox

_GOAL_STATUS_PATH = _GoalPath(
    "/kaggle/working/goal_predicate_verifier_status.json"
)
try:
    _GOAL_STATUS = _goal_verifier.install(
        _goal_tool_agent.ToolAgent,
        _goal_sandbox,
        strict=True,
        status_path=_GOAL_STATUS_PATH,
        enabled=_GOAL_ENABLED,
    )
except Exception as _goal_exc:
    _GOAL_STATUS = {
        "installed": False,
        "enabled": True,
        "reason": f"activation_error: {_goal_exc!r}",
    }
    _GOAL_STATUS_PATH.write_text(
        _goal_json.dumps(_GOAL_STATUS, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    raise

print("GOAL_PREDICATE_VERIFIER_STATUS", _GOAL_STATUS, flush=True)
if _GOAL_ENABLED and not _GOAL_STATUS.get("installed"):
    raise RuntimeError(
        f"goal predicate verifier failed to install: {_GOAL_STATUS}"
    )
'''.strip()


def compress_writefile_cells(notebook: dict) -> dict:
    """Compress large notebook source files below Kaggle's upload limit."""

    compressed = copy.deepcopy(notebook)
    for cell in compressed["cells"]:
        text = source(cell)
        match = re.match(
            r"%%writefile\s+(\S+)\s*\n(.*)$",
            text,
            re.DOTALL,
        )
        if match is None or len(text.encode("utf-8")) < 10_000:
            continue
        target = match.group(1)
        body = match.group(2).encode("utf-8")
        payload = base64.b64encode(zlib.compress(body, 9)).decode("ascii")
        digest = hashlib.sha256(body).hexdigest()
        cell["source"] = lines(
            f"{COMPRESSED_MARKER}{target}\n"
            "import base64 as _arc3_b64\n"
            "import hashlib as _arc3_hashlib\n"
            "import zlib as _arc3_zlib\n"
            "from pathlib import Path as _Arc3Path\n"
            f"_ARC3_EXPECTED_SHA256 = {digest!r}\n"
            f"_ARC3_PAYLOAD = {payload!r}\n"
            "_ARC3_BODY = _arc3_zlib.decompress(\n"
            "    _arc3_b64.b64decode(_ARC3_PAYLOAD)\n"
            ")\n"
            "assert _arc3_hashlib.sha256(_ARC3_BODY).hexdigest() == "
            "_ARC3_EXPECTED_SHA256\n"
            f"_ARC3_PATH = _Arc3Path({target!r})\n"
            "_ARC3_PATH.parent.mkdir(parents=True, exist_ok=True)\n"
            "_ARC3_PATH.write_bytes(_ARC3_BODY)\n"
        )
    return compressed


def embedded_file_source(notebook: dict, target: str) -> tuple[str, int]:
    """Return one decompressed embedded file and its match count."""

    prefix = COMPRESSED_MARKER + target + "\n"
    matches = [
        source(cell)
        for cell in notebook.get("cells", [])
        if source(cell).startswith(prefix)
    ]
    if len(matches) != 1:
        return "", len(matches)
    text = matches[0]
    payload_match = re.search(
        r"^_ARC3_PAYLOAD = '([A-Za-z0-9+/=]+)'$",
        text,
        re.MULTILINE,
    )
    digest_match = re.search(
        r"^_ARC3_EXPECTED_SHA256 = '([0-9a-f]{64})'$",
        text,
        re.MULTILINE,
    )
    if payload_match is None or digest_match is None:
        return "", 0
    decoded = zlib.decompress(
        base64.b64decode(payload_match.group(1))
    )
    if hashlib.sha256(decoded).hexdigest() != digest_match.group(1):
        return "", 0
    return decoded.decode("utf-8"), 1


def build_notebook() -> dict:
    notebook = build_top3_notebook()
    cells = copy.deepcopy(notebook["cells"])
    title_index = find_unique(
        cells,
        lambda text: text.startswith(
            "# ARC3 Franzen Lean + Top3 Action Prior"
        ),
    )
    cells[title_index]["source"] = lines(
        "# ARC3 Score-First Deterministic Composite\n\n"
        "This candidate stacks the deterministic mechanisms that survived "
        "local falsification. It preserves the frozen Franzen/Duck/Qwen "
        "serving stack and co-enables:\n\n"
        "- solved-level memory with an all-history top3 control prior;\n"
        "- level-1 fork/retry and the observed-history frontier controller;\n"
        "- deterministic object roles, goal hypotheses, routing, bounded "
        "candidate generation, supervisor advice, and world-model verification;\n"
        "- reversible phase-aware failure memory keyed by the previous three "
        "action/effect transitions;\n"
        "- an advisory observed-goal predicate verifier that cannot execute "
        "environment actions while evaluating a predicate.\n\n"
        "The learned effect/click priors, recovery hints, action-step-mod-4 "
        "phase key, R100 memory compression, and autonomous fallback policies "
        "remain disabled. The prompt/memory, runtime guard, and sandbox "
        "verifier occupy separate integration surfaces; no mechanism is allowed "
        "to bypass the authoritative prediction queue.\n\n"
        "This is a stacked score hypothesis. It has no remote score, and the "
        "scored 30.23 result belongs to memory-v3 rather than this candidate.\n"
    )

    frontier_index = find_unique(
        cells,
        lambda text: PHASE_ANCHOR in text
        and "ARC3_FRONTIER_CONTROLLER_STATUS" in text,
    )
    frontier = source(cells[frontier_index])
    if frontier.count(PHASE_ANCHOR) != 1:
        raise RuntimeError("frontier activation anchor must occur once")
    replacement = (
        PHASE_ANCHOR
        + "\n"
        + 'os.environ.setdefault("ARC3_PHASE_FAILURE_GUARD", "1")\n'
        + 'os.environ.setdefault("ARC3_PHASE_FAILURE_HINTS", "0")\n'
        + 'os.environ.setdefault("ARC3_PHASE_FAILURE_HISTORY", "3")\n'
        + 'os.environ.setdefault("ARC3_PHASE_FAILURE_MAX_KEYS", "128")\n'
        + 'os.environ.setdefault("ARC3_PHASE_FAILURE_HINT_LIMIT", "2")'
    )
    cells[frontier_index]["source"] = lines(
        frontier.replace(PHASE_ANCHOR, replacement, 1)
    )

    setup_index = find_unique(
        cells,
        lambda text: "# model and dataset paths" in text
        and "ORIG_BUNDLE_DIR" in text,
    )
    setup = source(cells[setup_index])
    before_paths = (
        "# model and dataset paths\n"
        "WHEELHOUSE_DIR    = "
        "'/kaggle/input/datasets/dfranzen/pennyroyal-v253'\n"
        "MODEL_DIR         = "
        "'/kaggle/input/models/dfranzen/"
        "intel-qwen3.8-flash-next-w4a16-autoround/"
        "transformers/default/1'\n"
        "DRAFT_MODEL_DIR   = "
        "'/kaggle/input/models/dfranzen/"
        "albucino-qwen3-8-flash-next-drafter/transformers/default/1'\n"
        "ORIG_BUNDLE_DIR   = "
        "'/kaggle/input/datasets/dfranzen/"
        "taaf-kaggle-source-bundle-copy'\n"
    )
    after_paths = r'''# model and dataset paths
def _resolve_arc3_input(label, marker, hints, direct):
    """Resolve a mounted input by direct aliases, then a unique file marker."""
    direct = [Path(path) for path in direct]
    for path in direct:
        if path.exists():
            print(f"ARC3_INPUT {label}: {path} (direct)", flush=True)
            return str(path)
    hints = tuple(str(item).lower() for item in hints)
    matches = []
    for root, dirs, files in os.walk("/kaggle/input"):
        if marker in files:
            matches.append(Path(root))
    unique_matches = []
    for path in matches:
        resolved = path.resolve()
        if resolved not in unique_matches:
            unique_matches.append(resolved)
    hinted = [
        path
        for path in unique_matches
        if any(hint in str(path).lower() for hint in hints)
    ]
    pool = hinted or unique_matches
    if len(pool) == 1:
        print(f"ARC3_INPUT {label}: {pool[0]} (marker)", flush=True)
        return str(pool[0])
    input_root = Path("/kaggle/input")
    available = (
        sorted(path.name for path in input_root.iterdir())
        if input_root.is_dir()
        else []
    )
    raise FileNotFoundError(
        f"Cannot unique-resolve ARC3 input {label!r}; "
        f"direct={[str(path) for path in direct]}, "
        f"marker_matches={[str(path) for path in pool]}, "
        f"/kaggle/input={available}"
    )


WHEELHOUSE_DIR = _resolve_arc3_input(
    "pennyroyal-wheelhouse",
    "requirements.lock",
    ("pennyroyal-v253",),
    (
        "/kaggle/input/datasets/dfranzen/pennyroyal-v253",
        "/kaggle/input/pennyroyal-v253",
        "/kaggle/input/datasets/pennyroyal-v253",
    ),
)
MODEL_DIR = _resolve_arc3_input(
    "target-model",
    "model.safetensors.index.json",
    ("intel-qwen3.8-flash-next-w4a16-autoround",),
    (
        "/kaggle/input/models/dfranzen/"
        "intel-qwen3.8-flash-next-w4a16-autoround/transformers/default/1",
        "/kaggle/input/intel-qwen3.8-flash-next-w4a16-autoround/"
        "transformers/default/1",
        "/kaggle/input/intel-qwen3.8-flash-next-w4a16-autoround/"
        "Transformers/default/1",
    ),
)
DRAFT_MODEL_DIR = _resolve_arc3_input(
    "draft-model",
    "model.safetensors.index.json",
    ("albucino-qwen3-8-flash-next-drafter",),
    (
        "/kaggle/input/models/dfranzen/"
        "albucino-qwen3-8-flash-next-drafter/transformers/default/1",
        "/kaggle/input/albucino-qwen3-8-flash-next-drafter/"
        "transformers/default/1",
        "/kaggle/input/albucino-qwen3-8-flash-next-drafter/"
        "Transformers/default/1",
    ),
)
ORIG_BUNDLE_DIR = _resolve_arc3_input(
    "taaf-source-bundle",
    "benchmark_initial.pkl",
    ("taaf-kaggle-source-bundle-copy",),
    (
        "/kaggle/input/datasets/dfranzen/"
        "taaf-kaggle-source-bundle-copy",
        "/kaggle/input/taaf-kaggle-source-bundle-copy",
        "/kaggle/input/datasets/taaf-kaggle-source-bundle-copy",
    ),
)
'''
    setup = _replace_once(
        setup,
        before_paths,
        after_paths,
        "Kaggle input path block",
    )
    cells[setup_index]["source"] = lines(setup)

    arc_runtime_index = find_unique(
        cells,
        lambda text: "# Install the ARC runtime from the bundled competition wheels."
        in text,
    )
    cells[arc_runtime_index]["source"] = lines(
        r"""# Install the ARC runtime from the bundled competition wheels.
# Kaggle may expose competition data through either legacy or compact mounts.


def _resolve_arc3_named_dir(name, direct):
    for raw in direct:
        path = Path(raw)
        if path.is_dir():
            print(f"ARC3_INPUT {name}: {path} (direct)", flush=True)
            return path
    matches = []
    for root, dirs, files in os.walk("/kaggle/input"):
        if name in dirs:
            path = Path(root, name).resolve()
            if path not in matches:
                matches.append(path)
    if len(matches) == 1:
        print(f"ARC3_INPUT {name}: {matches[0]} (marker)", flush=True)
        return matches[0]
    available = sorted(
        path.name for path in Path("/kaggle/input").iterdir()
    )
    raise FileNotFoundError(
        f"Cannot unique-resolve ARC3 input {name!r}; "
        f"direct={[str(path) for path in direct]}, "
        f"marker_matches={[str(path) for path in matches]}, "
        f"/kaggle/input={available}"
    )


ARC_WHEELS_DIR = _resolve_arc3_named_dir(
    "arc3-competition-wheels",
    (
        "/kaggle/input/competitions/"
        "arc-prize-2026-arc-agi-3/arc_agi_3_wheels",
        "/kaggle/input/arc-prize-2026-arc-agi-3/"
        "arc_agi_3_wheels",
        "/kaggle/input/arc_agi_3_wheels",
    ),
)
subprocess.check_call(
    [
        sys.executable,
        "-m",
        "pip",
        "install",
        "--quiet",
        "--no-index",
        "--no-warn-conflicts",
        "--disable-pip-version-check",
        "--find-links",
        str(ARC_WHEELS_DIR),
        "arc-agi",
    ],
    stdout=subprocess.DEVNULL,
)
"""
    )

    epistemic_index = find_unique(
        cells,
        lambda text: text.startswith(EPISTEMIC_MARKER),
    )
    cells.insert(
        epistemic_index + 1,
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": lines(
                GOAL_MARKER + GOAL_MODULE.read_text(encoding="utf-8")
            ),
        },
    )
    activation_index = find_unique(
        cells,
        lambda text: "ARC3_EPISTEMIC_CONTROLLER" in text
        and "epistemic_controller_status.json" in text
        and "install(" in text,
    )
    cells.insert(
        activation_index + 1,
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": lines(goal_activation() + "\n"),
        },
    )
    game_cells = [
        index
        for index, cell in enumerate(cells)
        if "competition_env_files" in source(cell)
        and "environment_files" in source(cell)
    ]
    if len(game_cells) != 1:
        raise RuntimeError("offline environment path cell must occur once")
    game_index = game_cells[0]
    game_source = source(cells[game_index])
    fixed_env_path = (
        '    competition_env_files = str(Path('
        '"/kaggle/input/competitions/'
        'arc-prize-2026-arc-agi-3/arc_agi_3_wheels")'
        '.parent / "environment_files")'
    )
    game_source = _replace_once(
        game_source,
        fixed_env_path,
        '    competition_env_files = str(\n'
        '        Path(ARC_WHEELS_DIR).parent / "environment_files"\n'
        '    )\n'
        '    if not Path(competition_env_files).is_dir():\n'
        '        raise FileNotFoundError(\n'
        '            f"Offline environment_files missing beside "\n'
        '            f"ARC_WHEELS_DIR={ARC_WHEELS_DIR}"\n'
        '        )',
        "competition environment path",
    )
    cells[game_index]["source"] = lines(game_source)
    notebook["cells"] = cells
    return notebook


def build_metadata() -> dict:
    metadata = build_top3_metadata()
    metadata["id"] = (
        "intoxicatinglips/"
        "arc3-score-first-deterministic-composite"
    )
    metadata["title"] = "ARC3 Score-First Deterministic Composite"
    metadata["code_file"] = NOTEBOOK_NAME
    return metadata


def build(output_dir: Path = OUTPUT_DIR, *, force: bool = False) -> dict:
    output_dir = output_dir.resolve()
    notebook_path = output_dir / NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    manifest_path = output_dir / "candidate_manifest.json"
    if not force and any(
        path.exists()
        for path in (notebook_path, metadata_path, manifest_path)
    ):
        raise RuntimeError(f"candidate output already exists: {output_dir}")
    notebook = compress_writefile_cells(build_notebook())
    metadata = build_metadata()
    output_dir.mkdir(parents=True, exist_ok=True)
    notebook_path.write_text(
        json.dumps(
            notebook,
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        encoding="utf-8",
    )
    metadata_path.write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "base_candidate": (
            "candidate_duck_memory_top3prior_"
            "fork_retry_frontier_epistemic_lean"
        ),
        "nearest_local_reference": (
            "candidate_duck_memory_top3prior_"
            "fork_retry_frontier_epistemic_lean"
        ),
        "scored_reference": "candidate_duck_memory",
        "required_ablation": {
            "phase_failure_guard_off": (
                "same notebook with ARC3_PHASE_FAILURE_GUARD=0"
            ),
            "goal_verifier_off": (
                "same notebook with ARC3_GOAL_PREDICATE_VERIFIER=0"
            ),
            "both_off": (
                "nearest reference stack without the phase guard or goal verifier"
            ),
        },
        "base_score": 30.23,
        "stacked_mechanisms": True,
        "single_variable": False,
        "mechanism": [
            "solved-level memory with bounded all-history top3 control prior",
            "level-1 early fork and one-shot reset retry",
            "lossless frontier evidence, playbook, and prediction-checked queues",
            "functional object roles and competing goal hypotheses",
            "hierarchical effect lookup and deterministic scene routing",
            "bounded candidate generation and an advisory supervisor",
            "observed-history world-model replay verification",
            "reversible phase-aware no-op/HUD failure memory",
            "observed-boundary goal-predicate verifier",
        ],
        "default_switches": {
            "ARC3_SOLVED_LEVEL_MEMORY": "1",
            "ARC3_SLM_ACTION_PRIOR": "1",
            "ARC3_SLM_ACTION_PRIOR_LIMIT": "3",
            "ARC3_SLM_ACTION_PRIOR_MIN_ACTIONS": "30",
            "ARC3_HYPOTHESIS_PROBE": "1",
            "ARC3_HP_EARLY_FORK": "1",
            "ARC3_HP_LEVEL1_RETRY": "1",
            "ARC3_EPISTEMIC_CONTROLLER": "1",
            "ARC3_EPISTEMIC_ROLES": "1",
            "ARC3_EPISTEMIC_GOALS": "1",
            "ARC3_EPISTEMIC_ROUTING": "1",
            "ARC3_EPISTEMIC_SUPERVISOR": "1",
            "ARC3_EPISTEMIC_CANDIDATES": "1",
            "ARC3_EPISTEMIC_WORLD_MODEL": "1",
            "ARC3_EPISTEMIC_EFFECT_MODEL": "0",
            "ARC3_EPISTEMIC_CLICK_MODEL": "0",
            "ARC3_PHASE_FAILURE_GUARD": "1",
            "ARC3_PHASE_FAILURE_HINTS": "0",
            "ARC3_PHASE_FAILURE_HISTORY": "3",
            "ARC3_PHASE_FAILURE_MAX_KEYS": "128",
            "ARC3_GOAL_PREDICATE_VERIFIER": "1",
        },
        "excluded_by_default": {
            "ARC3_EPISTEMIC_EFFECT_MODEL": (
                "learned autonomous policy failed complete-game gates"
            ),
            "ARC3_EPISTEMIC_CLICK_MODEL": (
                "learned autonomous policy failed complete-game gates"
            ),
            "ARC3_PHASE_FAILURE_HINTS": (
                "ranked recovery hints underperformed random legal actions"
            ),
            "ARC3_PHASE_FAILURE_KEY_MODE": (
                "action-step-mod-4 has a known later-success conflict; "
                "default context key retained"
            ),
            "ARC3_SLM_REASONING_CHARS": (
                "R100 is a memory representation alternative, not a stack"
            ),
        },
        "integration": {
            "prompt_memory": "solved-level memory + top3 candidate prior",
            "runtime_action_guard": (
                "reversible phase-aware no-op/HUD failure memory"
            ),
            "sandbox_verification": (
                "goal predicates are advisory and action calls are blocked "
                "only during predicate evaluation"
            ),
            "authoritative_action_path": (
                "prediction-checked queue and frozen solver remain authoritative"
            ),
        },
        "local_evaluation_status": {
            "panels_run": [],
            "screens_passed": [],
            "multi_pass_rhae": None,
            "local_panel_evaluation_performed": False,
            "blocker": (
                "No matched candidate run exists, and the exact production "
                "serving stack cannot be deployed reliably in the local "
                "32 GiB vGPU."
            ),
        },
        "gates": {
            "learned_priors_not_default": True,
            "recovery_hints_not_default": True,
            "mod4_alternative_not_enabled": True,
            "top3_prior_is_candidate_set_only": True,
            "phase_failure_guard_is_reversible": True,
            "goal_predicate_is_advisory": True,
            "world_model_requires_exact_observed_replay": True,
            "no_kaggle_polling": True,
            "no_remote_dev_or_submission": True,
        },
        "files": {
            "notebook": {
                "path": str(notebook_path),
                "sha256": sha256(notebook_path),
            },
            "metadata": {
                "path": str(metadata_path),
                "sha256": sha256(metadata_path),
            },
            "patched_memory_source_sha256": hashlib.sha256(
                patched_memory_source().encode("utf-8")
            ).hexdigest(),
            "goal_module": {
                "path": str(GOAL_MODULE),
                "sha256": sha256(GOAL_MODULE),
            },
            "epistemic_module": {
                "path": str(EPISTEMIC_MODULE),
                "sha256": sha256(EPISTEMIC_MODULE),
            },
            "memory_module": {
                "path": str(MEMORY_MODULE),
                "sha256": sha256(MEMORY_MODULE),
            },
            "runtime_module": {
                "path": str(RUNTIME_MODULE),
                "sha256": sha256(RUNTIME_MODULE),
            },
            "harness_patch": {
                "path": str(HARNESS_PATCH),
                "sha256": sha256(HARNESS_PATCH),
            },
            "effect_model": {
                "path": str(EFFECT_MODEL),
                "sha256": sha256(EFFECT_MODEL),
            },
            "click_model": {
                "path": str(CLICK_MODEL),
                "sha256": sha256(CLICK_MODEL),
            },
        },
        "upload": {
            "notebook_bytes": notebook_path.stat().st_size,
            "limit_bytes": 1_000_000,
            "below_limit": notebook_path.stat().st_size < 1_000_000,
            "large_writefile_cells_compressed": True,
        },
        "claim_boundary": (
            "Locally validated stacked hypothesis only. No remote score, "
            "complete-game result, hidden-score improvement, or submission "
            "authorization is implied."
        ),
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            build(args.output, force=args.force),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
