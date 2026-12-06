# ARC3 Seven-Plan Coverage Audit

Created: `2026-10-25T06:36:23.505440+00:00`

Every material mechanism from the seven 2026-10-25 ARC3 plans is assigned an implementation or falsification state. Deferred and remote-only rows are explicit non-claims.

## Summary

| Plan | Implemented | Advisory only | Rejected | Deferred | Remote only |
|---|---:|---:|---:|---:|---:|
| architecture | 1 | 0 | 3 | 3 | 0 |
| attention | 1 | 2 | 2 | 2 | 0 |
| data | 7 | 0 | 3 | 4 | 1 |
| frontier | 6 | 1 | 1 | 0 | 1 |
| machine_learning | 1 | 2 | 4 | 1 | 1 |
| postprocessing | 5 | 2 | 1 | 0 | 0 |
| routing | 3 | 4 | 1 | 1 | 0 |

## architecture

| Mechanism | Status | Decision | Evidence / blocker |
|---|---|---|---|
| sparse grid, object, and recent-action input representation | `implemented` | used by deterministic advisory tools and neural preflights | `src/arc3_epistemic_controller.py`, `src/audit_arc3_control_policy.py` |
| candidate-action cross-attention | `rejected` | best arm -2.47pp versus repeat-last | `research/experiments/H22_RESIDUAL_2D_CONTROL_POLICY.md` |
| explicit 2D sinusoidal action-query attention | `rejected` | lost the game-held-out control gate | `research/ARC3_CONTROL_POLICY_AUDIT_COARSE.json` |
| learned residual over repeat-last control prior | `rejected` | CNN prior and attention prior both underperformed the heuristic | `research/experiments/H22_RESIDUAL_2D_CONTROL_POLICY.md` |
| multi-head action, value, uncertainty outputs | `deferred` | candidate and effect heads were tested separately; joint head adaptation has no deployable exact checkpoint | `research/ARC3_FINETUNE_PREFLIGHT_20261025.md`; blocker: exact scored serving checkpoint exceeds the local 32 GiB deployment envelope |
| local RL or behavior cloning on exact interactive environments | `deferred` | small supervised policy failed; public successful routes lack recovery trajectories and are not a sound RL corpus | `research/experiments/H22_RESIDUAL_2D_CONTROL_POLICY.md`, `research/ARC3_DATA_OPTIMIZATION_TRANSFER_20261025.md`; blocker: no legally trainable hidden-like simulator with recovery-rich rewards |
| LoRA/QLoRA/input adapter at the exact serving checkpoint | `deferred` | policy permits it, but exact local serve/merge and skill-percentile evidence are absent | `research/ARC3_FINETUNE_PREFLIGHT_20261025.md`; blocker: exact checkpoint deployability and game-disjoint causal labels |

## machine_learning

| Mechanism | Status | Decision | Evidence / blocker |
|---|---|---|---|
| Logistic immediate-effect model | `advisory_only` | grouped AUC 0.7488, but autonomous policies lost levels | `research/ARC3_COUNTERFACTUAL_EFFECT_DATA_20261025.md` |
| high-specificity ExtraTrees no-op/HUD veto | `rejected` | two-game support; guarded policy lost three net levels | `research/experiments/H24_HIGH_SPECIFICITY_EFFECT_VETO.md` |
| component-click immediate-effect scorer | `advisory_only` | improved same-state target effect selection but lost complete-game levels | `research/ARC3_PUBLIC_CLICK_COUNTERFACTUAL_20261025.md` |
| meta-label residual control/click ranker | `rejected` | grouped gain +1.77pp, below +3pp MDE; tree families regressed | `research/experiments/H21_UNIFIED_CANDIDATE_RANKER.md` |
| confidence and disagreement based abstention | `deferred` | high-confidence veto was tested and failed; no calibrated complete-game signal remains | `research/experiments/H24_HIGH_SPECIFICITY_EFFECT_VETO.md`; blocker: no hidden dev evidence for an abstention threshold |
| online per-game action/effect adaptation | `implemented` | deterministic hierarchical lookup and shrunken current-game evidence are available as advisory tools | `src/arc3_epistemic_controller.py` |
| hazard/survival model for retry timing | `rejected` | holdout AUC 0.703 did not beat 0.795 level/action baseline | `research/ARC3_HAZARD_MODEL_AUDIT.json` |
| causal uplift model for fork/retry treatment | `remote_only` | requires real matched factorial outcomes | `research/DEV_REQUEST_EPISTEMIC.md`; blocker: explicit approval for remote dev |
| object/state retrieval and nearest-neighbor ranking | `rejected` | object ranker and route-equivalence point ranker failed complete-game or fixed-split gates | `research/ARC3_OBJECT_RANKER_AUDIT.json`, `research/experiments/H25_GOAL_AWARE_ROUTE_CLICK.md` |

