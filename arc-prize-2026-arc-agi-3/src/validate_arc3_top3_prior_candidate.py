"""Validate the notebook-local top3 action-prior memory candidate."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_top3_action_prior_candidate import (
    MEMORY_MARKER,
    NOTEBOOK_NAME,
    patched_memory_source,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CANDIDATE = (
    ROOT
    / "kaggle_kernels"
    / "candidate_duck_memory_top3prior_fork_retry_frontier_epistemic_lean"
)
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_TOP3_PRIOR_VALIDATION.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def validate(
    candidate_dir: Path = DEFAULT_CANDIDATE,
    *,
    output: Path | None = None,
) -> dict[str, Any]:
    candidate_dir = candidate_dir.resolve()
    notebook_path = candidate_dir / NOTEBOOK_NAME
    metadata_path = candidate_dir / "kernel-metadata.json"
    manifest_path = candidate_dir / "candidate_manifest.json"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    cells = [
        source(cell)
        for cell in notebook["cells"]
        if source(cell).startswith(MEMORY_MARKER)
    ]
    memory_source = (
        cells[0][len(MEMORY_MARKER) :]
        if len(cells) == 1
        else ""
    )
    notebook_text = "\n".join(source(cell) for cell in notebook["cells"])
    expected = patched_memory_source()
    namespace: dict[str, Any] = {}
    runtime_error = None
    try:
        exec(compile(memory_source, "<top3-memory>", "exec"), namespace)
        prior = namespace["action_prior"](
            [
                {
                    "actions": [
                        "RIGHT",
                        "SPACE",
                        "RIGHT",
                        "MOUSE(ROW=1, COL=2)",
                    ]
                }
            ],
            3,
        )
        config = namespace["MemoryConfig"](
            action_prior=True,
            action_prior_limit=3,
            action_prior_min_actions=0,
        )
        rendered = namespace["render_memory"](
            [
                {
                    "level": 1,
                    "n_actions": 4,
                    "actions": ["RIGHT", "RIGHT", "INTERACT"],
                    "rule": "move right",
                    "reasoning": "",
                }
            ],
            config,
        )
    except Exception as exc:
        runtime_error = repr(exc)
        prior = []
        rendered = ""
    checks = {
        "correct_code_file": metadata.get("code_file") == NOTEBOOK_NAME,
        "correct_competition": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-3"],
        "notebook_hash_matches": (
            manifest["files"]["notebook"]["sha256"]
            == sha256(notebook_path)
        ),
        "metadata_hash_matches": (
            manifest["files"]["metadata"]["sha256"]
            == sha256(metadata_path)
        ),
        "patched_memory_hash_matches": (
            manifest["files"]["patched_memory_source_sha256"]
            == hashlib.sha256(expected.encode("utf-8")).hexdigest()
        ),
        "patched_memory_embedded_once": len(cells) == 1,
        "patched_memory_embedded_exactly": memory_source == expected,
        "action_prior_enabled_once": (
            notebook_text.count(
                'os.environ.setdefault("ARC3_SLM_ACTION_PRIOR", "1")'
            )
            == 1
        ),
        "action_prior_limit_is_three": (
            notebook_text.count(
                'os.environ.setdefault("ARC3_SLM_ACTION_PRIOR_LIMIT", "3")'
            )
            == 1
        ),
        "action_prior_min_actions_is_thirty": (
            notebook_text.count(
                'os.environ.setdefault("ARC3_SLM_ACTION_PRIOR_MIN_ACTIONS", "30")'
            )
            == 1
        ),
        "learned_priors_disabled": (
            'os.environ.setdefault("ARC3_EPISTEMIC_EFFECT_MODEL", "0")'
            in notebook_text
            and 'os.environ.setdefault("ARC3_EPISTEMIC_CLICK_MODEL", "0")'
            in notebook_text
        ),
        "action_prior_runtime_ok": runtime_error is None,
        "prior_is_bounded_top3": prior == ["RIGHT", "INTERACT"],
        "prior_is_evidence_not_command": (
            "evidence, not command" in rendered.lower()
        ),
        "raw_action_tail_preserved": (
            "Last actions before it cleared" in rendered
            and "RIGHT, RIGHT, INTERACT" in rendered
        ),
        "no_submission_call": "competition_submit" not in notebook_text,
    }
    failed = [name for name, passed in checks.items() if not passed]
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(candidate_dir),
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "runtime_error": runtime_error,
        "ready_for_local_ab": not failed,
        "ready_for_remote_dev": False,
        "remote_dev_blocker": (
            "The top3 prior has no model result or hidden score and requires "
            "explicit approval before any kernel push."
        ),
    }
    destination = output or DEFAULT_OUTPUT
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", type=Path, default=DEFAULT_CANDIDATE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = validate(args.candidate, output=args.output)
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
