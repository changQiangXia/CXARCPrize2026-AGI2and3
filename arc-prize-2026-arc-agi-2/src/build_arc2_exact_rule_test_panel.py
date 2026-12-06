"""Build a deterministic test-shaped panel for the exact-rule free option."""

from __future__ import annotations

import hashlib
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TEST_CHALLENGES = ROOT / "input" / "arc-agi_test_challenges.json"
TRAIN_CHALLENGES = ROOT / "input" / "arc-agi_training_challenges.json"
TRAIN_SOLUTIONS = ROOT / "input" / "arc-agi_training_solutions.json"
RULE_SOURCE = (
    ROOT
    / "research"
    / "public_refresh_20261101"
    / "trm_source_cd"
    / "merge_agreement.py"
)
OUTPUT_DIR = ROOT / "research" / "arc2_exact_rule_test_panel16"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _stable_order(task_id: str) -> str:
    return hashlib.sha256(
        f"arc2-exact-rule-test-panel16|{task_id}".encode("utf-8")
    ).hexdigest()


def _load_rules(rule_source: Path = RULE_SOURCE):
    spec = importlib.util.spec_from_file_location(
        "arc2_test_panel_exact_rules",
        rule_source,
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load exact rule source")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def select_tasks(
    test_challenges: dict,
    train_challenges: dict,
    rules,
) -> tuple[list[str], dict[str, list[int]]]:
    for task_id in test_challenges:
        if task_id not in train_challenges:
            raise ValueError(f"test task missing from training: {task_id}")
        if (
            json.dumps(test_challenges[task_id], sort_keys=True)
            != json.dumps(train_challenges[task_id], sort_keys=True)
        ):
            raise ValueError(f"test/training task mismatch: {task_id}")

    active = {}
    for task_id, task in test_challenges.items():
        indexes = []
        for index, test_case in enumerate(task["test"]):
            if rules.exact_predictions(task, test_case["input"]):
                indexes.append(index)
        if indexes:
            active[task_id] = indexes

    multi = sorted(
        (
            task_id
            for task_id in active
            if len(test_challenges[task_id]["test"]) > 1
        ),
        key=_stable_order,
    )
    single = sorted(
        (
            task_id
            for task_id in active
            if len(test_challenges[task_id]["test"]) == 1
        ),
        key=_stable_order,
    )
    if len(multi) > 4 or len(single) < 12:
        raise RuntimeError("unexpected active-task distribution")
    selected = sorted(multi + single[:12])
    if len(selected) != 16:
        raise RuntimeError("panel does not contain 16 tasks")
    return selected, {task_id: active[task_id] for task_id in selected}


def build(output_dir: Path = OUTPUT_DIR) -> dict:
    if output_dir.exists() and any(output_dir.iterdir()):
        raise RuntimeError(f"output directory not empty: {output_dir}")
    test_challenges = json.loads(TEST_CHALLENGES.read_text(encoding="utf-8"))
    train_challenges = json.loads(TRAIN_CHALLENGES.read_text(encoding="utf-8"))
    train_solutions = json.loads(TRAIN_SOLUTIONS.read_text(encoding="utf-8"))
    rules = _load_rules()
    selected, active_outputs = select_tasks(
        test_challenges,
        train_challenges,
        rules,
    )
    challenges = {
        task_id: test_challenges[task_id]
        for task_id in selected
    }
    solutions = {
        task_id: train_solutions[task_id]
        for task_id in selected
    }
    output_count = sum(
        len(task["test"]) for task in challenges.values()
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    challenge_path = output_dir / "challenges.json"
    solution_path = output_dir / "solutions.json"
    manifest_path = output_dir / "panel_manifest.json"
    challenge_path.write_text(
        json.dumps(challenges),
        encoding="utf-8",
    )
    solution_path.write_text(
        json.dumps(solutions),
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "selection_uses_answers": False,
        "selection": (
            "all rule-active multi-output tasks plus the first 12 "
            "SHA-256 ordered rule-active single-output tasks"
        ),
        "task_count": len(selected),
        "output_count": output_count,
        "rule_active_output_count": sum(
            len(indexes) for indexes in active_outputs.values()
        ),
        "tasks": selected,
        "active_output_indexes": active_outputs,
        "rule_source": str(RULE_SOURCE),
        "rule_source_sha256": _sha(RULE_SOURCE),
        "challenge_sha256": _sha(challenge_path),
        "solution_sha256": _sha(solution_path),
        "claim_boundary": (
            "Test challenges are content-identical to public training tasks. "
            "Training solutions are used only after inference for grading. "
            "No task ID or answer lookup is present in candidate inference."
        ),
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    manifest["manifest_sha256"] = _sha(manifest_path)
    return manifest


if __name__ == "__main__":
    print(json.dumps(build(), indent=2, sort_keys=True))
