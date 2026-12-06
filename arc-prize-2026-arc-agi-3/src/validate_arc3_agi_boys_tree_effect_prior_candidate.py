"""Validate the AGI Boys system-effect tree-prior candidate."""

from __future__ import annotations

import hashlib
import json
import textwrap
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.audit_arc3_agi_boys_tree_system_prior_runtime import (
    run_checks as host_runtime_checks,
)
from src.build_arc3_agi_boys_tree_effect_prior_candidate import (
    BASE_DIR,
    BASE_NOTEBOOK,
    BASE_NOTEBOOK_SHA256,
    MODALITY_ADVISOR_MODULE,
    OUTPUT_DIR,
    build_module_source,
)


ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = OUTPUT_DIR
NOTEBOOK = CANDIDATE / "arc3_agi_boys_tree_effect_prior.ipynb"
METADATA = CANDIDATE / "kernel-metadata.json"
MANIFEST = CANDIDATE / "candidate_manifest.json"
MODULE = MODALITY_ADVISOR_MODULE
MODEL = ROOT / "models" / "arc3_counterfactual_direction_effect_trees_v4.json"
EVIDENCE = ROOT / "research" / "ARC3_TREE_PROMPT_TIERED_QWEN_20261031.json"
CROSSCHECK = (
    ROOT
    / "research"
    / "ARC3_TREE_PROMPT_SHORT_MARGIN_ADVISOR_QWEN_20261031.json"
)
EXPANDED = (
    ROOT
    / "research"
    / "ARC3_TREE_PROMPT_TIERED_EXPANDED_NOOP_BATCH1_QWEN_20261031.json"
)
EXPANDED_BATCH4 = (
    ROOT
    / "research"
    / "ARC3_TREE_PROMPT_TIERED_EXPANDED_NOOP_QWEN_20261031.json"
)
EXPANDED_CROSSCHECK = (
    ROOT
    / "research"
    / "ARC3_TREE_PROMPT_TIERED_EXPANDED_ADVISOR_QWEN_20261031.json"
)
OUTPUT = CANDIDATE / "validation.json"