## attention

| Mechanism | Status | Decision | Evidence / blocker |
|---|---|---|---|
| object and relational attention | `rejected` | deterministic object/relation evidence retained, learned autonomous override rejected | `research/ARC3_EPISTEMIC_SIGNAL_AUDIT.json` |
| short/long temporal action-effect attention | `advisory_only` | implemented as bounded history lookup and forecasts, not autonomous policy | `src/arc3_epistemic_controller.py` |
| HUD/gameplay dual stream | `implemented` | deterministic HUD-only suppression and guards are active | `src/arc3_runtime_postprocess.py` |
| candidate-set self-attention | `deferred` | upstream candidate rankers had no complete-game signal | `research/experiments/H21_UNIFIED_CANDIDATE_RANKER.md`; blocker: candidate-selection signal |
| global scratch tokens | `deferred` | not added after smaller attention models regressed | `research/experiments/H22_RESIDUAL_2D_CONTROL_POLICY.md`; blocker: no validated base attention policy |
| deterministic scene-conditioned routing | `advisory_only` | route table retained; autonomous modality-routed policy lost four levels | `research/ARC3_MODEL_ROUTED_POLICY_SMOKE.json` |
| learned soft/top-k router | `rejected` | unified learned router did not beat deterministic routing | `research/experiments/H21_UNIFIED_CANDIDATE_RANKER.md` |

## data

| Mechanism | Status | Decision | Evidence / blocker |
|---|---|---|---|
| exact one-step control counterfactuals | `implemented` | 2,259 real labels, zero probe errors | `datasets/arc3_public_counterfactual_v1/manifest.json` |
| exact one-step click counterfactuals | `implemented` | 4,269 real labels, zero probe errors | `datasets/arc3_public_click_counterfactual_v1/manifest.json` |
| route-next equivalence labels | `rejected` | fixed split reversed and complete policies lost levels | `research/experiments/H25_GOAL_AWARE_ROUTE_CLICK.md` |
| 2-5 step recovery and progress labels | `deferred` | one-step labels exhausted first; no validated outcome model | `research/ARC3_DATA_OPTIMIZATION_TRANSFER_20261025.md`; blocker: larger exact rollout budget and a progress definition for hidden goals |
| episode/factorial intervention labels | `remote_only` | requires approved matched dev runs | `research/DEV_REQUEST_EPISTEMIC.md`; blocker: explicit approval for remote dev |
| provenance, parser reconciliation, and split manifests | `implemented` | both datasets carry hashes, game-disjoint splits, and zero-error audits | `datasets/arc3_public_counterfactual_v1/manifest.json`, `datasets/arc3_public_click_counterfactual_v1/manifest.json` |
| unknown/hard-negative handling | `implemented` | unexecuted alternatives are not treated as negatives; exact executed labels are used | `research/ARC3_DATA_OPTIMIZATION_TRANSFER_20261025.md` |
| near-duplicate compression and sample weights | `implemented` | state groups stay in one split and ranker training uses per-group normalization | `src/audit_arc3_unified_candidate_ranker.py` |
| action-consistent D4 transformation | `rejected` | improved attention relative to no augmentation but still lost repeat-last | `research/experiments/H22_RESIDUAL_2D_CONTROL_POLICY.md` |
| decision-level test-time augmentation | `deferred` | no validated ranker or action-coordinate parity across arbitrary games | `research/ARC3_DATA_OPTIMIZATION_TRANSFER_20261025.md`; blocker: semantic transform parity and positive candidate signal |
| raw/object/delta/HUD/local crop views | `implemented` | episodic inspect/crop/diff and object tokens are available | `src/arc3_episodic_controller.py` |
| small contiguous masked pretraining | `deferred` | small supervised policies failed; no deployable exact checkpoint | `research/ARC3_FINETUNE_PREFLIGHT_20261025.md`; blocker: deployment path and evidence that representation pretraining transfers |
| targeted synthetic game data | `deferred` | no hidden-like source with allowed training rights and verified target distribution | `research/ARC3_RULES_AND_LICENSE_AUDIT_20261024.md`; blocker: trainable source and transferable reward/task construction |
| bounded per-game adaptation prefix | `implemented` | current-game action/effect counts and hierarchical lookup are online | `src/arc3_epistemic_controller.py` |
| expanded object/border/grid click candidates | `rejected` | unranked coverage 91.21% within distance 2, but effect-model top5 fell to 19.23% | `research/experiments/H27_REGION_CLICK_CANDIDATES.md` |

## postprocessing

