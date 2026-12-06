"""Three-pass structural, runtime, and deployment audit for the ARC3 candidate."""

from __future__ import annotations

import ast
import importlib.util
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any
from unittest.mock import patch

import nbformat

from src.arc3_public_trick_portfolio import PUBLIC_TRICKS
from src.build_arc3_adaptive_public_portfolio_candidate import VARIANTS
from src.build_arc3_composite_candidate import (
    embedded_file_source,
    sha256,
    source,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_ADAPTIVE_THREE_PASS_SCAN_20261029.json"
DEFAULT_MARKDOWN = ROOT / "research" / "ARC3_ADAPTIVE_THREE_PASS_SCAN_20261029.md"
SECRET_PATTERNS = (
    re.compile(r"KGAT_[A-Za-z0-9_-]{20,}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
)
EXPECTED_COMPETITION = "arc-prize-2026-arc-agi-3"
EXPECTED_MODELS = {
    "dfranzen/intel-qwen3.8-flash-next-w4a16-autoround/Transformers/default/1",
    "dfranzen/albucino-qwen3-8-flash-next-drafter/Transformers/default/1",
}
BASE_RUNTIME_ENVIRON = {
    "ARC3_REASONING_HISTORY_KEY": "reasoning_content",
    "LOCAL_ANALYZER_TEMPERATURE": "0.7",
    "ARC3_CONTEXT_DRAIN_TOKENS": "59392",
    "ARC3_HISTORY_ASSISTANT_TURNS": "150",
    "ARC3_HISTORY_TURN_DRAIN": "30",
    "ARC3_HISTORY_DRAIN_COALESCE": "1",
    "LOCAL_ANALYZER_TOOL_OUTPUT_TOKENS": "3072",
    "ARC3_MIDDLE_TRUNCATION": "1",
    "ARC3_ACTION_ECHO": "1",
    "ARC3_EXPLAIN_GAMEPLAY_CHANGED": "1",
    "ARC3_NEW_CHANGED_PROMPTS": "1",
    "ARC3_LEVEL_TRANSFER_GUIDANCE": "1",
    "ARC3_ACTION_INFO": "1",
    "ARC3_DEDUPE_MULTICALL_LINE": "1",
    "ARC3_FRAME_DIFF_HINT": "1",
    "MULTIMODAL_CONTEXT": "current_grid",
    "MULTIMODAL_UPSCALE": "10",
    "ARC3_DIFF_IMAGE": "1",
    "ARC3_GAMEOVER_DIFF_IMAGE": "1",
    "ARC3_ANIMATION": "1",
    "ARC3_GUARDS_FROM_LEVEL": "2",
    "ARC3_BATCH_NOOP_BLOCK": "1",
    "ARC3_STALE_STATE_BLOCK": "1",
    "ARC3_MEMORY_SECTIONS": "off",
    "ARC3_PERSISTENT_FUNCTIONS": "1",
    "ARC3_PERSISTENT_FUNCTIONS_SCOPE": "game",
    "ARC3_PERSISTENT_FUNCTIONS_IMPORTS": "1",
    "EXPOSE_UNDO": "on",
    "ARC3_MAX_ACTIVE_STREAMS": "10",
    "ARC3_PRIORITY_REFRESH_QUEUE": "1",
    "ARC3_PRIORITY_PACE": "0",
    "ARC3_PRIORITY_TAIL_FADE": "1",
    "ARC3_PRIORITY_TAIL_FADE_FRACTION": "0.2",
    "ARC3_PRIORITY_TAIL_LOOKUP": "remaining",
    "ARC3_PRIORITY_SCORE_NORMALIZATION": "1",
    "ARC3_WARMUP_ACTION_GAMES": "1",
    "ARC3_KEEPALIVE_SECONDS": "540",
    "ARC3_WARMUP_RESET_ATTEMPTS": "3",
    "ARC3_CALIBRATE_TEXT_TOKENS": "1",
    "ARC3_IMAGE_TOKEN_ESTIMATE": "1",
}


def _load_module(path: Path, name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _load_variant(profile: str) -> tuple[Path, dict[str, Any], list[str]]:
    variant = VARIANTS[profile]
    directory = Path(variant["output"])
    metadata_path = directory / "kernel-metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    notebook_path = directory / metadata["code_file"]
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    return (
        directory,
        notebook,
        [source(cell) for cell in notebook["cells"]],
    )


def _embedded_targets(sources: list[str]) -> dict[str, list[str]]:
    targets: dict[str, list[str]] = {}
    for text in sources:
        for match in re.finditer(
            r"^%%writefile\s+(\S+)\n",
            text,
            re.MULTILINE,
        ):
            targets.setdefault(match.group(1), []).append(text)
        for match in re.finditer(
            r"^# ARC3_EMBEDDED_FILE_V1\s+(\S+)\n",
            text,
            re.MULTILINE,
        ):
            targets.setdefault(match.group(1), []).append(text)
    return targets


def _compile_error(source_text: str) -> str | None:
    try:
        compile(
            source_text,
            "<notebook-cell>",
            "exec",
            flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT,
        )
    except SyntaxError as exc:
        return str(exc)
    return None


def pass_structure() -> dict[str, Any]:
    checks: dict[str, bool] = {}
    failures: list[str] = []
    details: dict[str, Any] = {}
    source_sets: dict[str, list[str]] = {}
    for profile in ("adaptive", "adaptive_floor", "v3"):
        directory, notebook, sources = _load_variant(profile)
        source_sets[profile] = sources
        metadata = json.loads(
            (directory / "kernel-metadata.json").read_text(encoding="utf-8")
        )
        manifest = json.loads(
            (directory / "candidate_manifest.json").read_text(encoding="utf-8")
        )
        notebook_path = directory / metadata["code_file"]
        try:
            nbformat.validate(nbformat.from_dict(notebook))
            nb_valid = True
        except Exception:
            nb_valid = False
        embedded_targets = _embedded_targets(sources)
        duplicate_targets = sorted(
            target
            for target, entries in embedded_targets.items()
            if len(entries) != 1
        )
        compile_errors = []
        for target in sorted(embedded_targets):
            content = ""
            if target.endswith(".py"):
                if any(
                    text.startswith(f"# ARC3_EMBEDDED_FILE_V1 {target}\n")
                    for text in sources
                ):
                    content, count = embedded_file_source(notebook, target)
                    if count != 1:
                        compile_errors.append(f"{target}: payload_count={count}")
                        continue
                else:
                    match = next(
                        (
                            re.match(
                                rf"^%%writefile\s+{re.escape(target)}\n(.*)$",
                                text,
                                re.DOTALL,
                            )
                            for text in sources
                            if re.match(
                                rf"^%%writefile\s+{re.escape(target)}\n",
                                text,
                            )
                        ),
                        None,
                    )
                    content = match.group(1) if match else ""
                error = _compile_error(content)
                if error:
                    compile_errors.append(f"{target}: {error}")
        cell_compile_errors = []
        for index, (cell, text) in enumerate(zip(notebook["cells"], sources)):
            if cell.get("cell_type") != "code":
                continue
            if any(
                line.lstrip().startswith(("!", "%"))
                for line in text.splitlines()
                if line.strip()
            ):
                continue
            error = _compile_error(text)
            if error:
                cell_compile_errors.append(f"cell {index}: {error}")
        variant_checks = {
            "nbformat_valid": nb_valid,
            "notebook_hash_matches_manifest": manifest["files"]["notebook"][
                "sha256"
            ]
            == sha256(notebook_path),
            "notebook_under_1mb": notebook_path.stat().st_size < 1_000_000,
            "embedded_targets_unique": not duplicate_targets,
            "embedded_python_compiles": not compile_errors,
            "code_cells_compile": not cell_compile_errors,
            "private": bool(metadata.get("is_private")),
            "offline": not bool(metadata.get("enable_internet")),
        }
        for name, passed in variant_checks.items():
            checks[f"{profile}:{name}"] = passed
            if not passed:
                failures.append(f"{profile}:{name}")
        details[profile] = {
            "cell_count": len(sources),
            "embedded_targets": sorted(embedded_targets),
            "duplicate_targets": duplicate_targets,
            "compile_errors": compile_errors,
            "cell_compile_errors": cell_compile_errors,
            "notebook_bytes": notebook_path.stat().st_size,
        }
    baseline = source_sets["v3"]
    diffs = {}
    for profile in ("adaptive_floor", "adaptive"):
        differing = [
            index
            for index, (left, right) in enumerate(
                zip(baseline, source_sets[profile])
            )
            if left != right
        ]
        disallowed = [
            index
            for index in differing
            if "ARC3_COMPOSITE_PROFILE_STATUS" not in baseline[index]
        ]
        checks[f"{profile}:one_profile_cell_diff"] = (
            len(differing) == 1 and not disallowed
        )
        if len(differing) != 1 or disallowed:
            failures.append(f"{profile}:one_profile_cell_diff")
        diffs[profile] = {
            "differing_cells": differing,
            "disallowed_cells": disallowed,
        }
    return {
        "status": "PASS" if not failures else "FAIL",
        "checks": checks,
        "failures": failures,
        "details": details,
        "variant_cell_diffs": diffs,
    }


def _execute_profile(
    profile_source: str,
    *,
    profile: str,
    root: Path,
) -> dict[str, Any]:
    status_path = root / f"{profile}_profile.json"
    executable = profile_source.replace(
        '"/kaggle/working/composite_profile_status.json"',
        repr(str(status_path)),
    )
    with patch.dict(
        os.environ,
        {
            "ARC3_COMPOSITE_PROFILE": profile,
            "LOCAL_ANALYZER_CONTEXT_WINDOW": "131072",
            "LOCAL_ANALYZER_MAX_OUTPUT": "12288",
        },
        clear=True,
    ):
        exec(executable, {"__name__": f"__profile_{profile}__"})
        return json.loads(status_path.read_text(encoding="utf-8"))


def pass_runtime() -> dict[str, Any]:
    checks: dict[str, bool] = {}
    failures: list[str] = []
    directory, notebook, sources = _load_variant("adaptive")
    profile_source = next(
        text for text in sources if "ARC3_COMPOSITE_PROFILE_STATUS" in text
    )
    adaptive_source, adaptive_count = embedded_file_source(
        notebook,
        "/kaggle/arc3_adaptive_context_budget.py",
    )
    portfolio_source, portfolio_count = embedded_file_source(
        notebook,
        "/kaggle/arc3_public_trick_portfolio.py",
    )
    checks["adaptive_payload_once"] = adaptive_count == 1
    checks["portfolio_payload_once"] = portfolio_count == 1
    if not checks["adaptive_payload_once"]:
        failures.append("adaptive_payload_once")
    if not checks["portfolio_payload_once"]:
        failures.append("portfolio_payload_once")

    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        adaptive_path = root / "adaptive.py"
        portfolio_path = root / "portfolio.py"
        adaptive_path.write_text(adaptive_source, encoding="utf-8")
        portfolio_path.write_text(portfolio_source, encoding="utf-8")
        adaptive_module = _load_module(
            adaptive_path,
            "arc3_three_pass_adaptive",
        )
        portfolio_module = _load_module(
            portfolio_path,
            "arc3_three_pass_portfolio",
        )
        profile_results = {
            profile: _execute_profile(
                profile_source,
                profile=profile,
                root=root,
            )
            for profile in ("v3", "adaptive_floor", "adaptive")
        }
        checks["v3_disables_adaptive"] = (
            profile_results["v3"]["settings"][
                "ARC3_ADAPTIVE_CONTEXT_BUDGET"
            ]
            == "0"
        )
        checks["floor_and_adaptive_enable_context"] = all(
            profile_results[name]["settings"][
                "ARC3_ADAPTIVE_CONTEXT_BUDGET"
            ]
            == "1"
            for name in ("adaptive_floor", "adaptive")
        )
        checks["adaptive_enables_noop_guard"] = (
            profile_results["adaptive"]["settings"][
                "ARC3_NOOP_REPEAT_GUARD"
            ]
            == "1"
        )
        checks["adaptive_disables_prediction_gate"] = (
            profile_results["adaptive"]["settings"][
                "ARC3_PREDICTION_GATE"
            ]
            == "0"
        )
        with patch.dict(
            os.environ,
            {
                **BASE_RUNTIME_ENVIRON,
                **profile_results["adaptive"]["settings"],
                "LOCAL_ANALYZER_CONTEXT_WINDOW": "131072",
                "LOCAL_ANALYZER_MAX_OUTPUT": "12288",
            },
            clear=True,
        ):
            portfolio_status = portfolio_module.build_status(
                profile="adaptive",
                environ=dict(os.environ),
            )
            config = adaptive_module.AdaptiveContextConfig.from_env(
                environ=dict(os.environ),
                base_budget_tokens=118_272,
            )
        modes = {
            item["id"]: item["mode"]
            for item in portfolio_status["tricks"]
        }
        checks["registry_complete"] = len(modes) == len(PUBLIC_TRICKS) >= 30
        checks["high_risk_prediction_not_on"] = modes[
            "prediction_gate"
        ] in {"off", "shadow"}
        checks["replay_not_active"] = (
            modes["winner_path_replay"] == "ported_not_active"
        )
        checks["multi_pass_off"] = modes["multi_pass_ensemble"] == "off"

        tool_agent_module = SimpleNamespace(
            _context_drain_tokens=lambda: 58_368,
        )

        class FakeToolAgent:
            def __init__(self) -> None:
                self._context_budget_tokens = 118_272
                self._session_runtime_dir = None
                self._session_generated_tokens = 0
                self._last_step_summary = None
                self._diag_name = "three-pass"

            def _ensure_session(self, state_path: Path) -> None:
                self._session_runtime_dir = state_path.parent

            def _estimate_request_input_tokens(self, messages, *, tools=None):
                return 100_000

            def _trim_messages_for_context(self, messages, **kwargs):
                self.seen_drain = tool_agent_module._context_drain_tokens()
                return list(messages)

            def _note_history_evicted(self) -> None:
                self._evicted = True

            def _accumulate_usage_tokens(
                self,
                usage,
                *,
                count_toward_turn=True,
            ) -> None:
                self._session_generated_tokens += int(
                    usage.get("completion_tokens", 0)
                )

            def analyze(self, state_path: Path):
                self._last_step_summary = {
                    "level": 1,
                    "end_action_num": 1,
                    "level_transition": False,
                }
                return "ok"

        vision = SimpleNamespace(current_grid_image_upscale=lambda: 10)
        install_status = adaptive_module.install(
            FakeToolAgent,
            vision,
            base_budget_tokens=118_272,
            telemetry_dir=root / "telemetry",
            status_path=root / "adaptive_status.json",
            config=config,
            tool_agent_module=tool_agent_module,
            split_image_tokens=lambda messages: (messages, 17_000),
        )
        agent = FakeToolAgent()
        state_path = root / "game" / "state.json"
        agent.analyze(state_path)
        agent._accumulate_usage_tokens(
            {
                "prompt_tokens": 100_000,
                "cached_tokens": 80_000,
                "completion_tokens": 500,
            }
        )
        messages = [
            {"role": "system", "content": "system"},
            {"role": "user", "content": "state"},
        ]
        agent._trim_messages_for_context(messages)
        agent._trim_messages_for_context(messages)
        checks["packaged_install_succeeds"] = install_status["installed"]
        checks["dynamic_drain_patched"] = install_status[
            "dynamic_drain_patched"
        ]
        checks["drain_is_bounded"] = 24_576 <= agent.seen_drain <= 58_368
        checks["cache_signal_observed"] = (
            agent._arc3_adaptive_budget.cache_hit_ema is not None
        )
        checks["image_downshift_observed"] = (
            agent._arc3_adaptive_budget.image_scale < 10
        )
        checks["telemetry_written"] = any(
            (root / "telemetry").glob("*.jsonl")
        )

    for name, passed in checks.items():
        if not passed:
            failures.append(name)
    return {
        "status": "PASS" if not failures else "FAIL",
        "checks": checks,
        "failures": failures,
        "profile_settings": {
            name: result["settings"]
            for name, result in profile_results.items()
        },
        "registry_modes": modes,
    }


def pass_deployment() -> dict[str, Any]:
    checks: dict[str, bool] = {}
    failures: list[str] = []
    details: dict[str, Any] = {}
    for profile in ("adaptive", "adaptive_floor", "v3"):
        directory, notebook, sources = _load_variant(profile)
        metadata = json.loads(
            (directory / "kernel-metadata.json").read_text(encoding="utf-8")
        )
        manifest = json.loads(
            (directory / "candidate_manifest.json").read_text(encoding="utf-8")
        )
        code_text = "\n".join(
            text
            for cell, text in zip(notebook["cells"], sources)
            if cell.get("cell_type") == "code"
        )
        secret_hits = [
            pattern.pattern
            for pattern in SECRET_PATTERNS
            if pattern.search(code_text)
        ]
        urls = sorted(set(re.findall(r"https?://[^\s'\"<>]+", code_text)))
        variant_checks = {
            "competition_source_exact": metadata.get(
                "competition_sources"
            )
            == [EXPECTED_COMPETITION],
            "model_sources_exact": set(metadata.get("model_sources") or [])
            == EXPECTED_MODELS,
            "rtx_machine": metadata.get("machine_shape")
            == "NvidiaRtxPro6000",
            "byod_digest_pinned": str(metadata.get("docker_image", "")).startswith(
                "gcr.io/kaggle-private-byod/python@sha256:"
            ),
            "internet_disabled": metadata.get("enable_internet") is False,
            "private_kernel": metadata.get("is_private") is True,
            "no_secret_patterns": not secret_hits,
            "no_competition_submit_call": (
                "competitions submit" not in code_text
                and "competition_submit(" not in code_text
            ),
            "remote_authorization_false": all(
                value is False
                for value in manifest["authorization"].values()
            ),
            "no_external_download_commands": not any(
                token in code_text
                for token in ("curl http", "wget http", "pip install http")
            ),
        }
        for name, passed in variant_checks.items():
            checks[f"{profile}:{name}"] = passed
            if not passed:
                failures.append(f"{profile}:{name}")
        details[profile] = {
            "code_urls": urls,
            "secret_pattern_hits": secret_hits,
            "metadata": metadata,
        }
    return {
        "status": "PASS" if not failures else "FAIL",
        "checks": checks,
        "failures": failures,
        "details": details,
        "claim_boundary": (
            "Deployment audit proves static policy compliance only. It does "
            "not replace a Kaggle GPU run or hidden-set score."
        ),
    }


def audit() -> dict[str, Any]:
    passes = {
        "pass_1_structure": pass_structure(),
        "pass_2_runtime": pass_runtime(),
        "pass_3_deployment": pass_deployment(),
    }
    failed_passes = [
        name for name, value in passes.items() if value["status"] != "PASS"
    ]
    return {
        "schema_version": 1,
        "competition": EXPECTED_COMPETITION,
        "base_score": 30.23,
        "passes": passes,
        "failed_passes": failed_passes,
        "ok": not failed_passes,
        "remote_actions_performed": False,
        "claim_boundary": (
            "Three-pass local audit only. No adaptive-profile dev run, "
            "scoring submission, or confirmed score gain exists."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# ARC3 Adaptive Candidate Three-Pass Scan",
        "",
        f"- Result: **{'PASS' if report['ok'] else 'FAIL'}**",
        f"- Base score: `{report['base_score']}`",
        "- Remote actions performed: `false`",
        "",
    ]
    for name, result in report["passes"].items():
        lines.extend(
            [
                f"## {name}",
                "",
                f"- Status: **{result['status']}**",
                f"- Failures: `{result['failures']}`",
                f"- Checks: `{sum(result['checks'].values())}/"
                f"{len(result['checks'])}` passed",
                "",
            ]
        )
    lines.extend(
        [
            "## Claim Boundary",
            "",
            report["claim_boundary"],
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    report = audit()
    DEFAULT_OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    DEFAULT_MARKDOWN.write_text(render_markdown(report), encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
