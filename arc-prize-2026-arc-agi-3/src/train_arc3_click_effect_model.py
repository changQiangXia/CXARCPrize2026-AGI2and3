"""Fit and export a compact ExtraTrees click-effect scorer."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.audit_arc3_click_effect_model import (
    DEFAULT_DATASET,
    load_records,
)
from src.arc3_click_effect import ClickEffectModel, FEATURE_NAMES


DEFAULT_OUTPUT = ROOT / "models" / "arc3_click_effect_extratrees_v1.json"
DEFAULT_AUDIT = ROOT / "research" / "ARC3_CLICK_EFFECT_MODEL_AUDIT.json"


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


def train(
    dataset: Path,
    *,
    output: Path,
    audit_path: Path,
) -> dict[str, Any]:
    x, y, records = load_records(dataset)
    model = ExtraTreesClassifier(
        n_estimators=64,
        max_depth=8,
        min_samples_leaf=6,
        max_features=0.85,
        class_weight="balanced",
        random_state=20261025,
        n_jobs=1,
    )
    model.fit(x, y)
    if list(model.classes_) != [0, 1]:
        raise RuntimeError(f"unexpected classes: {model.classes_}")
    payload = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "model": "extra_trees_click_effective_effect",
        "dataset": str(dataset),
        "dataset_manifest_sha256": _sha256(dataset / "manifest.json"),
        "training_records": len(records),
        "feature_names": list(FEATURE_NAMES),
        "trees": [_export_tree(item) for item in model.estimators_],
        "audit_report": str(audit_path.resolve()) if audit_path.is_file() else None,
        "audit_report_sha256": (
            _sha256(audit_path) if audit_path.is_file() else None
        ),
        "training_policy": (
            "Official public environments and CC-BY-4.0 successful routes; "
            "no parametric or Skyfall training records."
        ),
        "claim_boundary": (
            "Compact click-effect scorer for candidate ranking only; it does "
            "not decide game goals and has not been promoted."
        ),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(payload, separators=(",", ":"), sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(output)
    exported = ClickEffectModel.load(output)
    predictions = exported.predict(x)
    expected = model.predict_proba(x)[:, 1]
    parity = float(np.max(np.abs(predictions - expected)))
    if parity > 1e-12:
        raise RuntimeError(f"export parity failure: {parity}")
    return {
        "output": str(output),
        "output_sha256": _sha256(output),
        "training_records": len(records),
        "trees": len(payload["trees"]),
        "file_bytes": output.stat().st_size,
        "parity_max_abs_error": parity,
        "audit_report": payload["audit_report"],
        "audit_report_sha256": payload["audit_report_sha256"],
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