| Mechanism | Status | Decision | Evidence / blocker |
|---|---|---|---|
| first-action deadline and legal fallback | `implemented` | runtime guard active with status artifact | `src/arc3_runtime_postprocess.py` |
| reversible no-op/HUD same-action latch | `implemented` | one-step advisory refusal with override | `src/arc3_runtime_postprocess.py` |
| persistent state-action transposition table | `advisory_only` | bounded hierarchical evidence tables retained; permanent blacklist rejected | `src/arc3_epistemic_controller.py` |
| BOOTSTRAP/EXPLORE/EXPLOIT/RECOVER/FINALIZE supervisor | `advisory_only` | phase advice cannot stop or reset autonomously | `src/arc3_epistemic_controller.py` |
| prediction-checked batch barrier | `implemented` | hud_only is the selected default; any-barrier lost a later completion | `research/ARC3_QUEUE_BARRIER_POLICY_AUDIT.json` |
| coverage/depth/stopping scheduler | `rejected` | coverage, D-prime, level-1 floor, and Form-D1 were neutral or negative at full horizon | `research/ARC3_COVERAGE_SCHEDULER_AUDIT.json`, `research/ARC3_FORM_SCHEDULER_AUDIT.json` |
| UNDO/RESET arbitration and one-shot retry | `implemented` | one-shot level-1 retry has positive independent-pass proxy; no automatic generic reset | `research/ARC3_LEVEL1_RETRY_AUDIT.md` |
| artifact/fault isolation and sandbox cleanup | `implemented` | atomic status artifacts and subprocess cleanup are installed | `src/arc3_runtime_postprocess.py` |

## routing

| Mechanism | Status | Decision | Evidence / blocker |
|---|---|---|---|
| exact state/action effect lookup | `advisory_only` | 71.29% selected coverage with confidence-aware backoff | `research/ARC3_EPISTEMIC_SIGNAL_AUDIT.json` |
| generalized object/relation table | `advisory_only` | role/object evidence is exposed but cannot autonomously override | `src/arc3_epistemic_controller.py` |
| scene/operator route table | `advisory_only` | deterministic route retained; autonomous route lost four levels | `research/ARC3_MODEL_ROUTED_POLICY_SMOKE.json` |
| object/action/effect inverted indexes | `implemented` | bounded retrieval returns evidence IDs, not replayable actions | `src/arc3_epistemic_controller.py` |
| feature/score/transition caches | `implemented` | bounded in-memory caches and level invalidation are in the episodic controller | `src/arc3_episodic_controller.py` |
| K4 to K-1 hierarchical key backoff | `advisory_only` | lookup accuracy improved, but no autonomous override | `research/ARC3_EPISTEMIC_SIGNAL_AUDIT.json` |
| compiled decision-tree/GBDT router | `rejected` | learned control/click candidate rankers failed game-held-out gates | `research/experiments/H21_UNIFIED_CANDIDATE_RANKER.md` |
| route confidence, support, abstention, invalidation | `implemented` | support/freshness/full-effect distributions are exposed | `src/arc3_epistemic_controller.py` |
| exact public-route state oracle | `deferred` | 985/985 public checkpoints correct, but public games are not hidden leaderboard games | `research/ARC3_PUBLIC_ROUTE_ORACLE_20261025.md`; blocker: development-only data distribution |

## frontier

| Mechanism | Status | Decision | Evidence / blocker |
|---|---|---|---|
| lossless frame/transition store | `implemented` | stable transition evidence IDs and per-game files | `src/arc3_episodic_controller.py` |
| programmatic history search and pixel inspection | `implemented` | bounded read-only sandbox helpers | `src/arc3_episodic_controller.py` |
| evidence-linked persistent playbook | `implemented` | verified claims require real transition IDs | `src/arc3_episodic_controller.py` |
| prediction-checked action queues | `implemented` | first mismatch/HUD/transition/terminal stops the queue | `src/arc3_prediction_gate.py` |
| goal hypotheses and functional roles | `advisory_only` | evidence-linked advice only | `src/arc3_epistemic_controller.py` |
| executable world model with exact replay gate | `implemented` | planning is allowed only after exact observed-history replay | `src/arc3_epistemic_controller.py` |
| observed-state frontier graph fallback | `rejected` | standalone fallback lost four net levels on both evaluation panels | `research/CANDIDATE_PROMOTION_DECISIONS.json` |
| persistent REPL and context recovery | `implemented` | frozen base persistence plus evidence/playbook handoff | `src/arc3_episodic_controller.py` |
| deterministic lean matched arm | `remote_only` | all static and switch-matrix gates pass; hidden effect requires approved dev | `kaggle_kernels/epistemic_factorial/deterministic_lean/candidate_manifest.json`, `research/ARC3_EPISTEMIC_FACTORIAL_INTEGRATION.json`; blocker: explicit approval for matched remote dev |

## Decision

All material local mechanisms are implemented, retained as advisory tools, falsified, or explicitly blocked. The unresolved comparison is not another local model: it is the hidden matched dev between `control`, `deterministic_lean`, and `full`.
