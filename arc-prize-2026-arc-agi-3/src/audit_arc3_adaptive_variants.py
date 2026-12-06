"""Audit same-source identity across adaptive, floor, and v3 variants."""

from __future__ import annotations

import argparse
import difflib
import json
from pathlib import Path
from typing import Any

from src.build_arc3_adaptive_public_portfolio_candidate import VARIANTS
from src.build_arc3_composite_candidate import sha256, source


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_ADAPTIVE_VARIANT_IDENTITY.json"


def _load(profile: str) -> tuple[dict[str, Any], list[str]]:
    variant = VARIANTS[profile]
    directory = Path(variant["output"])
    notebook_path = directory / variant["code_file"]
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    return notebook, [source(cell) for cell in notebook["cells"]]


def audit(output: Path | None = None) -> dict[str, Any]:
    notebooks: dict[str, dict[str, Any]] = {}
    sources: dict[str, list[str]] = {}
    for profile in ("adaptive", "adaptive_floor", "v3"):
        notebooks[profile], sources[profile] = _load(profile)

    baseline = sources["v3"]
    comparisons = {}
    ok = True
    for profile in ("adaptive_floor", "adaptive"):
        candidate = sources[profile]
        differing = []
        if len(candidate) != len(baseline):
            differing = list(range(max(len(candidate), len(baseline))))
            ok = False
        else:
            differing = [
                index
                for index, (left, right) in enumerate(zip(baseline, candidate))
                if left != right
            ]
        allowed = [
            index
            for index in differing
            if "ARC3_COMPOSITE_PROFILE_STATUS" in baseline[index]
        ]
        disallowed = [index for index in differing if index not in allowed]
        if len(differing) != 1 or disallowed:
            ok = False
        comparisons[profile] = {
            "cell_count": len(candidate),
            "differing_cells": differing,
            "allowed_profile_cells": allowed,
            "disallowed_cells": disallowed,
            "runtime_cells_identical_beyond_default_profile": not disallowed,
            "diff_preview": (
                "\n".join(
                    difflib.unified_diff(
                        baseline[differing[0]].splitlines(),
                        candidate[differing[0]].splitlines(),
                        fromfile="v3",
                        tofile=profile,
                        lineterm="",
                    )
                )[:4_000]
                if len(differing) == 1
                else ""
            ),
        }

    report = {
        "schema_version": 1,
        "variants": {
            profile: {
                "kernel_id": VARIANTS[profile]["id"],
                "code_file": VARIANTS[profile]["code_file"],
                "cell_count": len(sources[profile]),
                "notebook_sha256": sha256(
                    Path(VARIANTS[profile]["output"])
                    / VARIANTS[profile]["code_file"]
                ),
            }
            for profile in ("adaptive", "adaptive_floor", "v3")
        },
        "comparisons": comparisons,
        "same_source_contract": (
            "Every adaptive/floor/control variant has identical runtime cells "
            "except the profile default cell."
        ),
        "ok": ok,
        "claim_boundary": (
            "Identity check only. No variant has a remote adaptive-profile "
            "result or a confirmed gain over 30.23."
        ),
    }
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = audit(args.output)
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
