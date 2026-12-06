"""Static, fail-closed validation for the adaptive public ARC3 candidate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from src.arc3_public_trick_portfolio import PUBLIC_TRICKS
from src.build_arc3_adaptive_public_portfolio_candidate import (
    OUTPUT_DIR,
    NOTEBOOK_NAME,
)
from src.build_arc3_composite_candidate import (
    embedded_file_source,
    sha256,
    source,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_ADAPTIVE_PUBLIC_PORTFOLIO_VALIDATION.json"
)


def validate(
    candidate_dir: Path = OUTPUT_DIR,
    *,
    expected_profile: str = "adaptive",
    output: Path | None = None,
) -> dict[str, Any]:
    candidate_dir = candidate_dir.resolve()
    metadata_path = candidate_dir / "kernel-metadata.json"
    manifest_path = candidate_dir / "candidate_manifest.json"
    readme_path = candidate_dir / "README.md"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    notebook_path = candidate_dir / metadata["code_file"]
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    cells = notebook.get("cells", [])
    sources = [source(cell) for cell in cells]
    text = "\n".join(sources)

    adaptive_source, adaptive_count = embedded_file_source(
        notebook,
        "/kaggle/arc3_adaptive_context_budget.py",
    )
    portfolio_source, portfolio_count = embedded_file_source(
        notebook,
        "/kaggle/arc3_public_trick_portfolio.py",
    )
    profile_cells = [
        item for item in sources if "ARC3_COMPOSITE_PROFILE_STATUS" in item
    ]
    profile_source = profile_cells[0] if len(profile_cells) == 1 else ""
    adaptive_activation = [
        (index, item)
        for index, item in enumerate(sources)
        if "ARC3_ADAPTIVE_CONTEXT_STATUS" in item
        and "arc3_adaptive_context_budget" in item
    ]
    memory_activation = [
        (index, item)
        for index, item in enumerate(sources)
        if "SOLVED_LEVEL_MEMORY_STATUS" in item
        and "install_solved_level_memory(" in item
    ]
    capture = [
        (index, item)
        for index, item in enumerate(sources)
        if "_CB_BASE_METHODS = _cb.capture_methods(" in item
    ]
    breaker = [
        (index, item)
        for index, item in enumerate(sources)
        if "_cb.install(" in item
        and "ARC3_COMPOSITE_CIRCUIT_BREAKER_STATUS" in item
    ]
    optional_layer_indices = [
        index
        for index, item in enumerate(sources)
        if any(
            marker in item
            for marker in (
                "HYPOTHESIS_PROBE_STATUS",
                "ARC3_FRONTIER_CONTROLLER_STATUS",
                "ARC3_EPISTEMIC_CONTROLLER_STATUS",
                "GOAL_PREDICATE_VERIFIER_STATUS",
                "ARC3_TOOL_RISK_CONTROL_STATUS",
            )
        )
    ]

    missing_tricks = [
        trick.id
        for trick in PUBLIC_TRICKS
        if f'"id": "{trick.id}"' not in portfolio_source
        and f'"{trick.id}"' not in portfolio_source
    ]
    compile_errors: list[str] = []
    for label, module_source in (
        ("adaptive_context", adaptive_source),
        ("public_portfolio", portfolio_source),
    ):
        try:
            compile(module_source, f"<{label}>", "exec")
        except SyntaxError as exc:
            compile_errors.append(f"{label}: {exc}")

    checks = {
        "notebook_under_upload_limit": notebook_path.stat().st_size < 1_000_000,
        "metadata_code_file_matches": metadata.get("code_file")
        in {
            "candidate_duck_memory_adaptive_public.ipynb",
            "candidate_duck_memory_adaptive_floor.ipynb",
            "arc3_memory_adaptive_v3_control.ipynb",
        },
        "metadata_private": bool(metadata.get("is_private")),
        "metadata_rtx": metadata.get("machine_shape")
        == "NvidiaRtxPro6000",
        "manifest_base_is_scored_memory_v3": (
            manifest.get("base_candidate") == "candidate_duck_memory"
            and manifest.get("base_scored_reference") == 30.23
        ),
        "adaptive_module_embedded_once": adaptive_count == 1,
        "portfolio_module_embedded_once": portfolio_count == 1,
        "embedded_modules_compile": not compile_errors,
        "adaptive_module_matches_source": adaptive_source
        == (ROOT / "src/arc3_adaptive_context_budget.py").read_text(
            encoding="utf-8"
        ),
        "portfolio_module_matches_source": portfolio_source
        == (ROOT / "src/arc3_public_trick_portfolio.py").read_text(
            encoding="utf-8"
        ),
        "default_profile_matches_variant": (
            (
                '_profile_os.environ.get("ARC3_COMPOSITE_PROFILE", '
                f'"{expected_profile}")'
            )
            in profile_source
            and manifest.get("default_profile") == expected_profile
        ),
        "v3_profile_present": 'elif _PROFILE == "v3":' in profile_source,
        "v3_profile_disables_adaptive_context": (
            '"ARC3_ADAPTIVE_CONTEXT_BUDGET": "0"' in profile_source
        ),
        "adaptive_floor_profile_present": (
            'if _PROFILE == "adaptive_floor":' in profile_source
        ),
        "adaptive_profile_present": (
            'elif _PROFILE == "adaptive":' in profile_source
        ),
        "adaptive_profile_memory_on": (
            '"ARC3_SOLVED_LEVEL_MEMORY": "1"' in profile_source
        ),
        "adaptive_profile_no_hard_progress_cut": (
            '"ARC3_HP_NO_PROGRESS_ACTIONS": "1000000000"'
            in profile_source
        ),
        "adaptive_profile_prediction_off": (
            '"ARC3_PREDICTION_GATE": "0"' in profile_source
        ),
        "adaptive_profile_episodic_off": (
            '"ARC3_EPISODIC_MEMORY": "0"' in profile_source
        ),
        "adaptive_profile_goal_verifier_off": (
            '"ARC3_GOAL_PREDICATE_VERIFIER": "0"'
            in profile_source
        ),
        "adaptive_profile_death_guard_off": (
            '"ARC3_DEATH_REPEAT_GUARD": "0"' in profile_source
        ),
        "adaptive_profile_noop_guard_on": (
            '"ARC3_NOOP_REPEAT_GUARD": "1"' in profile_source
        ),
        "adaptive_profile_staged_retry_on": (
            '"ARC3_HP_LEVEL1_RETRY_STAGED": "1"' in profile_source
        ),
        "adaptive_profile_context_enabled": (
            '"ARC3_ADAPTIVE_CONTEXT_BUDGET": "1"' in profile_source
        ),
        "adaptive_budget_bounded": (
            '"ARC3_ADAPTIVE_CONTEXT_MIN_TOKENS": "65536"'
            in profile_source
            and '"ARC3_ADAPTIVE_CONTEXT_MAX_TOKENS": str(max(1024, '
            in profile_source
            and "int(_profile_os.environ.get(\"LOCAL_ANALYZER_CONTEXT_WINDOW\""
            in profile_source
        ),
        "adaptive_cache_health_gate": (
            '"ARC3_ADAPTIVE_CACHE_HIT_LOW": "0.50"'
            in profile_source
            and '"ARC3_ADAPTIVE_CACHE_HIT_HEALTHY": "0.70"'
            in profile_source
        ),
        "adaptive_drain_scales_with_budget": (
            '"ARC3_ADAPTIVE_DRAIN_RATIO": "0.49"'
            in profile_source
            and '"ARC3_ADAPTIVE_DRAIN_MIN_TOKENS": "24576"'
            in profile_source
            and '"ARC3_ADAPTIVE_DRAIN_MAX_TOKENS": "58368"'
            in profile_source
        ),
        "profile_uses_declared_environment_names": (
            "LOCAL_ANALYZER_CONTEXT_WINDOW -" not in profile_source
            and "LOCAL_ANALYZER_MAX_OUTPUT -" not in profile_source
        ),
        "adaptive_image_bounded": (
            '"ARC3_ADAPTIVE_IMAGE_MIN_SCALE": "4"'
            in profile_source
            and '"ARC3_ADAPTIVE_IMAGE_MAX_SCALE": "10"'
            in profile_source
        ),
        "adaptive_image_share_gate": (
            '"ARC3_ADAPTIVE_IMAGE_SHARE_HIGH": "0.17"'
            in profile_source
            and '"ARC3_ADAPTIVE_IMAGE_HIGH_SHARE_TURNS": "2"'
            in profile_source
            and '"ARC3_ADAPTIVE_IMAGE_DOWNGRADES_PER_LEVEL": "2"'
            in profile_source
            and '"ARC3_ADAPTIVE_IMAGE_RESTORE_COOLDOWN_TURNS": "4"'
            in profile_source
            and '"ARC3_ADAPTIVE_MAX_BUDGET_CHANGES_PER_LEVEL": "8"'
            in profile_source
        ),
        "adaptive_activation_once": len(adaptive_activation) == 1,
        "adaptive_activation_after_memory": (
            len(memory_activation) == 1
            and len(adaptive_activation) == 1
            and memory_activation[0][0] < adaptive_activation[0][0]
        ),
        "breaker_capture_after_adaptive": (
            len(capture) == 1
            and len(adaptive_activation) == 1
            and adaptive_activation[0][0] < capture[0][0]
        ),
        "optional_layers_after_capture": (
            len(capture) == 1
            and bool(optional_layer_indices)
            and min(optional_layer_indices) > capture[0][0]
        ),
        "breaker_installed_last": (
            len(breaker) == 1
            and all(breaker[0][0] > index for index in optional_layer_indices)
        ),
        "breaker_restores_memory_v3": (
            "fallback_to_memory_v3" in text
            and 'setattr(tool_agent_cls, name, method)' in text
        ),
        "startup_keepalive_installed": (
            "[KA] keep-alive armed" in text
            and "ARC3_KEEPALIVE_SECONDS" in text
        ),
        "gateway_and_start_reset_hardening": (
            "[GW] start retry installed" in text
            and "timeout_s: float = 3600.0" in text
            and "for _gw_attempt in range(1, 6):" in text
        ),
        "startup_preflight_installed": (
            "STARTUP_PREFLIGHT_PATH" in text
            and "STARTUP_PREFLIGHT failed" in text
        ),
        "portfolio_registry_complete": not missing_tricks,
        "portfolio_has_all_public_tricks": len(PUBLIC_TRICKS) >= 30,
        "adaptive_install_fail_open": (
            "except Exception as _acb_exc:" in "\n".join(
                item for _, item in adaptive_activation
            )
            and '"fail_open": True' in "\n".join(
                item for _, item in adaptive_activation
            )
        ),
        "adaptive_uses_real_image_accounting": (
            '"_split_messages_for_estimate"' in "\n".join(
                item for _, item in adaptive_activation
            )
            and "split_image_tokens=" in "\n".join(
                item for _, item in adaptive_activation
            )
        ),
        "adaptive_uses_real_cache_accounting": (
            '"_accumulate_usage_tokens"' in adaptive_source
            and "observe_usage(" in adaptive_source
            and "cached_tokens" in adaptive_source
        ),
        "adaptive_drain_is_per_agent": (
            "tool_agent_module=_acb_tool_agent" in "\n".join(
                item for _, item in adaptive_activation
            )
            and "_ACTIVE_DRAIN_TOKENS" in adaptive_source
            and "_context_drain_tokens" in adaptive_source
        ),
        "no_remote_authorization": all(
            value is False
            for value in manifest.get("authorization", {}).values()
        ),
        "manifest_notebook_hash_matches": manifest["files"]["notebook"][
            "sha256"
        ]
        == sha256(notebook_path),
        "manifest_metadata_hash_matches": manifest["files"]["metadata"][
            "sha256"
        ]
        == sha256(metadata_path),
        "manifest_readme_hash_matches": manifest["files"]["readme"][
            "sha256"
        ]
        == sha256(readme_path),
    }
    failed = [name for name, passed in checks.items() if not passed]
    report = {
        "schema_version": 1,
        "candidate_dir": str(candidate_dir),
        "expected_profile": expected_profile,
        "notebook_bytes": notebook_path.stat().st_size,
        "registry_size": len(PUBLIC_TRICKS),
        "missing_tricks": missing_tricks,
        "compile_errors": compile_errors,
        "cell_order": {
            "memory_activation": (
                memory_activation[0][0] if len(memory_activation) == 1 else None
            ),
            "adaptive_activation": (
                adaptive_activation[0][0]
                if len(adaptive_activation) == 1
                else None
            ),
            "breaker_capture": capture[0][0] if len(capture) == 1 else None,
            "optional_layers": optional_layer_indices,
            "breaker_install": breaker[0][0] if len(breaker) == 1 else None,
        },
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "ready_for_local_screen": not failed,
        "ready_for_remote_dev": False,
        "confirmed_delta_vs_30_23": 0.0,
        "claim_boundary": (
            "Static and unit-test readiness only. No adaptive profile run, "
            "remote dev, scoring submission, or score claim has occurred."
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
    parser.add_argument("--candidate-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--expected-profile",
        choices=("adaptive", "adaptive_floor", "v3"),
        default="adaptive",
    )
    args = parser.parse_args()
    report = validate(
        args.candidate_dir,
        expected_profile=args.expected_profile,
        output=args.output,
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