def source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    base = json.loads(BASE_NOTEBOOK.read_text(encoding="utf-8"))
    metadata = json.loads(METADATA.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    evidence = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    crosscheck = json.loads(CROSSCHECK.read_text(encoding="utf-8"))
    expanded = json.loads(EXPANDED.read_text(encoding="utf-8"))
    expanded_batch4 = json.loads(EXPANDED_BATCH4.read_text(encoding="utf-8"))
    expanded_crosscheck = json.loads(
        EXPANDED_CROSSCHECK.read_text(encoding="utf-8")
    )

    activation_cells = [
        source(cell)
        for cell in notebook["cells"]
        if "ARC3_TREE_DIRECTION_ADVISOR_STATUS" in source(cell)
    ]
    module_cells = [
        source(cell)
        for cell in notebook["cells"]
        if source(cell).startswith(
            "%%writefile /kaggle/arc3_tree_direction_advisor.py"
        )
    ]
    embedded = (
        module_cells[0].split("\n", 1)[1]
        if len(module_cells) == 1
        else ""
    )
    activation = activation_cells[0] if activation_cells else ""
    start = activation.find("_SYSTEM_PRIOR_USER_RE =")
    start = activation.rfind("\n", 0, start) + 1
    installed = activation.find(
        "_sys_agent._arc3_tree_system_prior_installed = True"
    )
    bridge_source = (
        textwrap.dedent(
            activation[start : installed + len(
                "_sys_agent._arc3_tree_system_prior_installed = True"
            )]
        ).strip()
        if start >= 0 and installed >= start
        else ""
    )
    expected_short_prior = (
        "Previous action caused no visible change. Highest immediate-effect "
        "candidates: LEFT, DOWN. Test one before repeating that no-op."
    )
    expected_long_prior = (
        "A read-only immediate-effect model predicts that LEFT and DOWN are "
        "the two most likely board-changing actions."
    )
    try:
        compile(activation, "<candidate-activation>", "exec")
        activation_compiles = True
    except SyntaxError:
        activation_compiles = False
    host_runtime_high = host_runtime_checks(
        advisor_source=embedded,
        bridge_source=bridge_source,
        expected_prior=expected_short_prior,
        prior_marker="Previous action caused no visible change.",
        mock_probabilities=(0.1, 0.3, 0.6, 0.1),
    )
    host_runtime_low = host_runtime_checks(
        advisor_source=embedded,
        bridge_source=bridge_source,
        expected_prior=expected_long_prior,
        prior_marker="A read-only immediate-effect model predicts",
        mock_probabilities=(0.1, 0.35, 0.5, 0.1),
    )
    host_runtime = {
        "ok": (
            host_runtime_high.get("ok") is True
            and host_runtime_low.get("ok") is True
        ),
        "high_margin": host_runtime_high,
        "low_margin": host_runtime_low,
    }
    expected_module = build_module_source()

    unchanged = [
        index
        for index in range(min(len(notebook["cells"]), len(base["cells"])))
        if index not in {0, 40, 41}
        and source(notebook["cells"][index])
        == source(base["cells"][index])
    ]
    comparison = evidence["comparisons_vs_base"]["system_effect_tiered"]
    crosscheck_comparison = crosscheck["comparisons_vs_base"][
        "system_effect_short_margin_020"
    ]
    expanded_comparison = expanded["comparisons_vs_base"][
        "system_effect_tiered"
    ]
    expanded_batch4_comparison = expanded_batch4[
        "comparisons_vs_base"
    ]["system_effect_tiered"]
    expanded_crosscheck_comparison = expanded_crosscheck[
        "comparisons_vs_base"
    ]["system_effect_tiered"]
    checks = {
        "base_hash_exact": sha256(BASE_NOTEBOOK) == BASE_NOTEBOOK_SHA256,
        "notebook_json": isinstance(notebook.get("cells"), list),
        "notebook_under_1mb": NOTEBOOK.stat().st_size < 1_000_000,
        "cell_count_preserved": len(notebook["cells"]) == len(base["cells"]),
        "only_title_and_activation_changed": len(unchanged) == (
            len(base["cells"]) - 3
        ),
        "new_title": source(notebook["cells"][0]).startswith(
            "ARC3 AGI Boys Tree Effect Prior\n"
        ),
        "old_prior_absent": "A private runtime prior" not in activation,
        "new_effect_prior_present": (
            "Previous action caused no visible change" in activation
            and "A read-only immediate-effect model predicts" in activation
            and "margin >= 0.20" in activation
        ),
        "effect_prior_removal_regex": (
            "Previous action caused no visible change" in activation
            and "A read-only immediate-effect model predicts" in activation
        ),
        "activation_compiles": activation_compiles,
        "bridge_extracted": bool(bridge_source),
        "tree_dataset_attached": (
            "intoxicatinglips/arc3-counterfactual-direction-trees-v1"
            in metadata.get("dataset_sources", [])
        ),
        "tree_model_mounted_by_name": (
            "arc3_counterfactual_direction_effect_trees_v4.json"
            in activation
        ),
        "module_adapts_margin": "margin = advice.get(\"margin\")" in embedded,
        "module_hash_exact": (
            hashlib.sha256(embedded.encode("utf-8")).hexdigest()
            == hashlib.sha256(expected_module.encode("utf-8")).hexdigest()
        ),
        "model_file_present": MODEL.is_file(),
        "tree_margin_gate": "min_margin=0.04" in activation,
        "mouse_repeat_gate_enabled": "skip_mouse_repeat=True" in activation,
        "non_space_reorder_enabled": (
            "prefer_non_space_second=True" in activation
        ),
        "bounded_calls": (
            "max_calls_per_game=6" in activation
            and "max_calls_per_level=2" in activation
        ),
        "internet_disabled": metadata.get("enable_internet") is False,
        "gpu_enabled": metadata.get("enable_gpu") is True,
        "private_kernel": metadata.get("is_private") is True,
        "competition_attached": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-3"],
        "rtx_pro_6000": metadata.get("machine_shape")
        == "NvidiaRtxPro6000",
        "kernel_id_exact": metadata.get("id")
        == "intoxicatinglips/arc3-agi-boys-tree-effect-prior",
        "proxy_delta_exact": abs(
            comparison["game_macro_delta"] - 0.2706422018348623
        )
        < 1e-12,
        "proxy_zero_losses": comparison["game_losses"] == 0,
        "proxy_bootstrap_nonnegative": (
            comparison["game_cluster_bootstrap_95"][0] >= 0.0
        ),
        "crosscheck_nonregressive": (
            crosscheck_comparison["game_macro_delta"] > 0.0
            and crosscheck_comparison["game_losses"] == 0
        ),
        "expanded_noop_delta_exact": abs(
            expanded_comparison["game_macro_delta"]
            - 0.35103033921166676
        )
        < 1e-12,
        "expanded_noop_zero_losses": (
            expanded_comparison["game_losses"] == 0
        ),
        "expanded_noop_bootstrap_positive": (
            expanded_comparison["game_cluster_bootstrap_95"][0] > 0.0
        ),
        "expanded_batch4_positive": (
            expanded_batch4_comparison["game_macro_delta"] > 0.0
            and expanded_batch4_comparison["game_losses"] == 0
        ),
        "expanded_crosscheck_net_positive": (
            expanded_crosscheck_comparison["game_macro_delta"] > 0.0
            and expanded_crosscheck_comparison["game_wins"]
            > expanded_crosscheck_comparison["game_losses"]
        ),
        "host_runtime_audit": host_runtime.get("ok") is True,
        "local_authorization_closed": all(
            value is False
            for value in manifest.get("authorization", {}).values()
        ),
        "no_submission_call": all(
            token not in "\n".join(source(cell) for cell in notebook["cells"])
            for token in (
                "kaggle competitions submit",
                "competition_submit(",
                "/api/v1/competitions/submissions",
            )
        ),
    }
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(CANDIDATE),
        "notebook_sha256": sha256(NOTEBOOK),
        "base_notebook_sha256": sha256(BASE_NOTEBOOK),
        "module_sha256": hashlib.sha256(
            expected_module.encode("utf-8")
        ).hexdigest(),
        "model_sha256": sha256(MODEL),
        "checks": checks,
        "ok": all(checks.values()),
        "host_runtime_audit": host_runtime,
        "claim_boundary": (
            "Local component and proxy evidence only. The production "
            "Flash-Next model and complete-game hidden score are unmeasured."
        ),
    }
    OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
