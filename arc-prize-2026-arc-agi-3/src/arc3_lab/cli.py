"""Command-line interface for the local ARC-AGI-3 experiment platform."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

from .evidence import EventTimeline, EvidenceError, write_grid_png
from .environment import (
    EnvironmentError,
    link_parametric_edition,
    run_parametric_smoke,
    verify_environment_edition,
)
from .experiments import (
    ExperimentError,
    RunMatrix,
    compare_plan,
    paired_comparison,
    records_from_run_dirs,
    summarize,
    write_comparison,
)
from .gpu_gate import GpuGateError, check_gpu_gate
from .memory import LayeredMemory, MemoryError
from .operator_bench import (
    OperatorBenchError,
    build_operator_manifest,
    default_operator_cases,
    execute_operator_benchmarks,
)
from .panels import DEFAULT_PANELS, PanelError, PanelRegistry
from .preflight import PreflightError, run_preflight
from .predictions import (
    PredictionError,
    Step,
    Transition,
    execute_plan,
    grade_prediction,
    parse_prediction,
)
from .serving_profile import (
    ProfileError,
    compare_serving_profiles,
    profile_serve_log,
    render_comparison_markdown,
    render_profile_markdown,
)


ROOT = Path(__file__).resolve().parents[2]


def _json(value: Any) -> str:
    return json.dumps(value, indent=2, sort_keys=True)


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_json(value) + "\n", encoding="utf-8")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="arc3-lab",
        description="Local ARC-AGI-3 evaluation and experiment platform",
    )
    parser.add_argument(
        "--panel-file",
        type=Path,
        default=DEFAULT_PANELS,
        help="locked panel definition",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    panels = sub.add_parser("panels", help="inspect locked evaluation panels")
    panels.add_argument("--json", action="store_true")

    environment = sub.add_parser(
        "environment",
        help="prepare or verify local environment editions",
    )
    environment_sub = environment.add_subparsers(
        dest="environment_command",
        required=True,
    )
    link = environment_sub.add_parser("link-parametric")
    link.add_argument(
        "--repo",
        type=Path,
        default=ROOT / "external" / "arc-agi-parametric-25",
    )
    link.add_argument("--output", type=Path, required=True)
    link.add_argument("--seed", type=int, default=10000)
    link.add_argument(
        "--python",
        help="interpreter with arc-agi and arcengine installed; defaults to ARC3_PARAMETRIC_PYTHON",
    )

    verify = environment_sub.add_parser("verify-parametric")
    verify.add_argument("--path", type=Path, required=True)

    smoke = environment_sub.add_parser("smoke-parametric")
    smoke.add_argument("--path", type=Path, required=True)
    smoke.add_argument("--output", type=Path, required=True)
    smoke.add_argument("--python", required=True)
    smoke.add_argument("--max-actions", type=int, default=3)
    smoke.add_argument("--seed", type=int, default=0)

    evaluate = sub.add_parser("evaluate", help="evaluate one result report")
    evaluate.add_argument("input", type=Path, help="run directory or evaluation report")
    evaluate.add_argument("--panel", default="public_full")
    evaluate.add_argument("--output", type=Path)

    compare = sub.add_parser(
        "compare",
        help="compare two sets of run directories on a locked panel",
    )
    compare.add_argument("--panel", required=True)
    compare.add_argument(
        "--control",
        action="append",
        type=Path,
        required=True,
        help="repeat for each control pass",
    )
    compare.add_argument(
        "--treatment",
        action="append",
        type=Path,
        required=True,
        help="repeat for each treatment pass",
    )
    compare.add_argument("--mde", type=float, default=1.0)
    compare.add_argument("--minimum-passes", type=int, default=1)
    compare.add_argument("--bootstrap", type=int, default=5000)
    compare.add_argument("--seed", type=int, default=0)
    compare.add_argument("--output-json", type=Path, required=True)
    compare.add_argument("--output-markdown", type=Path)

    preflight = sub.add_parser(
        "preflight",
        help="fail-closed model, environment, server, and artifact checks",
    )
    preflight.add_argument("--panel", default="public_full")
    preflight.add_argument("--model-dir", type=Path)
    preflight.add_argument(
        "--model-sha",
        action="append",
        default=[],
        metavar="FILE=SHA256",
    )
    preflight.add_argument("--environment-dir", type=Path)
    preflight.add_argument("--artifact", type=Path)
    preflight.add_argument("--server-url")
    preflight.add_argument("--event-log", type=Path)
    preflight.add_argument("--output", type=Path)

    profile = sub.add_parser(
        "profile-serving",
        help="summarize an existing SGLang log without using the GPU",
    )
    profile.add_argument("--serve-log", type=Path, required=True)
    profile.add_argument("--benchmark", type=Path)
    profile.add_argument(
        "--request-log-dir",
        type=Path,
        help="directory containing *_p0_requests.jsonl usage logs",
    )
    profile.add_argument(
        "--graph-bs",
        default="1,2,4,7,8,9,10",
        help="comma-separated exact decode CUDA-graph batch sizes",
    )
    profile.add_argument("--output-json", type=Path)
    profile.add_argument("--output-markdown", type=Path)

    gpu_gate = sub.add_parser(
        "gpu-gate",
        help="fail closed unless the local GPU is exclusively idle",
    )
    gpu_gate.add_argument("--max-used-mib", type=int, default=512)

    compare_serving = sub.add_parser(
        "compare-serving",
        help="compare two offline serving-profile JSON reports",
    )
    compare_serving.add_argument("--control", type=Path, required=True)
    compare_serving.add_argument("--treatment", type=Path, required=True)
    compare_serving.add_argument(
        "--workload-tolerance",
        type=float,
        default=0.02,
    )
    compare_serving.add_argument("--output-json", type=Path, required=True)
    compare_serving.add_argument("--output-markdown", type=Path)

    operator_bench = sub.add_parser(
        "operator-bench",
        help="dry-run or execute guarded SGLang operator microbenchmarks",
    )
    operator_bench.add_argument("--repo", type=Path, required=True)
    operator_bench.add_argument(
        "--python",
        default=sys.executable,
        help="interpreter from the pinned SGLang environment",
    )
    operator_bench.add_argument("--output-dir", type=Path, required=True)
    operator_bench.add_argument(
        "--case",
        action="append",
        default=[],
        help="case id to run; repeat for multiple cases; default: all",
    )
    operator_bench.add_argument(
        "--execute",
        action="store_true",
        help="run the GPU gate and benchmark processes; default is dry-run",
    )

    plan = sub.add_parser("plan", help="manage repeated-pass experiment plans")
    plan_sub = plan.add_subparsers(dest="plan_command", required=True)
    init = plan_sub.add_parser("init")
    init.add_argument("--id", required=True)
    init.add_argument("--panel", required=True)
    init.add_argument("--passes", type=int, required=True)
    init.add_argument(
        "--variant",
        action="append",
        default=None,
        help="variant name to pre-create; default: control and treatment",
    )
    init.add_argument(
        "--seed",
        action="append",
        type=int,
        default=None,
        help="repeat per pass; default: 0..passes-1",
    )
    init.add_argument("--output", type=Path, required=True)

    record = plan_sub.add_parser("record")
    record.add_argument("--plan", type=Path, required=True)
    record.add_argument("--variant", required=True)
    record.add_argument("--pass-id", required=True)
    record.add_argument("--run-dir", type=Path, required=True)

    status = plan_sub.add_parser("status")
    status.add_argument("--plan", type=Path, required=True)

    plan_compare = plan_sub.add_parser("compare")
    plan_compare.add_argument("--plan", type=Path, required=True)
    plan_compare.add_argument("--control", required=True)
    plan_compare.add_argument("--treatment", required=True)
    plan_compare.add_argument("--mde", type=float, default=1.0)
    plan_compare.add_argument("--minimum-passes", type=int)
    plan_compare.add_argument("--bootstrap", type=int, default=5000)
    plan_compare.add_argument("--seed", type=int, default=0)
    plan_compare.add_argument("--output-json", type=Path, required=True)
    plan_compare.add_argument("--output-markdown", type=Path)

    evidence = sub.add_parser("evidence", help="query historical frames")
    evidence_sub = evidence.add_subparsers(
        dest="evidence_command",
        required=True,
    )
    list_events = evidence_sub.add_parser("list")
    list_events.add_argument("--events", type=Path, required=True)
    list_events.add_argument("--level", type=int)
    list_events.add_argument("--action")
    group = list_events.add_mutually_exclusive_group()
    group.add_argument("--changed", action="store_true")
    group.add_argument("--unchanged", action="store_true")
    list_events.add_argument("--limit", type=int, default=100)

    inspect = evidence_sub.add_parser("inspect")
    inspect.add_argument("--events", type=Path, required=True)
    inspect.add_argument("--event", required=True)
    inspect.add_argument(
        "--bbox",
        help="x0:x1,y0:y1; coordinates are half-open and x=column",
    )
    inspect.add_argument("--scale", type=int, default=8)
    inspect.add_argument("--animated", action="store_true")
    inspect.add_argument("--output-dir", type=Path)

    pixels = evidence_sub.add_parser("pixels")
    pixels.add_argument("--events", type=Path, required=True)
    pixels.add_argument("--event", required=True)
    pixels.add_argument("--bbox", help="x0:x1,y0:y1")

    grade = evidence_sub.add_parser("grade")
    grade.add_argument("--events", type=Path, required=True)
    grade.add_argument("--event", required=True)
    grade.add_argument("--prediction", required=True)

    memory = sub.add_parser("memory", help="manage layered experiment memory")
    memory_sub = memory.add_subparsers(dest="memory_command", required=True)
    mem_init = memory_sub.add_parser("init")
    mem_init.add_argument("--game", required=True)
    mem_init.add_argument("--level", type=int, default=1)
    mem_init.add_argument("--output", type=Path, required=True)

    add_fact = memory_sub.add_parser("add-fact")
    add_fact.add_argument("--memory", type=Path, required=True)
    add_fact.add_argument("--id", required=True)
    add_fact.add_argument("--text", required=True)
    add_fact.add_argument("--scope", choices=("game", "level"), required=True)
    add_fact.add_argument("--verified", action="store_true")
    add_fact.add_argument("--evidence", action="append", default=[])

    add_hypothesis = memory_sub.add_parser("add-hypothesis")
    add_hypothesis.add_argument("--memory", type=Path, required=True)
    add_hypothesis.add_argument("--id", required=True)
    add_hypothesis.add_argument("--text", required=True)
    add_hypothesis.add_argument(
        "--prediction",
        action="append",
        default=[],
        metavar="ACTION=EXPECTED",
    )

    record_fact = memory_sub.add_parser("record-fact")
    record_fact.add_argument("--memory", type=Path, required=True)
    record_fact.add_argument("--id", required=True)
    record_fact.add_argument("--evidence", required=True)
    fact_group = record_fact.add_mutually_exclusive_group(required=True)
    fact_group.add_argument("--support", action="store_true")
    fact_group.add_argument("--refute", action="store_true")

    record_hypothesis = memory_sub.add_parser("record-hypothesis")
    record_hypothesis.add_argument("--memory", type=Path, required=True)
    record_hypothesis.add_argument("--id", required=True)
    record_hypothesis.add_argument("--evidence", required=True)
    hypothesis_group = record_hypothesis.add_mutually_exclusive_group(required=True)
    hypothesis_group.add_argument("--support", action="store_true")
    hypothesis_group.add_argument("--refute", action="store_true")

    set_plan = memory_sub.add_parser("set-plan")
    set_plan.add_argument("--memory", type=Path, required=True)
    set_plan.add_argument("--step", action="append", default=[])

    rank = memory_sub.add_parser("rank-probes")
    rank.add_argument("--memory", type=Path, required=True)
    rank.add_argument("--action", action="append", default=[])
    rank.add_argument("--all", action="store_true", help="include refuted hypotheses")

    level_change = memory_sub.add_parser("level-change")
    level_change.add_argument("--memory", type=Path, required=True)
    level_change.add_argument("--level", type=int, required=True)

    render_memory = memory_sub.add_parser("render")
    render_memory.add_argument("--memory", type=Path, required=True)
    render_memory.add_argument("--output", type=Path, required=True)

    check = sub.add_parser(
        "check-prediction",
        help="grade a JSON transition fixture",
    )
    check.add_argument("fixture", type=Path)

    return parser


def _bbox(text: str | None) -> tuple[int, int, int, int] | None:
    if text is None:
        return None
    try:
        x_part, y_part = text.split(",", 1)
        x0, x1 = x_part.split(":", 1)
        y0, y1 = y_part.split(":", 1)
        return int(x0), int(x1), int(y0), int(y1)
    except (TypeError, ValueError) as exc:
        raise EvidenceError("bbox must be x0:x1,y0:y1") from exc


def _run(args: argparse.Namespace) -> int:
    registry = PanelRegistry.load(args.panel_file)
    if args.command == "panels":
        payload = registry.as_dict()
        if args.json:
            print(_json(payload))
        else:
            for name in registry.names:
                panel = registry.get(name)
                print(
                    f"{name:16s} games={len(panel.games):2d} "
                    f"training_allowed={panel.training_allowed} {panel.role}"
                )
        return 0

    if args.command == "preflight":
        expected_sha = {}
        for item in args.model_sha:
            if "=" not in item:
                raise PreflightError("--model-sha must be FILE=SHA256")
            name, digest = item.split("=", 1)
            expected_sha[name] = digest.lower()
        result = run_preflight(
            model_dir=args.model_dir,
            expected_model_sha256=expected_sha,
            environment_dir=args.environment_dir,
            panel=registry.get(args.panel),
            artifact_path=args.artifact,
            server_url=args.server_url,
            event_log=args.event_log,
        )
        if args.output:
            _write_json(args.output, result)
        print(_json(result))
        return 0 if result["ok"] else 1

    if args.command == "profile-serving":
        try:
            graph_bs = [
                int(item)
                for item in args.graph_bs.split(",")
                if item.strip()
            ]
        except ValueError as exc:
            raise ProfileError(
                "--graph-bs must be comma-separated integers"
            ) from exc
        report = profile_serve_log(
            args.serve_log,
            benchmark=args.benchmark,
            request_logs=(
                sorted(
                    args.request_log_dir.glob("*_p0_requests.jsonl")
                )
                if args.request_log_dir
                else ()
            ),
            configured_graph_bs=graph_bs,
        )
        if args.output_json:
            _write_json(args.output_json, report)
        if args.output_markdown:
            args.output_markdown.parent.mkdir(parents=True, exist_ok=True)
            args.output_markdown.write_text(
                render_profile_markdown(report),
                encoding="utf-8",
            )
        print(_json(report))
        return 0

    if args.command == "gpu-gate":
        report = check_gpu_gate(max_used_mib=args.max_used_mib)
        print(_json(report))
        return 0 if report["ok"] else 1

    if args.command == "compare-serving":
        try:
            control = json.loads(
                args.control.read_text(encoding="utf-8")
            )
            treatment = json.loads(
                args.treatment.read_text(encoding="utf-8")
            )
        except (OSError, json.JSONDecodeError) as exc:
            raise ProfileError("cannot read serving profile JSON") from exc
        report = compare_serving_profiles(
            control,
            treatment,
            workload_tolerance=args.workload_tolerance,
        )
        _write_json(args.output_json, report)
        if args.output_markdown:
            args.output_markdown.parent.mkdir(
                parents=True,
                exist_ok=True,
            )
            args.output_markdown.write_text(
                render_comparison_markdown(report),
                encoding="utf-8",
            )
        print(_json(report))
        return 0

    if args.command == "operator-bench":
        cases = default_operator_cases()
        if args.case:
            known = {case.case_id for case in cases}
            unknown = set(args.case) - known
            if unknown:
                raise OperatorBenchError(
                    "unknown operator cases: "
                    + ", ".join(sorted(unknown))
                )
            selected = set(args.case)
            cases = [
                case for case in cases if case.case_id in selected
            ]
        if args.execute:
            report = execute_operator_benchmarks(
                args.repo,
                args.output_dir,
                python_executable=args.python,
                cases=cases,
            )
        else:
            report = build_operator_manifest(
                args.repo,
                python_executable=args.python,
                cases=cases,
            )
            _write_json(
                args.output_dir / "benchmark_manifest.json",
                report,
            )
        print(_json(report))
        return 0

    if args.command == "environment":
        parametric = registry.get("parametric_25")
        recommended_seeds = parametric.metadata.get("recommended_seeds") or []
        expected_seed = (
            int(recommended_seeds[0]) if recommended_seeds else None
        )
        if args.environment_command == "link-parametric":
            manifest = link_parametric_edition(
                args.repo,
                args.output,
                seed=args.seed,
                python_executable=args.python,
            )
            print(_json(manifest))
            return 0
        if args.environment_command == "verify-parametric":
            print(
                _json(
                    verify_environment_edition(
                        args.path,
                        expected_games=parametric.games,
                        expected_commit=parametric.metadata.get("source_commit"),
                        expected_seed=expected_seed,
                    )
                )
            )
            return 0
        if args.environment_command == "smoke-parametric":
            verify_environment_edition(
                args.path,
                expected_games=parametric.games,
                expected_commit=parametric.metadata.get("source_commit"),
                expected_seed=expected_seed,
            )
            print(
                _json(
                    run_parametric_smoke(
                        args.path,
                        args.output,
                        python_executable=args.python,
                        max_actions=args.max_actions,
                        seed=args.seed,
                    )
                )
            )
            return 0

    if args.command == "evaluate":
        from .experiments import (
            records_from_evaluation_report,
            records_from_run_dir,
            records_from_scorecard,
        )

        if args.input.is_dir():
            records = records_from_run_dir(args.input)
        else:
            payload = json.loads(args.input.read_text(encoding="utf-8"))
            records = (
                records_from_scorecard(args.input)
                if "environments" in payload
                else records_from_evaluation_report(args.input)
            )
        result = summarize(records, registry.get(args.panel))
        if args.output:
            _write_json(args.output, result)
        print(_json(result))
        return 0

    if args.command == "compare":
        control_records = records_from_run_dirs(args.control)
        treatment_records = records_from_run_dirs(args.treatment)
        report = paired_comparison(
            control_records,
            treatment_records,
            registry.get(args.panel),
            mde=args.mde,
            minimum_passes=args.minimum_passes,
            bootstrap_iterations=args.bootstrap,
            seed=args.seed,
        )
        write_comparison(
            report,
            args.output_json,
            output_markdown=args.output_markdown,
        )
        print(_json(report))
        return 0

    if args.command == "plan":
        if args.plan_command == "init":
            registry.get(args.panel)
            if args.output.exists():
                raise ExperimentError(f"plan already exists: {args.output}")
            variants = args.variant or ["control", "treatment"]
            matrix = RunMatrix(
                args.id,
                args.panel,
                args.passes,
                variants={name: {} for name in variants},
                seeds=args.seed,
            )
            matrix.save(args.output)
            print(_json(matrix.status()))
            return 0
        matrix = RunMatrix.load(args.plan)
        if args.plan_command == "record":
            matrix.record(args.variant, args.pass_id, args.run_dir)
            matrix.save(args.plan)
            print(_json(matrix.status()))
            return 0
        if args.plan_command == "status":
            print(_json(matrix.status()))
            return 0
        if args.plan_command == "compare":
            report = compare_plan(
                matrix,
                registry,
                control=args.control,
                treatment=args.treatment,
                mde=args.mde,
                minimum_passes=args.minimum_passes,
                bootstrap_iterations=args.bootstrap,
                seed=args.seed,
            )
            write_comparison(
                report,
                args.output_json,
                output_markdown=args.output_markdown,
            )
            print(_json(report))
            return 0

    if args.command == "evidence":
        timeline = EventTimeline.from_path(args.events)
        if args.evidence_command == "list":
            changed = True if args.changed else False if args.unchanged else None
            print(
                _json(
                    timeline.search(
                        level=args.level,
                        action=args.action,
                        changed=changed,
                        limit=args.limit,
                    )
                )
            )
            return 0
        if args.evidence_command == "inspect":
            result = timeline.inspect(
                args.event,
                bbox=_bbox(args.bbox),
                scale=args.scale,
                animated=args.animated,
            )
            if args.output_dir:
                args.output_dir.mkdir(parents=True, exist_ok=True)
                for index, item in enumerate(result["grids"]):
                    write_grid_png(
                        np.asarray(item),
                        args.output_dir / f"event-{result['event']}-frame-{index}.png",
                        scale=args.scale,
                    )
                result.pop("images", None)
            print(_json(result))
            return 0
        if args.evidence_command == "pixels":
            print(
                _json(
                    timeline.read_pixels(
                        args.event,
                        bbox=_bbox(args.bbox),
                    )
                )
            )
            return 0
        if args.evidence_command == "grade":
            claims = parse_prediction(args.prediction)
            transition = timeline.as_transition(args.event)
            grades = grade_prediction(claims, transition)
            print(
                _json(
                    {
                        "event": transition.metadata.get("id")
                        or transition.metadata.get("action_num"),
                        "action": transition.action,
                        "ok": all(item.ok for item in grades),
                        "grades": [
                            {
                                "text": item.claim.text,
                                "ok": item.ok,
                                "actual": item.actual,
                            }
                            for item in grades
                        ],
                    }
                )
            )
            return 0

    if args.command == "memory":
        if args.memory_command == "init":
            if args.output.exists():
                raise MemoryError(f"memory already exists: {args.output}")
            memory = LayeredMemory(args.game, current_level=args.level)
            memory.save(args.output)
            print(memory.render_markdown(), end="")
            return 0
        memory = LayeredMemory.load(args.memory)
        if args.memory_command == "add-fact":
            if args.verified:
                memory.add_verified_fact(
                    args.id,
                    args.text,
                    scope=args.scope,
                    evidence=args.evidence,
                )
            else:
                memory.add_assumed_fact(args.id, args.text, scope=args.scope)
            memory.save(args.memory)
            print(memory.render_markdown(), end="")
            return 0
        if args.memory_command == "add-hypothesis":
            predictions = {}
            for item in args.prediction:
                if "=" not in item:
                    raise MemoryError("--prediction must be ACTION=EXPECTED")
                action, expected = item.split("=", 1)
                predictions[action.strip()] = expected.strip()
            memory.add_hypothesis(args.id, args.text, predictions=predictions)
            memory.save(args.memory)
            print(memory.render_markdown(), end="")
            return 0
        if args.memory_command == "record-fact":
            memory.record_fact_evidence(
                args.id,
                args.evidence,
                supports=args.support,
            )
            memory.save(args.memory)
            print(memory.render_markdown(), end="")
            return 0
        if args.memory_command == "record-hypothesis":
            memory.record_hypothesis_evidence(
                args.id,
                args.evidence,
                supports=args.support,
            )
            memory.save(args.memory)
            print(memory.render_markdown(), end="")
            return 0
        if args.memory_command == "set-plan":
            memory.set_plan(args.step)
            memory.save(args.memory)
            print(memory.render_markdown(), end="")
            return 0
        if args.memory_command == "rank-probes":
            print(
                _json(
                    memory.rank_probes(
                        args.action or None,
                        unresolved_only=not args.all,
                    )
                )
            )
            return 0
        if args.memory_command == "level-change":
            memory.on_level_change(args.level)
            memory.save(args.memory)
            print(memory.render_markdown(), end="")
            return 0
        if args.memory_command == "render":
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(memory.render_markdown(), encoding="utf-8")
            print(args.output)
            return 0

    if args.command == "check-prediction":
        payload = json.loads(args.fixture.read_text(encoding="utf-8"))
        steps = [
            Step(
                action=str(item["action"]),
                prediction=str(item["prediction"]),
                because=str(item.get("because") or ""),
            )
            for item in payload["steps"]
        ]
        outcomes = iter(payload["outcomes"])

        def execute(action: str) -> Transition:
            item = next(outcomes)
            if str(item.get("action", action)) != action:
                raise PredictionError(
                    f"fixture expected {item.get('action')!r}, got {action!r}"
                )
            return Transition(
                action=action,
                before=np.asarray(item["before"]),
                after=np.asarray(item["after"]),
                level_before=int(item.get("level_before") or 1),
                level_after=int(item.get("level_after") or 1),
                state_before=str(item.get("state_before") or "PLAYING"),
                state_after=str(item.get("state_after") or "PLAYING"),
            )

        result = execute_plan(steps, execute)
        print(_json(result.to_dict()))
        return 0 if result.ok else 1

    raise ExperimentError(f"unhandled command: {args.command}")


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        return _run(args)
    except (
        EvidenceError,
        EnvironmentError,
        ExperimentError,
        GpuGateError,
        MemoryError,
        OperatorBenchError,
        PanelError,
        PreflightError,
        PredictionError,
        ProfileError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
