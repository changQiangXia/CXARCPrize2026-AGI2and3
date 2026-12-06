"""Build epistemic lean candidate with a structured all-history action prior."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from src.build_arc3_frontier_epistemic_lean_candidate import (
    build_metadata as build_lean_metadata,
    build_notebook as build_lean_notebook,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_duck_memory_top3prior_fork_retry_frontier_epistemic_lean"
)
NOTEBOOK_NAME = "candidate_duck_memory_fork_retry_frontier_epistemic.ipynb"
MEMORY_MARKER = "%%writefile /kaggle/arc3_solved_level_memory.py\n"
MEMORY_ACTIVATION = (
    'os.environ.setdefault("ARC3_SOLVED_LEVEL_MEMORY", "1")'
)
EPISTEMIC_MODULE = ROOT / "src" / "arc3_epistemic_controller.py"
MEMORY_MODULE = ROOT / "src" / "solved_level_memory.py"
RUNTIME_MODULE = ROOT / "src" / "arc3_runtime_postprocess.py"
EFFECT_MODEL = (
    ROOT / "models" / "arc3_counterfactual_effect_logistic_v1.json"
)
CLICK_MODEL = ROOT / "models" / "arc3_click_effect_extratrees_v1.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def _replace_once(
    text: str,
    before: str,
    after: str,
    label: str,
) -> str:
    if text.count(before) != 1:
        raise RuntimeError(
            f"{label} marker must occur exactly once"
        )
    return text.replace(before, after, 1)


def patched_memory_source(original: str | None = None) -> str:
    text = original or MEMORY_MODULE.read_text(encoding="utf-8")
    text = _replace_once(
        text,
        "HEADER = (\n",
        '''def _env_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return str(value).strip().lower() not in {"0", "false", "off", "no"}


HEADER = (
''',
        "memory header",
    )
    text = _replace_once(
        text,
        "    ask_turns: int = 2\n"
        "    max_block_chars: int = 8_000\n",
        "    ask_turns: int = 2\n"
        "    action_prior: bool = False\n"
        "    action_prior_limit: int = 3\n"
        "    action_prior_min_actions: int = 30\n"
        "    max_block_chars: int = 8_000\n",
        "memory config fields",
    )
    text = _replace_once(
        text,
        '            ask_turns=read_int("ARC3_SLM_ASK_TURNS", "2", 0),\n',
        '            ask_turns=read_int("ARC3_SLM_ASK_TURNS", "2", 0),\n'
        "            action_prior=_env_bool(\n"
        '                env.get("ARC3_SLM_ACTION_PRIOR"),\n'
        "                False,\n"
        "            ),\n"
        '            action_prior_limit=read_int(\n'
        '                "ARC3_SLM_ACTION_PRIOR_LIMIT",\n'
        '                "3",\n'
        "                1,\n"
        "            ),\n"
        '            action_prior_min_actions=read_int(\n'
        '                "ARC3_SLM_ACTION_PRIOR_MIN_ACTIONS",\n'
        '                "30",\n'
        "                1,\n"
        "            ),\n",
        "memory config env",
    )
    action_prior = r'''def action_prior(
    levels: list[dict[str, Any]],
    limit: int = 3,
    min_actions: int = 0,
) -> list[str]:
    """Rank observed control names by success-history frequency and recency."""

    aliases = {
        "ACTION1": "UP",
        "ACTION2": "DOWN",
        "ACTION3": "LEFT",
        "ACTION4": "RIGHT",
        "ACTION5": "INTERACT",
        "ACTION7": "UNDO",
        "SPACE": "INTERACT",
    }
    counts: dict[str, int] = {}
    last_seen: dict[str, int] = {}
    index = 0
    for record in levels:
        for raw in record.get("actions") or []:
            action = " ".join(str(raw).split()).upper()
            action = aliases.get(action, action)
            if (
                not action
                or action in {"RESET", "UNDO", "MOUSE"}
                or action.startswith("MOUSE(")
            ):
                continue
            counts[action] = counts.get(action, 0) + 1
            last_seen[action] = index
            index += 1
    ranked = sorted(
        counts,
        key=lambda action: (-counts[action], -last_seen[action]),
    )
    if sum(counts.values()) < max(0, int(min_actions)):
        return []
    return ranked[: max(1, min(5, int(limit)))]


'''
    text = _replace_once(
        text,
        "def render_memory(\n",
        action_prior + "def render_memory(\n",
        "memory render function",
    )
    text = _replace_once(
        text,
        "    lines.extend(\n"
        "        [\n"
        '            "Reuse these where the new level has the same controls; "\n',
        "    prior = action_prior(\n"
        "        levels,\n"
        "        config.action_prior_limit,\n"
        "        config.action_prior_min_actions,\n"
        "    )\n"
        "    if config.action_prior and prior:\n"
        "        lines.append(\n"
        '            "  Next-level control candidate prior '
        '(evidence, not command): "\n'
        '            + ", ".join(prior)\n'
        "        )\n"
        "    lines.extend(\n"
        "        [\n"
        '            "Reuse these where the new level has the same controls; "\n',
        "memory render insertion",
    )
    text = _replace_once(
        text,
        '        print(\n'
        '            "SOLVED_LEVEL_MEMORY pinned: "\n'
        '            f"{len(levels)} level(s), {len(block)} chars",\n'
        "            flush=True,\n"
        "        )\n"
        "        return True\n",
        '        print(\n'
        '            "SOLVED_LEVEL_MEMORY pinned: "\n'
        '            f"{len(levels)} level(s), {len(block)} chars",\n'
        "            flush=True,\n"
        "        )\n"
        "        if config.action_prior:\n"
        "            prior = action_prior(\n"
        "                levels,\n"
        "                config.action_prior_limit,\n"
        "                config.action_prior_min_actions,\n"
        "            )\n"
        "            if prior:\n"
        '                print(\n'
        '                    "SOLVED_LEVEL_MEMORY action_prior active "\n'
        '                    f"candidates={prior}",\n'
        "                    flush=True,\n"
        "                )\n"
        "        return True\n",
        "memory prior telemetry",
    )
    return text


def build_notebook() -> dict:
    notebook = build_lean_notebook()
    cells = copy.deepcopy(notebook["cells"])
    titles = [
        cell
        for cell in cells
        if source(cell).startswith(
            "# ARC3 Franzen Deterministic Epistemic Lean Arm"
        )
    ]
    if len(titles) != 1:
        raise RuntimeError("lean title cell must occur exactly once")
    titles[0]["source"] = lines(
        "# ARC3 Franzen Lean + Top3 Action Prior\n\n"
        "This candidate changes one memory representation relative to the "
        "deterministic epistemic lean arm. It preserves the raw winning action "
        "tails, but also appends a compact candidate set containing the three "
        "most frequent non-click controls across all solved levels in the game.\n\n"
        "The line is explicitly evidence, not a command. Exact public-route "
        "replay found weak top1 transfer but 80% control-route top3 recall for "
        "all-history frequency, so the prior is exposed only as a candidate "
        "set for current-scene reasoning.\n\n"
        "The frozen model, serving stack, fork/retry, frontier controller, "
        "deterministic epistemic tools, prediction gate, and runtime guards are "
        "otherwise unchanged. Learned effect/click priors remain disabled.\n"
    )
    memory_cells = [
        cell
        for cell in cells
        if source(cell).startswith(MEMORY_MARKER)
    ]
    if len(memory_cells) != 1:
        raise RuntimeError("solved-memory module cell must occur once")
    memory_cells[0]["source"] = lines(
        MEMORY_MARKER + patched_memory_source()
    )
    activations = [
        cell
        for cell in cells
        if MEMORY_ACTIVATION in source(cell)
        and "install_solved_level_memory(" in source(cell)
    ]
    if len(activations) != 1:
        raise RuntimeError("solved-memory activation must occur once")
    activation = source(activations[0])
    activation = _replace_once(
        activation,
        MEMORY_ACTIVATION,
        MEMORY_ACTIVATION
        + '\nos.environ.setdefault("ARC3_SLM_ACTION_PRIOR", "1")'
        + '\nos.environ.setdefault("ARC3_SLM_ACTION_PRIOR_LIMIT", "3")'
        + '\nos.environ.setdefault("ARC3_SLM_ACTION_PRIOR_MIN_ACTIONS", "30")',
        "solved-memory activation",
    )
    activations[0]["source"] = lines(activation)
    notebook["cells"] = cells
    return notebook


def build_metadata() -> dict:
    metadata = build_lean_metadata()
    metadata["id"] = (
        "intoxicatinglips/"
        "arc3-top3-action-prior-epistemic-lean"
    )
    metadata["title"] = "ARC3 Top3 Action Prior Epistemic Lean"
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
    notebook = build_notebook()
    metadata = build_metadata()
    output_dir.mkdir(parents=True, exist_ok=True)
    notebook_path.write_text(
        json.dumps(notebook, ensure_ascii=False),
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
            "candidate_duck_memory_fork_retry_frontier_epistemic_lean"
        ),
        "base_score": 30.23,
        "mechanism": [
            "all deterministic frontier evidence and runtime layers",
            "functional object roles and competing goal hypotheses",
            "hierarchical effect lookup and deterministic scene routing",
            "bounded candidate generation and advisory supervisor",
            "observed-history world-model replay verifier",
            "learned effect and click priors embedded but disabled",
            "all-history top3 control candidate prior in solved-level memory",
        ],
        "default_switches": {
            "ARC3_EPISTEMIC_CONTROLLER": "1",
            "ARC3_EPISTEMIC_ROLES": "1",
            "ARC3_EPISTEMIC_GOALS": "1",
            "ARC3_EPISTEMIC_ROUTING": "1",
            "ARC3_EPISTEMIC_SUPERVISOR": "1",
            "ARC3_EPISTEMIC_CANDIDATES": "1",
            "ARC3_EPISTEMIC_WORLD_MODEL": "1",
            "ARC3_EPISTEMIC_EFFECT_MODEL": "0",
            "ARC3_EPISTEMIC_CLICK_MODEL": "0",
            "ARC3_SOLVED_LEVEL_MEMORY": "1",
            "ARC3_SLM_ACTION_PRIOR": "1",
            "ARC3_SLM_ACTION_PRIOR_LIMIT": "3",
            "ARC3_SLM_ACTION_PRIOR_MIN_ACTIONS": "30",
        },
        "action_prior": {
            "source": "all solved-level stored action tails in the current game",
            "limit": 3,
            "min_actions": 30,
            "claim": "candidate_set_prior_only",
            "public_route_control_top3_recall": 0.80,
            "claim_boundary": (
                "Public-route matching is a proxy, not hidden score or "
                "complete-game RHAE."
            ),
        },
        "gates": {
            "prior_is_not_action_command": True,
            "raw_tail_remains_available": True,
            "learned_priors_not_default": True,
            "prediction_queue_remains_authoritative": True,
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
            "effect_model": {
                "path": str(EFFECT_MODEL),
                "sha256": sha256(EFFECT_MODEL),
            },
            "click_model": {
                "path": str(CLICK_MODEL),
                "sha256": sha256(CLICK_MODEL),
            },
        },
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
