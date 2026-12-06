"""Train a high-specificity ExtraTrees control-effect prior and audit it."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.arc3_counterfactual_effect import FEATURE_NAMES
from src.arc3_counterfactual_effect_trees import (
    CounterfactualEffectTreeModel,
)
from src.audit_arc3_counterfactual_effect_model import load_dataset


DEFAULT_DATASET = ROOT / "datasets" / "arc3_public_counterfactual_v1"
DEFAULT_OUTPUT = (
    ROOT / "models" / "arc3_counterfactual_effect_extratrees_v1.json"
)
DEFAULT_AUDIT = (
    ROOT / "research" / "ARC3_COUNTERFACTUAL_EFFECT_TREES_AUDIT.json"
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _export_tree(estimator: Any) -> dict[str, list[Any]]:
    tree = estimator.tree_
    return {
        "children_left": tree.children_left.astype(int).tolist(),
        "children_right": tree.children_right.astype(int).tolist(),
        "feature": tree.feature.astype(int).tolist(),
        "threshold": tree.threshold.astype(float).tolist(),
        "positive": tree.value[:, 0, 1].astype(float).tolist(),
    }


def _new_model(seed: int) -> ExtraTreesClassifier:
    return ExtraTreesClassifier(
        n_estimators=160,
        max_depth=10,
        min_samples_leaf=4,
        max_features=0.85,
        class_weight="balanced",
        random_state=seed,
        n_jobs=1,
    )


def _threshold_audit(
    probabilities: np.ndarray,
    labels: np.ndarray,
    records: list[dict[str, Any]],
) -> dict[str, Any]:
    result = {}
    for threshold in (0.02, 0.05, 0.10):
        selected = probabilities < threshold
        indexes = np.where(selected)[0]
        games = Counter(str(records[index]["game"]) for index in indexes)
        result[f"{threshold:.2f}"] = {
            "selected": int(selected.sum()),
            "coverage": float(selected.mean()),
            "effective": int(labels[selected].sum()),
            "effective_rate": float(labels[selected].mean())
            if selected.any()
            else 0.0,
            "route_next_actions": int(
                sum(
                    bool(records[index].get("is_route_next_action"))
                    for index in indexes
                )
            ),
            "level_completions": int(
                sum(
                    bool(records[index].get("level_completed"))
                    for index in indexes
                )
            ),
            "game_counts": dict(sorted(games.items())),
        }
    return result


def train(
    dataset: Path,
    *,
    output: Path,
    audit_path: Path,
) -> dict[str, Any]:
    x, labels, effects, records = load_dataset(dataset)
    groups = np.asarray([record["game"] for record in records])
    oof = np.zeros(len(labels), dtype=float)
    splitter = GroupKFold(n_splits=5)
    for fold, (train_indexes, validation_indexes) in enumerate(
        splitter.split(x, labels, groups)
    ):
        model = _new_model(20261025 + fold)
        model.fit(x[train_indexes], labels[train_indexes])
        oof[validation_indexes] = model.predict_proba(
            x[validation_indexes]
        )[:, list(model.classes_).index(1)]

    final_model = _new_model(20261025)
    final_model.fit(x, labels)
    if list(final_model.classes_) != [0, 1]:
        raise RuntimeError(f"unexpected classes: {final_model.classes_}")
    audit = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(dataset),
        "dataset_manifest_sha256": _sha256(dataset / "manifest.json"),
        "records": len(records),
        "games": len(set(groups.tolist())),
        "feature_names": list(FEATURE_NAMES),
        "grouped_cv": {
            "auc": float(roc_auc_score(labels, oof)),
            "thresholds": _threshold_audit(oof, labels, records),
        },
        "effect_counts": dict(
            sorted(Counter(str(value) for value in effects).items())
        ),
        "claim_boundary": (
            "High-specificity grouped-CV audit only. It does not authorize an "
            "autonomous policy or establish complete-game score improvement."
        ),
    }
    audit_path.parent.mkdir(parents=True, exist_ok=True)
    audit_path.write_text(
        json.dumps(audit, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    payload = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "model": "extra_trees_control_effective_effect",
        "dataset": str(dataset),
        "dataset_manifest_sha256": audit["dataset_manifest_sha256"],
        "training_records": len(records),
        "feature_names": list(FEATURE_NAMES),
        "trees": [_export_tree(item) for item in final_model.estimators_],
        "audit_report": str(audit_path.resolve()),
        "audit_report_sha256": _sha256(audit_path),
        "training_policy": (
            "Official public environments plus CC-BY-4.0 successful routes; "
            "no parametric or Skyfall training records."
        ),
        "claim_boundary": (
            "Selective immediate-effect safety prior only; goal-agnostic and "
            "not an autonomous complete-game policy."
        ),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(payload, separators=(",", ":"), sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(output)
    exported = CounterfactualEffectTreeModel.load(output)
    expected = final_model.predict_proba(x)[:, 1]
    actual = exported.predict(x)
    parity = float(np.max(np.abs(expected - actual)))
    if parity > 1e-12:
        raise RuntimeError(f"export parity failure: {parity}")
    return {
        "output": str(output),
        "output_sha256": _sha256(output),
        "file_bytes": output.stat().st_size,
        "training_records": len(records),
        "trees": len(payload["trees"]),
        "parity_max_abs_error": parity,
        "audit_report": str(audit_path.resolve()),
        "audit_report_sha256": payload["audit_report_sha256"],
        "grouped_cv": audit["grouped_cv"],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--audit", type=Path, default=DEFAULT_AUDIT)
    args = parser.parse_args()
    print(
        json.dumps(
            train(
                args.dataset.resolve(),
                output=args.output.resolve(),
                audit_path=args.audit.resolve(),
            ),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
