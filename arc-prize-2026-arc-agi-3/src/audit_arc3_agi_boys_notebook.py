"""Audit the public The AGI Boys notebook and its migration into the project."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from src.build_arc3_composite_candidate import embedded_file_source
from src.build_arc3_evidence_loop_candidate import build_notebook


ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK_ROOT = ROOT / "research" / "external_notebooks" / "the_agi_boys"
V83 = NOTEBOOK_ROOT / "v083__scriptVersionId-359573474"
V86 = NOTEBOOK_ROOT / "v086__scriptVersionId-360725940"
BASE_CANDIDATE = (
    ROOT
    / "kaggle_kernels"
    / "candidate_duck_memory_composite_nonregressive"
    / "candidate_duck_memory_fork_retry_frontier_epistemic.ipynb"
)
PROJECT_PATCH = ROOT / "research" / "dprime_harness_changes.patch"
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_AGI_BOYS_NOTEBOOK_AUDIT.json"
AUDIT_RECORDED_AT = "2026-10-26T04:38:51Z"

PUBLIC_ENV_KEYS = (
    "ARC3_WARMUP_ACTION_GAMES",
    "ARC3_HTTP_RETRY_INITIAL_SECONDS",
    "LOCAL_ANALYZER_CONTEXT_WINDOW",
    "LOCAL_ANALYZER_MAX_OUTPUT",
    "ARC3_CONTEXT_DRAIN_TOKENS",
    "ARC3_HISTORY_ASSISTANT_TURNS",
    "ARC3_HISTORY_TURN_DRAIN",
    "ARC3_HISTORY_DRAIN_COALESCE",
    "LOCAL_ANALYZER_TOOL_OUTPUT_TOKENS",
    "ARC3_MIDDLE_TRUNCATION",
    "ARC3_ACTION_ECHO",
    "ARC3_EXPLAIN_GAMEPLAY_CHANGED",
    "ARC3_NEW_CHANGED_PROMPTS",
    "ARC3_LEVEL_TRANSFER_GUIDANCE",
    "ARC3_ACTION_INFO",
    "ARC3_DEDUPE_MULTICALL_LINE",
    "ARC3_FRAME_DIFF_HINT",
    "MULTIMODAL_CONTEXT",
    "MULTIMODAL_UPSCALE",
    "ARC3_DIFF_IMAGE",
    "ARC3_GAMEOVER_DIFF_IMAGE",
    "ARC3_ANIMATION",
    "ARC3_GUARDS_FROM_LEVEL",
    "ARC3_BATCH_NOOP_BLOCK",
    "ARC3_STALE_STATE_BLOCK",
    "ARC3_MEMORY_SECTIONS",
    "ARC3_PERSISTENT_FUNCTIONS",
    "ARC3_PERSISTENT_FUNCTIONS_SCOPE",
    "ARC3_PERSISTENT_FUNCTIONS_IMPORTS",
    "EXPOSE_UNDO",
    "ARC3_MAX_ACTIVE_STREAMS",
    "ARC3_PRIORITY_REFRESH_QUEUE",
    "ARC3_PRIORITY_PACE",
    "ARC3_PRIORITY_TAIL_FADE",
    "ARC3_PRIORITY_TAIL_FADE_FRACTION",
    "ARC3_PRIORITY_TAIL_LOOKUP",
    "ARC3_PRIORITY_SCORE_NORMALIZATION",
)

MECHANISM_FILES = {
    "inference/agent/action_names.py": "RESET/UNDO exposure and model-engine name mapping",
    "inference/agent/noop_repeat_guard.py": "overridable known-no-op and death-state guards",
    "inference/agent/priority_pace_reference.json": "public per-level token cost reference",
    "inference/agent/priority_scheduler.py": "expected remaining-score scheduler and tail tables",
    "inference/agent/prompts.py": "object, action, animation, persistence, and level-transfer prompts",
    "inference/agent/python_tool_sandbox.py": "runtime views, guards, frame diff, animation, persistent functions",
    "inference/agent/runtime_state.py": "serializable frame/history state for Python tools",
    "inference/agent/tool_agent.py": "context, scheduler, vision, guards, retention, and analyzer integration",
    "inference/agent/vision_context.py": "current/diff/animation image construction",
    "inference/framework/run.py": "framework plumbing for generated-token limits",
    "inference/framework/solver.py": "game execution, guards, animation capture, scheduler session hooks",
    "inference/utils/animation.py": "collapsed animation chains, transient-cell detection and timelines",
    "inference/utils/frame_diff.py": "object-level diff with translation and rotation matching",
    "inference/utils/openai_compat.py": "vLLM/OpenRouter payloads and streamed response assembly",
    "inference/utils/retained_functions.py": "conservative Python function retention",
    "inference/utils/segmentation.py": "rotation-canonical component signatures and object graphs",
}


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(path.read_bytes())


def _load_notebook(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or not isinstance(payload.get("cells"), list):
        raise ValueError(f"not a notebook: {path}")
    return payload


def _cell_sources(notebook: dict[str, Any]) -> list[str]:
    return [
        "".join(cell.get("source", []))
        for cell in notebook.get("cells", [])
    ]


def _canonical_source_hash(notebook: dict[str, Any]) -> str:
    canonical = [
        {
            "cell_type": cell.get("cell_type"),
            "source": "".join(cell.get("source", [])),
        }
        for cell in notebook.get("cells", [])
    ]
    return _sha256_bytes(
        json.dumps(
            canonical,
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
    )


def _public_patch(notebook: dict[str, Any]) -> str:
    source = "".join(notebook["cells"][2].get("source", []))
    marker = "%%writefile /kaggle/harness-changes.patch\n"
    if not source.startswith(marker):
        raise ValueError("public harness patch cell has an unexpected prefix")
    return source[len(marker) :]


def _patch_files(patch: str) -> list[str]:
    files = []
    for line in patch.splitlines():
        if not line.startswith("diff --git "):
            continue
        parts = line.split()
        if len(parts) < 4:
            continue
        files.append(parts[3].removeprefix("b/"))
    return files


def _setup_env_block(source: str) -> str:
    start = source.index("setup_env = {")
    end = source.index("os.environ.update(", start)
    return source[start:end]


def _version_summary(v83_metadata: dict[str, Any]) -> dict[str, Any]:
    versions = list(v83_metadata.get("versions") or [])
    scored = [
        item
        for item in versions
        if isinstance(item.get("public_lb_numeric"), (int, float))
    ]
    best = max(scored, key=lambda item: float(item["public_lb_numeric"]))
    latest = max(versions, key=lambda item: int(item["version_number"]))
    return {
        "version_count": len(versions),
        "error_count": sum(item.get("status") == "ERROR" for item in versions),
        "complete_count": sum(item.get("status") == "COMPLETE" for item in versions),
        "cancel_acknowledged_count": sum(
            item.get("status") == "CANCEL_ACKNOWLEDGED" for item in versions
        ),
        "best_version": int(best["version_number"]),
        "best_public_lb": best.get("public_lb"),
        "best_created_at": best.get("date_created"),
        "latest_version": int(latest["version_number"]),
        "latest_public_lb": latest.get("public_lb"),
        "latest_created_at": latest.get("date_created"),
        "zero_score_versions": [
            int(item["version_number"])
            for item in scored
            if float(item["public_lb_numeric"]) == 0.0
        ],
    }


def audit() -> dict[str, Any]:
    v83_notebook = _load_notebook(V83 / "source.ipynb")
    v86_notebook = _load_notebook(V86 / "source.ipynb")
    v83_sources = _cell_sources(v83_notebook)
    v86_sources = _cell_sources(v86_notebook)
    public_patch = _public_patch(v83_notebook)
    public_patch_bytes = public_patch.encode("utf-8")
    project_patch = PROJECT_PATCH.read_text(encoding="utf-8")
    base_notebook = _load_notebook(BASE_CANDIDATE)
    embedded_patch, embedded_count = embedded_file_source(
        base_notebook,
        "/kaggle/harness-changes.patch",
    )
    v83_metadata = json.loads((V83 / "metadata.json").read_text(encoding="utf-8"))
    base_setup = _cell_sources(base_notebook)[5]
    public_setup = _cell_sources(v83_notebook)[4]
    public_patch_files = [
        path.removeprefix("ARC3-Inference/")
        for path in _patch_files(public_patch)
    ]
    treatment = build_notebook("treatment")
    control = build_notebook("control")
    treatment_profile = "".join(treatment["cells"][30]["source"])
    control_profile = "".join(control["cells"][30]["source"])

    checks = {
        "v83_and_v86_cell_sources_identical": v83_sources == v86_sources,
        "v83_and_v86_patch_identical": _public_patch(
            v86_notebook
        ) == public_patch,
        "project_patch_contains_public_patch_prefix": (
            project_patch.rstrip("\n").startswith(
                public_patch.rstrip("\n")
            )
        ),
        "public_patch_file_matches_notebook_cell": (
            (V83 / "extracted" / "harness-changes.raw.patch").read_bytes()
            == public_patch_bytes
        ),
        "base_candidate_embeds_project_patch_once": (
            embedded_count == 1
            and embedded_patch.rstrip("\n")
            == project_patch.rstrip("\n")
        ),
        "base_candidate_retains_public_setup_env": all(
            key in base_setup for key in PUBLIC_ENV_KEYS
        ),
        "base_candidate_setup_env_block_exact": (
            _setup_env_block(base_setup)
            == _setup_env_block(public_setup)
        ),
        "all_public_patch_files_have_a_mechanism_note": all(
            path in MECHANISM_FILES for path in public_patch_files
        ),
        "treatment_is_agi_cache": (
            'get("ARC3_COMPOSITE_PROFILE", "agi_cache")' in treatment_profile
            and '"ARC3_EVIDENCE_LOOP": "1"' in treatment_profile
            and '"ARC3_EPISODIC_MEMORY": "1"' in treatment_profile
        ),
        "control_is_agi_control": (
            'get("ARC3_COMPOSITE_PROFILE", "agi_control")' in control_profile
            and '"ARC3_EVIDENCE_LOOP": "0"' in control_profile
            and '"ARC3_EPISODIC_MEMORY": "0"' in control_profile
        ),
        "latest_is_not_best_version": (
            _version_summary(v83_metadata)["best_version"] == 83
            and _version_summary(v83_metadata)["latest_version"] == 86
            and _version_summary(v83_metadata)["latest_public_lb"] == "0.00"
        ),
    }
    failed = [name for name, ok in checks.items() if not ok]
    return {
        "schema_version": 1,
        "created_at": AUDIT_RECORDED_AT,
        "kernel": "romantamrazov/the-agi-boys-i-am-better",
        "versions": _version_summary(v83_metadata),
        "source": {
            "v83_notebook_sha256": _sha256_file(V83 / "source.ipynb"),
            "v86_notebook_sha256": _sha256_file(V86 / "source.ipynb"),
            "v83_v86_canonical_source_sha256": _canonical_source_hash(
                v83_notebook
            ),
            "v83_patch_sha256": _sha256_bytes(public_patch_bytes),
            "project_patch_sha256": _sha256_file(PROJECT_PATCH),
            "project_patch_extends_public_with_linux_argv_fix": (
                "bootstrap_path = os.path.join"
                in project_patch
                and '                [sys.executable, "-I", "-S", bootstrap_path],'
                in project_patch
            ),
            "cell_count": len(v83_sources),
            "source_characters": sum(len(source) for source in v83_sources),
            "patch_added_lines": sum(
                line.startswith("+") and not line.startswith("+++")
                for line in public_patch.splitlines()
            ),
            "patch_removed_lines": sum(
                line.startswith("-") and not line.startswith("---")
                for line in public_patch.splitlines()
            ),
            "patch_files": _patch_files(public_patch),
        },
        "public_runtime_profile": {
            "keys_checked": list(PUBLIC_ENV_KEYS),
            "note": (
                "Values are embedded in notebook cell 4. The control and "
                "cache-safe treatment retain that cell unchanged."
            ),
        },
        "mechanism_files": [
            {
                "path": f"ARC3-Inference/{path}",
                "mechanism": mechanism,
            }
            for path, mechanism in MECHANISM_FILES.items()
        ],
        "migration": {
            "classification": "already_directly_migrated",
            "base_candidate": str(BASE_CANDIDATE),
            "base_patch": str(PROJECT_PATCH),
            "treatment_builder": (
                "src/build_arc3_evidence_loop_candidate.py"
            ),
            "treatment_profile": "agi_cache",
            "control_profile": "agi_control",
            "claim": (
                "The complete public harness patch is already embedded in the "
                "candidate base. The project patch adds one defensive sandbox "
                "launch hunk after the public patch content."
            ),
        },
        "v86_failure_evidence": {
            "server_ready": False,
            "startup_log": (
                "DEADLINE at 721s from notebook start; releasing the benchmark "
                "with the server still loading"
            ),
            "observed_first_turn_failure": (
                "first analyzer request failed (ConnectionError); retrying"
            ),
            "interpretation": (
                "The 0.00 public score is a cold-start execution failure, not "
                "evidence that the v86 source changed relative to v83."
            ),
        },
        "checks": checks,
        "failed": failed,
        "ok": not failed,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = audit()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
