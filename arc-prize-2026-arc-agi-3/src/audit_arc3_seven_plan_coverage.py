"""Audit coverage of the seven ARC3 improvement plans."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_JSON = ROOT / "research" / "ARC3_SEVEN_PLAN_COVERAGE_AUDIT.json"
DEFAULT_MARKDOWN = ROOT / "research" / "ARC3_SEVEN_PLAN_COVERAGE_AUDIT.md"
PLAN_DOCS = {
    "architecture": "research/ARC3_MODEL_ARCHITECTURE_DISCUSSION_20261025.md",
    "machine_learning": "research/ARC3_MACHINE_LEARNING_DISCUSSION_20261025.md",
    "attention": "research/ARC3_ATTENTION_IMPROVEMENT_PLAN_20261025.md",
    "data": "research/ARC3_DATA_OPTIMIZATION_TRANSFER_20261025.md",
    "postprocessing": "research/ARC3_POSTPROCESSING_PLAN_20261025.md",
    "routing": "research/ARC3_ROUTING_AND_RETRIEVAL_PLAN_20261025.md",
    "frontier": "research/ARC3_FRONTIER_RESEARCH_20261025.md",
}
STATUSES = {
    "implemented",
    "advisory_only",
    "rejected",
    "deferred",
    "remote_only",
}


ROWS: list[dict[str, Any]] = [
    # Model architecture.
    {
        "id": "arch.sparse_grid_input",
        "plan": "architecture",
        "mechanism": "sparse grid, object, and recent-action input representation",
        "status": "implemented",
        "decision": "used by deterministic advisory tools and neural preflights",
        "evidence": [
            "src/arc3_epistemic_controller.py",
            "src/audit_arc3_control_policy.py",
        ],
    },
    {
        "id": "arch.action_query_attention",
        "plan": "architecture",
        "mechanism": "candidate-action cross-attention",
        "status": "rejected",
        "decision": "best arm -2.47pp versus repeat-last",
        "evidence": ["research/experiments/H22_RESIDUAL_2D_CONTROL_POLICY.md"],
    },
    {
        "id": "arch.2d_position",
        "plan": "architecture",
        "mechanism": "explicit 2D sinusoidal action-query attention",
        "status": "rejected",
        "decision": "lost the game-held-out control gate",
        "evidence": ["research/ARC3_CONTROL_POLICY_AUDIT_COARSE.json"],
    },
    {
        "id": "arch.residual_prior",
        "plan": "architecture",
        "mechanism": "learned residual over repeat-last control prior",
        "status": "rejected",
        "decision": "CNN prior and attention prior both underperformed the heuristic",
        "evidence": ["research/experiments/H22_RESIDUAL_2D_CONTROL_POLICY.md"],
    },
    {
        "id": "arch.output_heads",
        "plan": "architecture",
        "mechanism": "multi-head action, value, uncertainty outputs",
        "status": "deferred",
        "decision": "candidate and effect heads were tested separately; joint head adaptation has no deployable exact checkpoint",
        "evidence": ["research/ARC3_FINETUNE_PREFLIGHT_20261025.md"],
        "blocker": "exact scored serving checkpoint exceeds the local 32 GiB deployment envelope",
    },
    {
        "id": "arch.local_rl",
        "plan": "architecture",
        "mechanism": "local RL or behavior cloning on exact interactive environments",
        "status": "deferred",
        "decision": "small supervised policy failed; public successful routes lack recovery trajectories and are not a sound RL corpus",
        "evidence": [
            "research/experiments/H22_RESIDUAL_2D_CONTROL_POLICY.md",
            "research/ARC3_DATA_OPTIMIZATION_TRANSFER_20261025.md",
        ],
        "blocker": "no legally trainable hidden-like simulator with recovery-rich rewards",
    },
    {
        "id": "arch.adapter_lora",
        "plan": "architecture",
        "mechanism": "LoRA/QLoRA/input adapter at the exact serving checkpoint",
        "status": "deferred",
        "decision": "policy permits it, but exact local serve/merge and skill-percentile evidence are absent",
        "evidence": ["research/ARC3_FINETUNE_PREFLIGHT_20261025.md"],
        "blocker": "exact checkpoint deployability and game-disjoint causal labels",
    },
    # Machine learning.
    {
        "id": "ml.logistic_effect",
        "plan": "machine_learning",
        "mechanism": "Logistic immediate-effect model",
        "status": "advisory_only",
        "decision": "grouped AUC 0.7488, but autonomous policies lost levels",
        "evidence": ["research/ARC3_COUNTERFACTUAL_EFFECT_DATA_20261025.md"],
    },
    {
        "id": "ml.extratrees_effect",
        "plan": "machine_learning",
        "mechanism": "high-specificity ExtraTrees no-op/HUD veto",
        "status": "rejected",
        "decision": "two-game support; guarded policy lost three net levels",
        "evidence": ["research/experiments/H24_HIGH_SPECIFICITY_EFFECT_VETO.md"],
    },
    {
        "id": "ml.click_effect",
        "plan": "machine_learning",
        "mechanism": "component-click immediate-effect scorer",
        "status": "advisory_only",
        "decision": "improved same-state target effect selection but lost complete-game levels",
        "evidence": ["research/ARC3_PUBLIC_CLICK_COUNTERFACTUAL_20261025.md"],
    },
    {
        "id": "ml.meta_label_ranker",
        "plan": "machine_learning",
        "mechanism": "meta-label residual control/click ranker",
        "status": "rejected",
        "decision": "grouped gain +1.77pp, below +3pp MDE; tree families regressed",
        "evidence": ["research/experiments/H21_UNIFIED_CANDIDATE_RANKER.md"],
    },
    {
        "id": "ml.uncertainty",
        "plan": "machine_learning",
        "mechanism": "confidence and disagreement based abstention",
        "status": "deferred",
        "decision": "high-confidence veto was tested and failed; no calibrated complete-game signal remains",
        "evidence": ["research/experiments/H24_HIGH_SPECIFICITY_EFFECT_VETO.md"],
        "blocker": "no hidden dev evidence for an abstention threshold",
    },
    {
        "id": "ml.per_game_adaptation",
        "plan": "machine_learning",
        "mechanism": "online per-game action/effect adaptation",
        "status": "implemented",
        "decision": "deterministic hierarchical lookup and shrunken current-game evidence are available as advisory tools",
        "evidence": ["src/arc3_epistemic_controller.py"],
    },
    {
        "id": "ml.hazard",
        "plan": "machine_learning",
        "mechanism": "hazard/survival model for retry timing",
        "status": "rejected",
        "decision": "holdout AUC 0.703 did not beat 0.795 level/action baseline",
        "evidence": ["research/ARC3_HAZARD_MODEL_AUDIT.json"],
    },
    {
        "id": "ml.uplift",
        "plan": "machine_learning",
        "mechanism": "causal uplift model for fork/retry treatment",
        "status": "remote_only",
        "decision": "requires real matched factorial outcomes",
        "evidence": ["research/DEV_REQUEST_EPISTEMIC.md"],
        "blocker": "explicit approval for remote dev",
    },
    {
        "id": "ml.retrieval",
        "plan": "machine_learning",
        "mechanism": "object/state retrieval and nearest-neighbor ranking",
        "status": "rejected",
        "decision": "object ranker and route-equivalence point ranker failed complete-game or fixed-split gates",
        "evidence": [
            "research/ARC3_OBJECT_RANKER_AUDIT.json",
            "research/experiments/H25_GOAL_AWARE_ROUTE_CLICK.md",
        ],
    },
    # Attention.
    {
        "id": "attention.object_relational",
        "plan": "attention",
        "mechanism": "object and relational attention",
        "status": "rejected",
        "decision": "deterministic object/relation evidence retained, learned autonomous override rejected",
        "evidence": ["research/ARC3_EPISTEMIC_SIGNAL_AUDIT.json"],
    },
    {
        "id": "attention.temporal_effect",
        "plan": "attention",
        "mechanism": "short/long temporal action-effect attention",
        "status": "advisory_only",
        "decision": "implemented as bounded history lookup and forecasts, not autonomous policy",
        "evidence": ["src/arc3_epistemic_controller.py"],
    },
    {
        "id": "attention.hud_dual_stream",
        "plan": "attention",
        "mechanism": "HUD/gameplay dual stream",
        "status": "implemented",
        "decision": "deterministic HUD-only suppression and guards are active",
        "evidence": ["src/arc3_runtime_postprocess.py"],
    },
    {
        "id": "attention.candidate_self",
        "plan": "attention",
        "mechanism": "candidate-set self-attention",
        "status": "deferred",
        "decision": "upstream candidate rankers had no complete-game signal",
        "evidence": ["research/experiments/H21_UNIFIED_CANDIDATE_RANKER.md"],
        "blocker": "candidate-selection signal",
    },
    {
        "id": "attention.scratch_global",
        "plan": "attention",
        "mechanism": "global scratch tokens",
        "status": "deferred",
        "decision": "not added after smaller attention models regressed",
        "evidence": ["research/experiments/H22_RESIDUAL_2D_CONTROL_POLICY.md"],
        "blocker": "no validated base attention policy",
    },
    {
        "id": "attention.scene_routing",
        "plan": "attention",
        "mechanism": "deterministic scene-conditioned routing",
        "status": "advisory_only",
        "decision": "route table retained; autonomous modality-routed policy lost four levels",
        "evidence": ["research/ARC3_MODEL_ROUTED_POLICY_SMOKE.json"],
    },
    {
        "id": "attention.learned_router",
        "plan": "attention",
        "mechanism": "learned soft/top-k router",
        "status": "rejected",
        "decision": "unified learned router did not beat deterministic routing",
        "evidence": ["research/experiments/H21_UNIFIED_CANDIDATE_RANKER.md"],
    },
    # Data.
    {
        "id": "data.control_counterfactual",
        "plan": "data",
        "mechanism": "exact one-step control counterfactuals",
        "status": "implemented",
        "decision": "2,259 real labels, zero probe errors",
        "evidence": ["datasets/arc3_public_counterfactual_v1/manifest.json"],
    },
    {
        "id": "data.click_counterfactual",
        "plan": "data",
        "mechanism": "exact one-step click counterfactuals",
        "status": "implemented",
        "decision": "4,269 real labels, zero probe errors",
        "evidence": ["datasets/arc3_public_click_counterfactual_v1/manifest.json"],
    },
    {
        "id": "data.future_route_labels",
        "plan": "data",
        "mechanism": "route-next equivalence labels",
        "status": "rejected",
        "decision": "fixed split reversed and complete policies lost levels",
        "evidence": ["research/experiments/H25_GOAL_AWARE_ROUTE_CLICK.md"],
    },
    {
        "id": "data.short_horizon",
        "plan": "data",
        "mechanism": "2-5 step recovery and progress labels",
        "status": "deferred",
        "decision": "one-step labels exhausted first; no validated outcome model",
        "evidence": ["research/ARC3_DATA_OPTIMIZATION_TRANSFER_20261025.md"],
        "blocker": "larger exact rollout budget and a progress definition for hidden goals",
    },
    {
        "id": "data.episode_uplift",
        "plan": "data",
        "mechanism": "episode/factorial intervention labels",
        "status": "remote_only",
        "decision": "requires approved matched dev runs",
        "evidence": ["research/DEV_REQUEST_EPISTEMIC.md"],
        "blocker": "explicit approval for remote dev",
    },
    {
        "id": "data.provenance",
        "plan": "data",
        "mechanism": "provenance, parser reconciliation, and split manifests",
        "status": "implemented",
        "decision": "both datasets carry hashes, game-disjoint splits, and zero-error audits",
        "evidence": [
            "datasets/arc3_public_counterfactual_v1/manifest.json",
            "datasets/arc3_public_click_counterfactual_v1/manifest.json",
        ],
    },
    {
        "id": "data.unknown_negatives",
        "plan": "data",
        "mechanism": "unknown/hard-negative handling",
        "status": "implemented",
        "decision": "unexecuted alternatives are not treated as negatives; exact executed labels are used",
        "evidence": ["research/ARC3_DATA_OPTIMIZATION_TRANSFER_20261025.md"],
    },
    {
        "id": "data.duplicate_weighting",
        "plan": "data",
        "mechanism": "near-duplicate compression and sample weights",
        "status": "implemented",
        "decision": "state groups stay in one split and ranker training uses per-group normalization",
        "evidence": ["src/audit_arc3_unified_candidate_ranker.py"],
    },
    {
        "id": "data.action_transforms",
        "plan": "data",
        "mechanism": "action-consistent D4 transformation",
        "status": "rejected",
        "decision": "improved attention relative to no augmentation but still lost repeat-last",
        "evidence": ["research/experiments/H22_RESIDUAL_2D_CONTROL_POLICY.md"],
    },
    {
        "id": "data.tta",
        "plan": "data",
        "mechanism": "decision-level test-time augmentation",
        "status": "deferred",
        "decision": "no validated ranker or action-coordinate parity across arbitrary games",
        "evidence": ["research/ARC3_DATA_OPTIMIZATION_TRANSFER_20261025.md"],
        "blocker": "semantic transform parity and positive candidate signal",
    },
    {
        "id": "data.multiview",
        "plan": "data",
        "mechanism": "raw/object/delta/HUD/local crop views",
        "status": "implemented",
        "decision": "episodic inspect/crop/diff and object tokens are available",
        "evidence": ["src/arc3_episodic_controller.py"],
    },
    {
        "id": "data.masked_pretraining",
        "plan": "data",
        "mechanism": "small contiguous masked pretraining",
        "status": "deferred",
        "decision": "small supervised policies failed; no deployable exact checkpoint",
        "evidence": ["research/ARC3_FINETUNE_PREFLIGHT_20261025.md"],
        "blocker": "deployment path and evidence that representation pretraining transfers",
    },
    {
        "id": "data.synthetic",
        "plan": "data",
        "mechanism": "targeted synthetic game data",
        "status": "deferred",
        "decision": "no hidden-like source with allowed training rights and verified target distribution",
        "evidence": ["research/ARC3_RULES_AND_LICENSE_AUDIT_20261024.md"],
        "blocker": "trainable source and transferable reward/task construction",
    },
    {
        "id": "data.per_game_prefix",
        "plan": "data",
        "mechanism": "bounded per-game adaptation prefix",
        "status": "implemented",
        "decision": "current-game action/effect counts and hierarchical lookup are online",
        "evidence": ["src/arc3_epistemic_controller.py"],
    },
    {
        "id": "data.click_region_generation",
        "plan": "data",
        "mechanism": "expanded object/border/grid click candidates",
        "status": "rejected",
        "decision": "unranked coverage 91.21% within distance 2, but effect-model top5 fell to 19.23%",
        "evidence": ["research/experiments/H27_REGION_CLICK_CANDIDATES.md"],
    },
    # Post-processing.
    {
        "id": "post.first_action_guard",
        "plan": "postprocessing",
        "mechanism": "first-action deadline and legal fallback",
        "status": "implemented",
        "decision": "runtime guard active with status artifact",
        "evidence": ["src/arc3_runtime_postprocess.py"],
    },
    {
        "id": "post.noop_latch",
        "plan": "postprocessing",
        "mechanism": "reversible no-op/HUD same-action latch",
        "status": "implemented",
        "decision": "one-step advisory refusal with override",
        "evidence": ["src/arc3_runtime_postprocess.py"],
    },
    {
        "id": "post.persistent_table",
        "plan": "postprocessing",
        "mechanism": "persistent state-action transposition table",
        "status": "advisory_only",
        "decision": "bounded hierarchical evidence tables retained; permanent blacklist rejected",
        "evidence": ["src/arc3_epistemic_controller.py"],
    },
    {
        "id": "post.phase_controller",
        "plan": "postprocessing",
        "mechanism": "BOOTSTRAP/EXPLORE/EXPLOIT/RECOVER/FINALIZE supervisor",
        "status": "advisory_only",
        "decision": "phase advice cannot stop or reset autonomously",
        "evidence": ["src/arc3_epistemic_controller.py"],
    },
    {
        "id": "post.queue_barrier",
        "plan": "postprocessing",
        "mechanism": "prediction-checked batch barrier",
        "status": "implemented",
        "decision": "hud_only is the selected default; any-barrier lost a later completion",
        "evidence": ["research/ARC3_QUEUE_BARRIER_POLICY_AUDIT.json"],
    },
    {
        "id": "post.scheduler",
        "plan": "postprocessing",
        "mechanism": "coverage/depth/stopping scheduler",
        "status": "rejected",
        "decision": "coverage, D-prime, level-1 floor, and Form-D1 were neutral or negative at full horizon",
        "evidence": [
            "research/ARC3_COVERAGE_SCHEDULER_AUDIT.json",
            "research/ARC3_FORM_SCHEDULER_AUDIT.json",
        ],
    },
    {
        "id": "post.undo_reset",
        "plan": "postprocessing",
        "mechanism": "UNDO/RESET arbitration and one-shot retry",
        "status": "implemented",
        "decision": "one-shot level-1 retry has positive independent-pass proxy; no automatic generic reset",
        "evidence": ["research/ARC3_LEVEL1_RETRY_AUDIT.md"],
    },
    {
        "id": "post.artifact_safety",
        "plan": "postprocessing",
        "mechanism": "artifact/fault isolation and sandbox cleanup",
        "status": "implemented",
        "decision": "atomic status artifacts and subprocess cleanup are installed",
        "evidence": ["src/arc3_runtime_postprocess.py"],
    },
    # Routing.
    {
        "id": "routing.exact_lookup",
        "plan": "routing",
        "mechanism": "exact state/action effect lookup",
        "status": "advisory_only",
        "decision": "71.29% selected coverage with confidence-aware backoff",
        "evidence": ["research/ARC3_EPISTEMIC_SIGNAL_AUDIT.json"],
    },
    {
        "id": "routing.relation_table",
        "plan": "routing",
        "mechanism": "generalized object/relation table",
        "status": "advisory_only",
        "decision": "role/object evidence is exposed but cannot autonomously override",
        "evidence": ["src/arc3_epistemic_controller.py"],
    },
    {
        "id": "routing.scene_table",
        "plan": "routing",
        "mechanism": "scene/operator route table",
        "status": "advisory_only",
        "decision": "deterministic route retained; autonomous route lost four levels",
        "evidence": ["research/ARC3_MODEL_ROUTED_POLICY_SMOKE.json"],
    },
    {
        "id": "routing.inverted_index",
        "plan": "routing",
        "mechanism": "object/action/effect inverted indexes",
        "status": "implemented",
        "decision": "bounded retrieval returns evidence IDs, not replayable actions",
        "evidence": ["src/arc3_epistemic_controller.py"],
    },
    {
        "id": "routing.caches",
        "plan": "routing",
        "mechanism": "feature/score/transition caches",
        "status": "implemented",
        "decision": "bounded in-memory caches and level invalidation are in the episodic controller",
        "evidence": ["src/arc3_episodic_controller.py"],
    },
    {
        "id": "routing.hierarchical_backoff",
        "plan": "routing",
        "mechanism": "K4 to K-1 hierarchical key backoff",
        "status": "advisory_only",
        "decision": "lookup accuracy improved, but no autonomous override",
        "evidence": ["research/ARC3_EPISTEMIC_SIGNAL_AUDIT.json"],
    },
    {
        "id": "routing.learned_table",
        "plan": "routing",
        "mechanism": "compiled decision-tree/GBDT router",
        "status": "rejected",
        "decision": "learned control/click candidate rankers failed game-held-out gates",
        "evidence": ["research/experiments/H21_UNIFIED_CANDIDATE_RANKER.md"],
    },
    {
        "id": "routing.confidence",
        "plan": "routing",
        "mechanism": "route confidence, support, abstention, invalidation",
        "status": "implemented",
        "decision": "support/freshness/full-effect distributions are exposed",
        "evidence": ["src/arc3_epistemic_controller.py"],
    },
    {
        "id": "routing.public_oracle",
        "plan": "routing",
        "mechanism": "exact public-route state oracle",
        "status": "deferred",
        "decision": "985/985 public checkpoints correct, but public games are not hidden leaderboard games",
        "evidence": ["research/ARC3_PUBLIC_ROUTE_ORACLE_20261025.md"],
        "blocker": "development-only data distribution",
    },
    # Frontier research.
    {
        "id": "frontier.lossless_store",
        "plan": "frontier",
        "mechanism": "lossless frame/transition store",
        "status": "implemented",
        "decision": "stable transition evidence IDs and per-game files",
        "evidence": ["src/arc3_episodic_controller.py"],
    },
    {
        "id": "frontier.history_search",
        "plan": "frontier",
        "mechanism": "programmatic history search and pixel inspection",
        "status": "implemented",
        "decision": "bounded read-only sandbox helpers",
        "evidence": ["src/arc3_episodic_controller.py"],
    },
    {
        "id": "frontier.playbook",
        "plan": "frontier",
        "mechanism": "evidence-linked persistent playbook",
        "status": "implemented",
        "decision": "verified claims require real transition IDs",
        "evidence": ["src/arc3_episodic_controller.py"],
    },
    {
        "id": "frontier.prediction_queue",
        "plan": "frontier",
        "mechanism": "prediction-checked action queues",
        "status": "implemented",
        "decision": "first mismatch/HUD/transition/terminal stops the queue",
        "evidence": ["src/arc3_prediction_gate.py"],
    },
    {
        "id": "frontier.goal_roles",
        "plan": "frontier",
        "mechanism": "goal hypotheses and functional roles",
        "status": "advisory_only",
        "decision": "evidence-linked advice only",
        "evidence": ["src/arc3_epistemic_controller.py"],
    },
    {
        "id": "frontier.world_model",
        "plan": "frontier",
        "mechanism": "executable world model with exact replay gate",
        "status": "implemented",
        "decision": "planning is allowed only after exact observed-history replay",
        "evidence": ["src/arc3_epistemic_controller.py"],
    },
    {
        "id": "frontier.frontier_graph",
        "plan": "frontier",
        "mechanism": "observed-state frontier graph fallback",
        "status": "rejected",
        "decision": "standalone fallback lost four net levels on both evaluation panels",
        "evidence": ["research/CANDIDATE_PROMOTION_DECISIONS.json"],
    },
    {
        "id": "frontier.repl_context",
        "plan": "frontier",
        "mechanism": "persistent REPL and context recovery",
        "status": "implemented",
        "decision": "frozen base persistence plus evidence/playbook handoff",
        "evidence": ["src/arc3_episodic_controller.py"],
    },
    {
        "id": "frontier.lean_arm",
        "plan": "frontier",
        "mechanism": "deterministic lean matched arm",
        "status": "remote_only",
        "decision": "all static and switch-matrix gates pass; hidden effect requires approved dev",
        "evidence": [
            "kaggle_kernels/epistemic_factorial/deterministic_lean/candidate_manifest.json",
            "research/ARC3_EPISTEMIC_FACTORIAL_INTEGRATION.json",
        ],
        "blocker": "explicit approval for matched remote dev",
    },
]


def _summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_plan: dict[str, Counter[str]] = defaultdict(Counter)
    for row in rows:
        by_plan[row["plan"]][row["status"]] += 1
    return {
        "rows": len(rows),
        "plans": len(by_plan),
        "status_totals": dict(
            sorted(Counter(row["status"] for row in rows).items())
        ),
        "by_plan": {
            plan: dict(sorted(counts.items()))
            for plan, counts in sorted(by_plan.items())
        },
    }


def build() -> dict[str, Any]:
    errors = []
    for row in ROWS:
        if row["status"] not in STATUSES:
            errors.append(f"{row['id']}: invalid status {row['status']}")
        if row["status"] in {"deferred", "remote_only"} and not row.get(
            "blocker"
        ):
            errors.append(f"{row['id']}: missing blocker")
        for evidence in row["evidence"]:
            path = ROOT / evidence
            if not path.is_file():
                errors.append(f"{row['id']}: missing evidence {evidence}")
    for plan, relative in PLAN_DOCS.items():
        if not (ROOT / relative).is_file():
            errors.append(f"{plan}: missing plan document {relative}")
    status = _summary(ROWS)
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "plan_documents": PLAN_DOCS,
        "summary": status,
        "rows": ROWS,
        "errors": errors,
        "ok": not errors,
        "scope": (
            "Every material mechanism from the seven 2026-10-25 ARC3 plans "
            "is assigned an implementation or falsification state. Deferred "
            "and remote-only rows are explicit non-claims."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# ARC3 Seven-Plan Coverage Audit",
        "",
        f"Created: `{report['created_at']}`",
        "",
        report["scope"],
        "",
        "## Summary",
        "",
        "| Plan | Implemented | Advisory only | Rejected | Deferred | Remote only |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for plan, counts in report["summary"]["by_plan"].items():
        lines.append(
            f"| {plan} | {counts.get('implemented', 0)} | "
            f"{counts.get('advisory_only', 0)} | "
            f"{counts.get('rejected', 0)} | "
            f"{counts.get('deferred', 0)} | "
            f"{counts.get('remote_only', 0)} |"
        )
    for plan in PLAN_DOCS:
        lines.extend(
            [
                "",
                f"## {plan}",
                "",
                "| Mechanism | Status | Decision | Evidence / blocker |",
                "|---|---|---|---|",
            ]
        )
        for row in report["rows"]:
            if row["plan"] != plan:
                continue
            evidence = ", ".join(f"`{value}`" for value in row["evidence"])
            blocker = row.get("blocker")
            detail = evidence + (f"; blocker: {blocker}" if blocker else "")
            lines.append(
                f"| {row['mechanism']} | `{row['status']}` | "
                f"{row['decision']} | {detail} |"
            )
    lines.extend(
        [
            "",
            "## Decision",
            "",
            "All material local mechanisms are implemented, retained as advisory "
            "tools, falsified, or explicitly blocked. The unresolved comparison "
            "is not another local model: it is the hidden matched dev between "
            "`control`, `deterministic_lean`, and `full`.",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    report = build()
    DEFAULT_JSON.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    DEFAULT_MARKDOWN.write_text(
        render_markdown(report) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report["summary"], indent=2, sort_keys=True))
    if report["errors"]:
        print(json.dumps(report["errors"], indent=2))
        raise SystemExit(1)


if __name__ == "__main__":
    main()
