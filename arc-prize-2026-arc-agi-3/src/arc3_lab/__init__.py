"""Local experiment platform for ARC-AGI-3.

The package is deliberately model-agnostic. It validates action predictions,
indexes visual evidence, manages explicit hypotheses, compares locked panels,
and tracks repeated runs without contacting Kaggle.
"""

from .predictions import (
    Claim,
    ClaimResult,
    PlanResult,
    PredictionError,
    Step,
    StepResult,
    Transition,
    execute_plan,
    grade_prediction,
    parse_prediction,
)
from .evidence import EventTimeline, EvidenceError
from .gpu_gate import GpuGateError, check_gpu_gate
from .environment import (
    EnvironmentError,
    link_parametric_edition,
    run_parametric_smoke,
    verify_environment_edition,
)
from .experiments import (
    ExperimentError,
    RunMatrix,
    RunRecord,
    paired_comparison,
    summarize,
)
from .memory import Fact, Hypothesis, LayeredMemory, MemoryError
from .operator_bench import (
    OperatorBenchError,
    build_operator_manifest,
    execute_operator_benchmarks,
    parse_gdn_replayssm_output,
)
from .panels import Panel, PanelError, PanelRegistry
from .preflight import PreflightError, run_preflight
from .session import ExperimentSession, SessionError
from .serving_profile import (
    ProfileError,
    compare_serving_profiles,
    profile_serve_log,
    render_comparison_markdown,
    render_profile_markdown,
    summarize_benchmark,
    summarize_request_logs,
)

__all__ = [
    "Claim",
    "ClaimResult",
    "PlanResult",
    "PredictionError",
    "Step",
    "StepResult",
    "Transition",
    "execute_plan",
    "grade_prediction",
    "parse_prediction",
    "EventTimeline",
    "EvidenceError",
    "GpuGateError",
    "check_gpu_gate",
    "EnvironmentError",
    "link_parametric_edition",
    "run_parametric_smoke",
    "verify_environment_edition",
    "ExperimentError",
    "RunMatrix",
    "RunRecord",
    "paired_comparison",
    "summarize",
    "Fact",
    "Hypothesis",
    "LayeredMemory",
    "MemoryError",
    "OperatorBenchError",
    "build_operator_manifest",
    "execute_operator_benchmarks",
    "parse_gdn_replayssm_output",
    "Panel",
    "PanelError",
    "PanelRegistry",
    "PreflightError",
    "run_preflight",
    "ExperimentSession",
    "SessionError",
    "ProfileError",
    "compare_serving_profiles",
    "profile_serve_log",
    "render_comparison_markdown",
    "render_profile_markdown",
    "summarize_benchmark",
    "summarize_request_logs",
]
