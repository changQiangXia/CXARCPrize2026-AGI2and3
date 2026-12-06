"""Fit and export the tiny game-disjoint-tested counterfactual effect model."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.arc3_counterfactual_effect import (
    CounterfactualEffectModel,
    FEATURE_NAMES,
)
from src.audit_arc3_counterfactual_effect_model import load_dataset


DEFAULT_DATASET = ROOT / "datasets" / "arc3_public_counterfactual_v1"
DEFAULT_OUTPUT = (
    ROOT / "models" / "arc3_counterfactual_effect_logistic_v1.json"
)
DEFAULT_AUDIT = (
    ROOT / "research" / "ARC3_COUNTERFACTUAL_EFFECT_MODEL_AUDIT.json"
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def train(
    dataset: Path,
    *,
    output: Path,
    audit_path: Path,
) -> dict[str, Any]:
    x, y, _effects, records = load_dataset(dataset)
    scaler = StandardScaler()
    normalized = scaler.fit_transform(x)
    classifier = LogisticRegression(
        C=0.2,
        max_iter=2_000,
        class_weight="balanced",
        solver="lbfgs",
    )
    classifier.fit(normalized, y)
    classes = list(int(value) for value in classifier.classes_)
    if classes != [0, 1]:
        raise RuntimeError(f"unexpected classes: {classes}")
    payload = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "model": "logistic_effective_effect",
        "dataset": str(dataset),
        "dataset_manifest_sha256": _sha256(dataset / "manifest.json"),
        "training_records": len(records),
        "feature_names": list(FEATURE_NAMES),
        "classes": classes,
        "mean": scaler.mean_.astype(float).tolist(),
        "std": scaler.scale_.astype(float).tolist(),
        "coefficient": classifier.coef_[0].astype(float).tolist(),
        "intercept": float(classifier.intercept_[0]),
        "audit_report": (
            str(audit_path.resolve()) if audit_path.is_file() else None
        ),
        "audit_report_sha256": (
            _sha256(audit_path) if audit_path.is_file() else None
        ),
        "training_policy": (
            "Official public environments plus CC-BY-4.0 successful routes; "
            "no parametric or Skyfall training records."
        ),
        "claim_boundary": (
            "Tiny effect predictor for bounded candidate safety tests; not a "
            "complete-game policy and not yet promoted."
        ),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(output)
    model = CounterfactualEffectModel.load(output)
    expected = classifier.predict_proba(normalized)[:, 1]
    actual = model.predict(x)
    parity = float(np.max(np.abs(expected - actual)))
    if parity > 1e-9:
        raise RuntimeError(f"export parity failure: {parity}")
    return {
        **payload,
        "output": str(output),
        "output_sha256": _sha256(output),
        "parity_max_abs_error": parity,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--audit", type=Path, default=DEFAULT_AUDIT)
    args = parser.parse_args()
    report = train(
        args.dataset.resolve(),
        output=args.output.resolve(),
        audit_path=args.audit.resolve(),
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
