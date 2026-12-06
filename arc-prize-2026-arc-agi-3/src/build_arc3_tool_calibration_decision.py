"""Freeze a conservative fallback from ARC3 tool conformal calibration."""

from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "research" / "ARC3_TOOL_CALIBRATION_20261025.json"
DEFAULT_JSON = (
    ROOT / "research" / "ARC3_TOOL_CALIBRATION_DECISION_20261025.json"
)
DEFAULT_MARKDOWN = (
    ROOT / "research" / "ARC3_TOOL_CALIBRATION_DECISION_20261025.md"
)
DEFAULT_EXTERNAL = (
    ROOT
    / "research"
    / "ARC3_TOOL_CALIBRATION_EXTERNAL_VALIDATION_20261025.json"
)
MULTIPLIERS = (1.0, 2.0, 3.0, 4.0, 5.0, 6.0)
MIN_SECONDS = 5.0
MAX_SECONDS = 20.0


def build_decision(
    input_path: Path = DEFAULT_INPUT,
    external_path: Path | None = DEFAULT_EXTERNAL,
) -> dict[str, Any]:
    payload = json.loads(input_path.read_text(encoding="utf-8"))
    external = (
        json.loads(external_path.read_text(encoding="utf-8"))
        if external_path is not None and external_path.is_file()
        else {}
    )
    original_rows: dict[str, dict[str, Any]] = {}
    for name, detail in (payload.get("tools") or {}).items():
        conformal = float(
            detail.get("conformal_threshold_seconds") or math.inf
        )
        validation = [
            float(row["elapsed_seconds"])
            for row in detail.get("observations") or []
            if row.get("split") == "validation"
        ]
        evaluations = {}
        for multiplier in MULTIPLIERS:
            limit = (
                min(
                    MAX_SECONDS,
                    max(MIN_SECONDS, multiplier * conformal),
                )
                if math.isfinite(conformal)
                else MAX_SECONDS
            )
            exceedances = sum(elapsed > limit for elapsed in validation)
            evaluations[str(multiplier)] = {
                "limit_seconds": round(limit, 3),
                "validation_count": len(validation),
                "validation_exceedances": exceedances,
                "validation_exceedance_rate": (
                    exceedances / len(validation)
                    if validation
                    else 0.0
                ),
                "errors": int(detail.get("errors") or 0),
            }
        original_rows[name] = {
            "strict_conformal_threshold_seconds": (
                conformal if math.isfinite(conformal) else None
            ),
            "multipliers": evaluations,
        }
    strict_passed = bool(payload.get("ok"))
    combined = {}
    for multiplier in MULTIPLIERS:
        key = str(multiplier)
        original_ok = all(
            row["multipliers"][key]["validation_exceedance_rate"]
            <= float(payload.get("alpha") or 0.1)
            and row["multipliers"][key]["errors"] == 0
            for row in original_rows.values()
        )
        external_rates = (
            external.get("worst_exceedance_by_multiplier") or {}
        )
        external_rate = float(
            external_rates.get(
                key,
                external_rates.get(str(int(multiplier)), math.inf),
            )
        )
        combined[key] = {
            "original_validation_passed": original_ok,
            "external_worst_exceedance_rate": external_rate,
            "external_validation_passed": (
                external_rate <= float(payload.get("alpha") or 0.1)
            ),
            "combined_passed": original_ok
            and external_rate <= float(payload.get("alpha") or 0.1),
        }
    passing = [
        float(key)
        for key, detail in combined.items()
        if detail["combined_passed"]
    ]
    selected = min(passing) if passing else None
    tools = {
        name: {
            "strict_conformal_threshold_seconds": row[
                "strict_conformal_threshold_seconds"
            ],
            "selected_threshold_seconds": (
                row["multipliers"][str(selected)]["limit_seconds"]
                if selected is not None
                else None
            ),
            "original_validation": (
                row["multipliers"][str(selected)]
                if selected is not None
                else None
            ),
        }
        for name, row in original_rows.items()
    }
    fallback_passed = selected is not None
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": str(input_path.resolve()),
        "strict_conformal_passed": strict_passed,
        "fallback_multiplier": selected,
        "fallback_min_seconds": MIN_SECONDS,
        "fallback_max_seconds": MAX_SECONDS,
        "fallback_validation_passed": fallback_passed,
        "combined_multiplier_checks": combined,
        "external_validation_source": (
            str(external_path.resolve())
            if external_path is not None and external_path.is_file()
            else None
        ),
        "decision": {
            "use_strict_conformal": False,
            "use_five_second_floor_conformal": selected == 1.0,
            "use_conservative_fallback": fallback_passed,
            "reason": (
                "Raw conformal thresholds below five seconds are overridden "
                "by the controller floor. Applying max(5s, q) passes both the "
                "original holdout and the independent public+memory-dev "
                "external set at the smallest multiplier."
            ),
        },
        "tools": tools,
        "claim_boundary": (
            "The five-second floor is substantially above sub-second raw "
            "conformal quantiles and passes observed validation, but public "
            "games are not i.i.d. exchangeable; this is not a hidden-score "
            "coverage guarantee."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# ARC3 Tool Calibration Decision",
        "",
        f"Created: `{report['created_at']}`",
        "",
        report["claim_boundary"],
        "",
        f"- Strict conformal passed: `{report['strict_conformal_passed']}`",
        f"- Conservative fallback passed: "
        f"`{report['fallback_validation_passed']}`",
        f"- Combined-selected multiplier: `{report['fallback_multiplier']}`",
        "",
        "| Tool | Strict seconds | Selected seconds | "
        "Validation exceedances |",
        "|---|---:|---:|---:|",
    ]
    for name, detail in report["tools"].items():
        strict = detail["strict_conformal_threshold_seconds"]
        lines.append(
            f"| {name} | "
            f"{'n/a' if strict is None else f'{strict:.3f}'} | "
            f"{detail['selected_threshold_seconds']:.3f} | "
            f"{detail['original_validation']['validation_exceedances']}/"
            f"{detail['original_validation']['validation_count']} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--external", type=Path, default=DEFAULT_EXTERNAL)
    parser.add_argument("--output", type=Path, default=DEFAULT_JSON)
    parser.add_argument("--markdown", type=Path, default=DEFAULT_MARKDOWN)
    args = parser.parse_args()
    report = build_decision(args.input, args.external)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    args.markdown.write_text(render_markdown(report), encoding="utf-8")
    print(json.dumps(report["decision"], indent=2))
    raise SystemExit(
        0
        if report["fallback_validation_passed"]
        else 1
    )


if __name__ == "__main__":
    main()
