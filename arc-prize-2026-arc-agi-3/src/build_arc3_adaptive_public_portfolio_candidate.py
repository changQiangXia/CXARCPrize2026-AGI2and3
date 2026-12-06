"""Build the memory-v3-based adaptive public-trick portfolio candidate."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_composite_candidate import (
    compress_writefile_cells,
    find_unique,
    lines,
    sha256,
    source,
)
from src.build_arc3_nonregressive_candidate import (
    build_metadata as build_base_metadata,
    build_notebook as build_base_notebook,
)
from src.arc3_public_trick_portfolio import PUBLIC_TRICKS
from src.build_arc3_evidence_loop_candidate import (
    _configure_runtime_resilience,
    _install_scoring_startup_hardening,
    _install_startup_keepalive,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "kaggle_kernels" / "candidate_duck_memory_adaptive_public"
NOTEBOOK_NAME = "candidate_duck_memory_adaptive_public.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-memory-adaptive-public"
KERNEL_TITLE = "ARC3 Memory Adaptive Public Portfolio"
ADAPTIVE_MODULE = ROOT / "src" / "arc3_adaptive_context_budget.py"
PORTFOLIO_MODULE = ROOT / "src" / "arc3_public_trick_portfolio.py"
PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "arc3_adaptive_public_portfolio_20261029.json"
)

VARIANTS = {
    "adaptive": {
        "id": KERNEL_ID,
        "title": KERNEL_TITLE,
        "code_file": NOTEBOOK_NAME,
        "output": OUTPUT_DIR,
    },
    "adaptive_floor": {
        "id": "intoxicatinglips/arc3-memory-adaptive-floor",
        "title": "ARC3 Memory Adaptive Floor",
        "code_file": "candidate_duck_memory_adaptive_floor.ipynb",
        "output": (
            ROOT / "kaggle_kernels" / "candidate_duck_memory_adaptive_floor"
        ),
    },
    "v3": {
        "id": "intoxicatinglips/arc3-memory-adaptive-v3-control",
        "title": "ARC3 Memory Adaptive V3 Control",
        "code_file": "arc3_memory_adaptive_v3_control.ipynb",
        "output": (
            ROOT / "kaggle_kernels" / "arc3_memory_adaptive_v3_control"
        ),
    },
}


def _replace_once(text: str, before: str, after: str, label: str) -> str:
    if text.count(before) != 1:
        raise RuntimeError(
            f"{label} must occur exactly once; found {text.count(before)}"
        )
    return text.replace(before, after, 1)


def _adaptive_profile_block() -> str:
    return r'''if _PROFILE == "adaptive_floor":
    _PROFILE_SETTINGS = {
        "ARC3_SOLVED_LEVEL_MEMORY": "1",
        "ARC3_SLM_ACTION_PRIOR": "0",
        "ARC3_SLM_ACTION_PRIOR_MIN_TOP3_MASS": "0.0",
        "ARC3_SLM_ACTION_PRIOR_EVIDENCE_ACTIONS": "30",
        "ARC3_SLM_ACTION_PRIOR_RANKER": "frequency",
        "ARC3_SLM_MAX_ACTIONS": "30",
        "ARC3_SLM_REASONING_CHARS": "900",
        "ARC3_HYPOTHESIS_PROBE": "0",
        "ARC3_HP_CONTEXT_DRAIN": "0",
        "ARC3_HP_EARLY_FORK": "0",
        "ARC3_HP_LEVEL1_RETRY": "0",
        "ARC3_HP_LEVEL1_RETRY_STAGED": "0",
        "ARC3_NOOP_REPEAT_GUARD": "0",
        "ARC3_DEATH_REPEAT_GUARD": "0",
        "EXPOSE_RESET": "0",
        "ARC3_PREDICTION_GATE": "0",
        "ARC3_EPISODIC_MEMORY": "0",
        "ARC3_RUNTIME_POSTPROCESS": "0",
        "ARC3_PHASE_FAILURE_GUARD": "0",
        "ARC3_TOOL_RISK_CONTROL": "0",
        "ARC3_EPISTEMIC_CONTROLLER": "0",
        "ARC3_GOAL_PREDICATE_VERIFIER": "0",
        "ARC3_EPISTEMIC_EFFECT_MODEL": "0",
        "ARC3_EPISTEMIC_CLICK_MODEL": "0",
        "ARC3_ADAPTIVE_CONTEXT_BUDGET": "1",
        "ARC3_ADAPTIVE_CONTEXT_MIN_TOKENS": "65536",
        "ARC3_ADAPTIVE_CONTEXT_MAX_TOKENS": str(max(1024, int(_profile_os.environ.get("LOCAL_ANALYZER_CONTEXT_WINDOW", "131072")) - int(_profile_os.environ.get("LOCAL_ANALYZER_MAX_OUTPUT", "12288")) - 512)),
        "ARC3_ADAPTIVE_CONTEXT_INITIAL_TOKENS": "106496",
        "ARC3_ADAPTIVE_CONTEXT_STEP_TOKENS": "8192",
        "ARC3_ADAPTIVE_DRAIN_MIN_TOKENS": "24576",
        "ARC3_ADAPTIVE_DRAIN_MAX_TOKENS": "58368",
        "ARC3_ADAPTIVE_DRAIN_RATIO": "0.49",
        "ARC3_ADAPTIVE_CONTEXT_ADJUST_TURNS": "2",
        "ARC3_ADAPTIVE_CACHE_HIT_LOW": "0.50",
        "ARC3_ADAPTIVE_CACHE_HIT_HEALTHY": "0.70",
        "ARC3_ADAPTIVE_CONTEXT_PROGRESS_TOKEN_HORIZON": "220000",
        "ARC3_ADAPTIVE_CONTEXT_PROGRESS_TURN_HORIZON": "8",
        "ARC3_ADAPTIVE_IMAGE_MIN_SCALE": "4",
        "ARC3_ADAPTIVE_IMAGE_MAX_SCALE": "10",
        "ARC3_ADAPTIVE_IMAGE_INITIAL_SCALE": "10",
        "ARC3_ADAPTIVE_IMAGE_SHARE_HIGH": "0.17",
        "ARC3_ADAPTIVE_IMAGE_SHARE_LOW": "0.10",
        "ARC3_ADAPTIVE_IMAGE_HIGH_SHARE_TURNS": "2",
        "ARC3_ADAPTIVE_IMAGE_DOWNGRADES_PER_LEVEL": "2",
        "ARC3_ADAPTIVE_IMAGE_RESTORE_COOLDOWN_TURNS": "4",
        "ARC3_ADAPTIVE_MAX_BUDGET_CHANGES_PER_LEVEL": "8",
        "ARC3_CALIBRATE_TEXT_TOKENS": "1",
        "ARC3_IMAGE_TOKEN_ESTIMATE": "1",
    }
elif _PROFILE == "adaptive":
    _PROFILE_SETTINGS = {
        "ARC3_SOLVED_LEVEL_MEMORY": "1",
        "ARC3_SLM_ACTION_PRIOR": "1",
        "ARC3_SLM_ACTION_PRIOR_MIN_TOP3_MASS": "0.8",
        "ARC3_SLM_ACTION_PRIOR_EVIDENCE_ACTIONS": "30",
        "ARC3_SLM_ACTION_PRIOR_RANKER": "bayesian_ucb",
        "ARC3_SLM_MAX_ACTIONS": "30",
        "ARC3_SLM_REASONING_CHARS": "900",
        "ARC3_HYPOTHESIS_PROBE": "1",
        "ARC3_HP_CONTEXT_DRAIN": "0",
        "ARC3_HP_EARLY_FORK": "0",
        "ARC3_HP_NO_PROGRESS_ACTIONS": "1000000000",
        "ARC3_HP_REPEAT_ACTIONS": "0",
        "ARC3_HP_LEVEL1_RETRY": "1",
        "ARC3_HP_LEVEL1_RETRY_ACTIONS": "170",
        "ARC3_HP_LEVEL1_RETRY_STAGED": "1",
        "ARC3_HP_LEVEL1_RETRY_EARLY_ACTIONS": "120",
        "ARC3_HP_LEVEL1_RETRY_STAGNATION_THRESHOLD": "0.25",
        "ARC3_HP_LEVEL1_RETRY_STAGNATION_WINDOW": "20",
        "ARC3_NOOP_REPEAT_GUARD": "1",
        "ARC3_DEATH_REPEAT_GUARD": "0",
        "EXPOSE_RESET": "1",
        "ARC3_PREDICTION_GATE": "0",
        "ARC3_EPISODIC_MEMORY": "0",
        "ARC3_RUNTIME_POSTPROCESS": "1",
        "ARC3_PHASE_FAILURE_GUARD": "1",
        "ARC3_PHASE_FAILURE_MIN_SUPPORT": "2",
        "ARC3_PHASE_FAILURE_MAX_SUCCESS_PROBABILITY": "0.2",
        "ARC3_PHASE_FAILURE_HINTS": "0",
        "ARC3_TOOL_RISK_CONTROL": "1",
        "ARC3_TOOL_RISK_DRIFT_FRACTION": "0.8",
        "ARC3_TOOL_RISK_DRIFT_MIN_CALLS": "5",
        "ARC3_TOOL_RISK_DRIFT_COOLDOWN_SECONDS": "120",
        "ARC3_TOOL_RISK_DRIFT_MAX_COOLDOWN_SECONDS": "600",
        "ARC3_EPISTEMIC_CONTROLLER": "0",
        "ARC3_GOAL_PREDICATE_VERIFIER": "0",
        "ARC3_EPISTEMIC_EFFECT_MODEL": "0",
        "ARC3_EPISTEMIC_CLICK_MODEL": "0",
        "ARC3_ADAPTIVE_CONTEXT_BUDGET": "1",
        "ARC3_ADAPTIVE_CONTEXT_MIN_TOKENS": "65536",
        "ARC3_ADAPTIVE_CONTEXT_MAX_TOKENS": str(max(1024, int(_profile_os.environ.get("LOCAL_ANALYZER_CONTEXT_WINDOW", "131072")) - int(_profile_os.environ.get("LOCAL_ANALYZER_MAX_OUTPUT", "12288")) - 512)),
        "ARC3_ADAPTIVE_CONTEXT_INITIAL_TOKENS": "106496",
        "ARC3_ADAPTIVE_CONTEXT_STEP_TOKENS": "8192",
        "ARC3_ADAPTIVE_DRAIN_MIN_TOKENS": "24576",
        "ARC3_ADAPTIVE_DRAIN_MAX_TOKENS": "58368",
        "ARC3_ADAPTIVE_DRAIN_RATIO": "0.49",
        "ARC3_ADAPTIVE_CONTEXT_ADJUST_TURNS": "2",
        "ARC3_ADAPTIVE_CACHE_HIT_LOW": "0.50",
        "ARC3_ADAPTIVE_CACHE_HIT_HEALTHY": "0.70",
        "ARC3_ADAPTIVE_CONTEXT_PROGRESS_TOKEN_HORIZON": "220000",
        "ARC3_ADAPTIVE_CONTEXT_PROGRESS_TURN_HORIZON": "8",
        "ARC3_ADAPTIVE_IMAGE_MIN_SCALE": "4",
        "ARC3_ADAPTIVE_IMAGE_MAX_SCALE": "10",
        "ARC3_ADAPTIVE_IMAGE_INITIAL_SCALE": "10",
        "ARC3_ADAPTIVE_IMAGE_SHARE_HIGH": "0.17",
        "ARC3_ADAPTIVE_IMAGE_SHARE_LOW": "0.10",
        "ARC3_ADAPTIVE_IMAGE_HIGH_SHARE_TURNS": "2",
        "ARC3_ADAPTIVE_IMAGE_DOWNGRADES_PER_LEVEL": "2",
        "ARC3_ADAPTIVE_IMAGE_RESTORE_COOLDOWN_TURNS": "4",
        "ARC3_ADAPTIVE_MAX_BUDGET_CHANGES_PER_LEVEL": "8",
        "ARC3_CALIBRATE_TEXT_TOKENS": "1",
        "ARC3_IMAGE_TOKEN_ESTIMATE": "1",
    }
'''


def _patch_profile_cell(text: str, *, default_profile: str) -> str:
    if default_profile not in VARIANTS:
        raise ValueError(f"unknown adaptive candidate profile: {default_profile}")
    text = _replace_once(
        text,
        '_profile_os.environ.get("ARC3_COMPOSITE_PROFILE", "safe")',
        (
            '_profile_os.environ.get("ARC3_COMPOSITE_PROFILE", '
            f'"{default_profile}")'
        ),
        "default adaptive profile",
    )
    text = _replace_once(
        text,
        'if _PROFILE not in {"v3", "safe", "merged", "full"}:',
        (
            'if _PROFILE not in {"v3", "adaptive_floor", '
            '"adaptive", "safe", "merged", "full"}:'
        ),
        "allowed adaptive profiles",
    )
    text = _replace_once(
        text,
        '        f"ARC3_COMPOSITE_PROFILE={_PROFILE!r} unknown; using safe",',
        '        f"ARC3_COMPOSITE_PROFILE={_PROFILE!r} unknown; using adaptive",',
        "unknown profile fallback message",
    )
    text = _replace_once(
        text,
        '    _PROFILE = "safe"\n\nif _PROFILE == "v3":',
        '    _PROFILE = "adaptive"\n\n'
        + _adaptive_profile_block()
        + '\nelif _PROFILE == "v3":',
        "insert adaptive profiles",
    )
    text = _replace_once(
        text,
        '        "ARC3_EPISTEMIC_CLICK_MODEL": "0",\n'
        "    }\n"
        'elif _PROFILE == "full":',
        '        "ARC3_EPISTEMIC_CLICK_MODEL": "0",\n'
        '        "ARC3_ADAPTIVE_CONTEXT_BUDGET": "0",\n'
        "    }\n"
        'elif _PROFILE == "full":',
        "v3 adaptive context disable",
    )
    text = _replace_once(
        text,
        '    "merged_profile_available": True,\n}',
        '    "merged_profile_available": True,\n'
        '    "adaptive_profile_available": True,\n'
        '    "adaptive_floor_profile_available": True,\n'
        '    "degradation_fallback": "exact memory-v3 method set",\n}',
        "profile status fields",
    )
    return text


def _adaptive_activation_source() -> str:
    return r'''
# Install bounded per-agent adaptive context controls after frozen memory-v3.
import json as _acb_json
import os as _acb_os
import sys as _acb_sys
from pathlib import Path as _ACBPath

_acb_sys.path.insert(0, "/kaggle")
import arc3_adaptive_context_budget as _acb
import arc3_public_trick_portfolio as _public_tricks
import inference.agent.tool_agent as _acb_tool_agent
from inference.agent import vision_context as _acb_vision

_ACB_STATUS_PATH = _ACBPath("/kaggle/working/adaptive_context_budget_status.json")
_ACB_TELEMETRY_DIR = _ACBPath("/kaggle/working/adaptive_context_budget")
_ACB_PROFILE = _acb_os.environ.get("ARC3_COMPOSITE_PROFILE", "adaptive").strip().lower()
_ACB_ENABLED = _ACB_PROFILE in {"adaptive_floor", "adaptive"}
_ACB_BASE_BUDGET = max(
    1024,
    int(_acb_os.environ.get("LOCAL_ANALYZER_CONTEXT_WINDOW", 131072))
    - int(_acb_os.environ.get("LOCAL_ANALYZER_MAX_OUTPUT", 12288))
    - 512,
)
try:
    _ACB_CONFIG = _acb.AdaptiveContextConfig.from_env(
        base_budget_tokens=_ACB_BASE_BUDGET,
    )
    if not _ACB_ENABLED:
        _ACB_STATUS = {
            "installed": False,
            "enabled": False,
            "reason": "profile_not_adaptive",
            "config": _ACB_CONFIG.__dict__,
        }
    else:
        _ACB_STATUS = _acb.install(
            _acb_tool_agent.ToolAgent,
            _acb_vision,
            base_budget_tokens=_ACB_BASE_BUDGET,
            telemetry_dir=_ACB_TELEMETRY_DIR,
            status_path=_ACB_STATUS_PATH,
            config=_ACB_CONFIG,
            tool_agent_module=_acb_tool_agent,
            split_image_tokens=getattr(
                _acb_tool_agent,
                "_split_messages_for_estimate",
                None,
            ),
        )
except Exception as _acb_exc:
    _ACB_STATUS = {
        "installed": False,
        "enabled": bool(_ACB_ENABLED),
        "reason": f"activation_error: {_acb_exc!r}",
        "fail_open": True,
    }
try:
    _ACB_STATUS_PATH.parent.mkdir(parents=True, exist_ok=True)
    _ACB_STATUS_PATH.write_text(
        _acb_json.dumps(_ACB_STATUS, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
except Exception:
    pass
print("ARC3_ADAPTIVE_CONTEXT_STATUS", _ACB_STATUS, flush=True)

_PUBLIC_TRICK_STATUS = _public_tricks.install(
    profile=_ACB_PROFILE,
    status_path=_ACBPath("/kaggle/working/public_trick_portfolio_status.json"),
)
print(
    "ARC3_PUBLIC_TRICK_PORTFOLIO",
    {
        "profile": _PUBLIC_TRICK_STATUS["profile"],
        "tricks": len(_PUBLIC_TRICK_STATUS["tricks"]),
        "rollback_target": _PUBLIC_TRICK_STATUS["rollback_target"],
    },
    flush=True,
)
'''.strip()


def build_notebook(*, default_profile: str = "adaptive") -> dict[str, Any]:
    notebook = build_base_notebook()
    cells = copy.deepcopy(notebook["cells"])
    _configure_runtime_resilience(cells)
    _install_startup_keepalive(cells)
    _install_scoring_startup_hardening(cells)

    profile_index = find_unique(
        cells,
        lambda text: "ARC3_COMPOSITE_PROFILE_STATUS" in text
        and '_profile_os.environ.get("ARC3_COMPOSITE_PROFILE", "safe")'
        in text,
    )
    cells[profile_index]["source"] = lines(
        _patch_profile_cell(
            source(cells[profile_index]),
            default_profile=default_profile,
        )
    )

    title_index = find_unique(
        cells,
        lambda text: text.startswith("# ARC3 Nonregressive Memory Composite"),
    )
    cells[title_index]["source"] = lines(
        "# ARC3 Memory Adaptive Public Portfolio\n\n"
        "This candidate keeps the scored `30.23` memory-v3 method set as the "
        "authoritative base. It adds a bounded per-agent adaptive context/"
        "image controller and exposes every studied public high-score "
        "mechanism through explicit `on`, `guarded`, `shadow`, `off`, and "
        "`ported_not_active` modes.\n\n"
        "Profiles are selectable in one notebook: `v3` is the exact "
        "memory-v3 control, `adaptive_floor` changes only context/image "
        "resource allocation, `adaptive` adds evidence-gated public "
        "mechanisms, and `merged`/`full` retain the existing opt-in stacks. "
        "Optional activation failures are fail-open; runtime exceptions "
        "restore the captured memory-v3 method set. The controller has no "
        "hard action or token stop and never changes the model when disabled.\n"
    )

    marker = "%%writefile /kaggle/arc3_adaptive_context_budget.py\n"
    cells.insert(
        profile_index + 1,
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": lines(
                marker + ADAPTIVE_MODULE.read_text(encoding="utf-8")
            ),
        },
    )
    cells.insert(
        profile_index + 2,
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": lines(
                "%%writefile /kaggle/arc3_public_trick_portfolio.py\n"
                + PORTFOLIO_MODULE.read_text(encoding="utf-8")
            ),
        },
    )

    memory_index = find_unique(
        cells,
        lambda text: "SOLVED_LEVEL_MEMORY_STATUS" in text
        and "install_solved_level_memory(" in text,
    )
    cells.insert(
        memory_index + 1,
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": lines(_adaptive_activation_source() + "\n"),
        },
    )
    notebook["cells"] = cells
    return notebook


def build_metadata(*, default_profile: str = "adaptive") -> dict[str, Any]:
    variant = VARIANTS[default_profile]
    metadata = build_base_metadata()
    metadata["id"] = variant["id"]
    metadata["title"] = variant["title"]
    metadata["code_file"] = variant["code_file"]
    return metadata


def build(
    output_dir: Path = OUTPUT_DIR,
    *,
    default_profile: str = "adaptive",
    force: bool = False,
) -> dict[str, Any]:
    if default_profile not in VARIANTS:
        raise ValueError(f"unknown adaptive candidate profile: {default_profile}")
    variant = VARIANTS[default_profile]
    output_dir = output_dir.resolve()
    notebook_path = output_dir / variant["code_file"]
    metadata_path = output_dir / "kernel-metadata.json"
    manifest_path = output_dir / "candidate_manifest.json"
    readme_path = output_dir / "README.md"
    if not force and any(
        path.exists()
        for path in (notebook_path, metadata_path, manifest_path, readme_path)
    ):
        raise RuntimeError(f"candidate output already exists: {output_dir}")
    notebook = compress_writefile_cells(
        build_notebook(default_profile=default_profile)
    )
    metadata = build_metadata(default_profile=default_profile)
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
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": variant["id"],
        "kernel_title": variant["title"],
        "base_candidate": "candidate_duck_memory",
        "base_scored_reference": 30.23,
        "default_profile": default_profile,
        "profiles": {
            "v3": "exact score-30.23 memory method set",
            "adaptive_floor": "v3 plus adaptive token/history/image budgets",
            "adaptive": (
                "adaptive_floor plus evidence-gated public mechanisms; "
                "high-risk mechanisms remain shadow/off"
            ),
            "safe": "existing risk-reduced public composite",
            "merged": "existing opt-in deterministic merge",
            "full": "existing aggressive public composite",
        },
        "adaptive_context": {
            "module": "src/arc3_adaptive_context_budget.py",
            "module_sha256": sha256(ADAPTIVE_MODULE),
            "min_budget_tokens": 65_536,
            "max_budget_source": (
                "LOCAL_ANALYZER_CONTEXT_WINDOW - "
                "LOCAL_ANALYZER_MAX_OUTPUT - 512"
            ),
            "initial_budget_tokens": 106_496,
            "step_tokens": 8_192,
            "drain_tokens": {
                "ratio": 0.49,
                "min": 24_576,
                "max": 58_368,
            },
            "image_scale_bounds": [4, 10],
            "image_share_high": 0.17,
            "image_high_share_turns": 2,
            "image_downgrades_per_level": 2,
            "image_restore_cooldown_turns": 4,
            "max_budget_changes_per_level": 8,
            "cache_hit_low": 0.50,
            "cache_hit_healthy": 0.70,
            "hard_action_stop": False,
            "hard_token_stop": False,
            "per_agent_telemetry": True,
        },
        "public_tricks": {
            "module": "src/arc3_public_trick_portfolio.py",
            "module_sha256": sha256(PORTFOLIO_MODULE),
            "registry_size": len(PUBLIC_TRICKS),
            "disabled_high_risk_examples": [
                "prediction gate",
                "episodic evidence delta",
                "goal predicate verifier",
                "death repeat guard",
                "winner-path replay",
                "multi-pass ensemble",
            ],
        },
        "degradation_insurance": {
            "optional_installation": "fail-open",
            "runtime_breaker": "restore captured memory-v3 methods",
            "context_control": "bounded, hysteretic, exception-safe",
            "image_scale": "per-agent context variable, no global mutation",
            "profiles": "v3 control available from identical notebook",
        },
        "experiment_plan": str(PLAN.relative_to(ROOT)),
        "files": {
            "notebook": {
                "path": str(notebook_path),
                "sha256": sha256(notebook_path),
            },
            "metadata": {
                "path": str(metadata_path),
                "sha256": sha256(metadata_path),
            },
            "readme": {
                "path": str(readme_path),
                "sha256": "",  # Filled after the manifest is written.
            },
        },
        "upload": {
            "notebook_bytes": notebook_path.stat().st_size,
            "limit_bytes": 1_000_000,
            "below_limit": notebook_path.stat().st_size < 1_000_000,
        },
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
        "claim_boundary": (
            "Local candidate only. No remote run or score exists for the "
            "adaptive profile; building does not authorize push or scoring."
        ),
    }
    readme_path.write_text(
        f"# {variant['title']}\n\n"
        f"- Kernel: `{variant['id']}`\n"
        f"- Default profile: `{default_profile}`\n"
        "- Base: exact scored memory-v3 lineage (`30.23`)\n"
        "- Control: the same notebook can run `v3`, `adaptive_floor`, "
        "`adaptive`, `safe`, `merged`, or `full`\n"
        "- Adaptive context: bounded 65,536 tokens to the analyzer-derived "
        "ceiling, dynamic image "
        "scale 4-10, image-share trigger 17%, at most two downgrades per "
        "level, prefix-cache health thresholds 0.50/0.70, per-agent "
        "proportional history drain 24,576-58,368, per-agent telemetry\n"
        "- Safety: fail-open optional layers and exception-triggered rollback "
        "to the captured memory-v3 method set\n"
        "- High-risk public mechanisms are ported but remain shadow/off by "
        "default\n\n"
        "No remote run or competition submission is authorized by this "
        "artifact. The adaptive profile has no confirmed delta over `30.23`.\n",
        encoding="utf-8",
    )
    manifest["files"]["readme"]["sha256"] = sha256(readme_path)
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT_DIR)
    parser.add_argument(
        "--profile",
        choices=tuple(VARIANTS),
        default="adaptive",
    )
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if args.output == OUTPUT_DIR:
        args.output = Path(VARIANTS[args.profile]["output"])
    print(
        json.dumps(
            build(
                args.output,
                default_profile=args.profile,
                force=args.force,
            ),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
