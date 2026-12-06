"""Summarize expanded summary-prompt evaluation by locked game split."""

from __future__ import annotations

import argparse
import json
import random
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EVAL = (
    ROOT / "research" / "ARC3_SUMMARY_TRANSCRIPT_EXPANDED_EVAL_20261029.json"
)
DEFAULT_CASES = (
    ROOT / "research" / "ARC3_SUMMARY_TRANSCRIPT_EXPANDED_CASES_20261029.json"
)
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_SUMMARY_TRANSCRIPT_EXPANDED_AUDIT_20261029.json"
)
DEFAULT_MARKDOWN = (
    ROOT / "research" / "ARC3_SUMMARY_TRANSCRIPT_EXPANDED_AUDIT_20261029.md"
)
METRICS = (
    "fact_recall",
    "field_coverage_rate",
    "summary_chars",
    "completion_tokens",
)


def _mean(values: Iterable[float]) -> float:
    rows = list(values)
    return sum(rows) / len(rows) if rows else 0.0


def _game_macro(rows: list[dict[str, Any]], metric: str) -> float:
    grouped: dict[str, list[float]] = defaultdict(list)
    for row in rows:
        grouped[str(row["game"])].append(float(row[metric]))
    return _mean(_mean(values) for values in grouped.values())


def _cluster_interval(
    values: list[float],
    *,
    iterations: int = 5_000,
    seed: int = 20261029,
) -> list[float]:
    if not values:
        return [0.0, 0.0]
    rng = random.Random(seed)
    means = []
    for _ in range(iterations):
        sample = [values[rng.randrange(len(values))] for _ in values]
        means.append(sum(sample) / len(sample))
    means.sort()
    return [means[124], means[4_874]]


def _paired_by_game(
    rows: list[dict[str, Any]],
    *,
    left: str,
    right: str,
    metric: str,
) -> list[float]:
    left_rows = {
        str(row["case_id"]): row
        for row in rows
        if row["prompt"] == left
    }
    right_rows = {
        str(row["case_id"]): row
        for row in rows
        if row["prompt"] == right
    }
    if set(left_rows) != set(right_rows):
        raise ValueError(f"{left}/{right} case coverage differs")
    by_game: dict[str, list[float]] = defaultdict(list)
    for case_id, row in left_rows.items():
        other = right_rows[case_id]
        by_game[str(row["game"])].append(
            float(row[metric]) - float(other[metric])
        )
    return [_mean(values) for _, values in sorted(by_game.items())]


def _rows_by_prompt(payload: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for prompt, aggregate in payload.items():
        if not isinstance(aggregate, dict) or "rows" not in aggregate:
            continue
        for row in aggregate["rows"]:
            rows.append({"prompt": prompt, **row})
    return rows


def build_report(
    evaluation: dict[str, Any],
    cases: dict[str, Any],
) -> dict[str, Any]:
    case_split = {
        str(case["id"]): str(case.get("split") or "all")
        for case in cases["cases"]
    }
    rows = _rows_by_prompt(evaluation)
    for row in rows:
        case_id = str(row["case_id"])
        if case_id not in case_split:
            raise ValueError(f"evaluation case missing from split file: {case_id}")
        row["split"] = case_split[case_id]
    prompts = sorted({str(row["prompt"]) for row in rows})
    required = {"compact", "handoff"}
    if not required <= set(prompts):
        raise ValueError("compact and handoff must both be present")
    max_new_tokens = int(evaluation.get("max_new_tokens") or 0)

    splits = {}
    for split in ("tune", "holdout"):
        split_rows = [row for row in rows if row["split"] == split]
        if not split_rows:
            raise ValueError(f"no rows for split {split}")
        prompt_metrics = {}
        for prompt in prompts:
            prompt_rows = [
                row for row in split_rows if row["prompt"] == prompt
            ]
            prompt_metrics[prompt] = {
                metric: _game_macro(prompt_rows, metric)
                for metric in METRICS
            }
            prompt_metrics[prompt]["games"] = len(
                {row["game"] for row in prompt_rows}
            )
            prompt_metrics[prompt]["cap_hit_cases"] = sum(
                int(row["completion_tokens"]) >= max_new_tokens
                for row in prompt_rows
            )
        deltas = {}
        for metric in METRICS:
            values = _paired_by_game(
                split_rows,
                left="handoff",
                right="compact",
                metric=metric,
            )
            deltas[metric] = {
                "game_macro_delta": _mean(values),
                "game_cluster_bootstrap_95": _cluster_interval(values),
                "wins": sum(value > 0 for value in values),
                "ties": sum(value == 0 for value in values),
                "losses": sum(value < 0 for value in values),
                "game_count": len(values),
            }
        splits[split] = {
            "cases": len({row["case_id"] for row in split_rows}),
            "games": len({row["game"] for row in split_rows}),
            "prompt_metrics": prompt_metrics,
            "handoff_minus_compact": deltas,
        }

    holdout = splits["holdout"]["handoff_minus_compact"]
    support = {
        "no_generation_cap_hits": all(
            prompt_metrics["cap_hit_cases"] == 0
            for split in splits.values()
            for prompt_metrics in split["prompt_metrics"].values()
        ),
        "fact_recall_positive_in_tune_and_holdout": all(
            splits[split]["handoff_minus_compact"]["fact_recall"][
                "game_macro_delta"
            ]
            > 0
            for split in ("tune", "holdout")
        ),
        "field_coverage_positive_in_tune_and_holdout": all(
            splits[split]["handoff_minus_compact"]["field_coverage_rate"][
                "game_macro_delta"
            ]
            > 0
            for split in ("tune", "holdout")
        ),
        "holdout_fact_lower_bound_positive": (
            holdout["fact_recall"]["game_cluster_bootstrap_95"][0] > 0
        ),
        "holdout_field_lower_bound_positive": (
            holdout["field_coverage_rate"]["game_cluster_bootstrap_95"][0]
            > 0
        ),
    }
    return {
        "schema_version": 1,
        "model_dir": evaluation.get("model_dir"),
        "max_new_tokens": evaluation.get("max_new_tokens"),
        "prompts": prompts,
        "splits": splits,
        "support": support,
        "ok": all(support.values()),
        "claim_boundary": (
            "Qwen3-1.7B surrogate on public Tufa transcripts. The 17/8 split "
            "is game-disjoint for this run, but all games were previously "
            "visible elsewhere. Results test prompt-transfer robustness, not "
            "production score."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# ARC3 expanded summary prompt audit",
        "",
        "Model: "
        f"`{report.get('model_dir')}`; generation cap "
        f"`{report.get('max_new_tokens')}` tokens.",
        "",
    ]
    for split in ("tune", "holdout"):
        row = report["splits"][split]
        lines.extend(
            [
                f"## {split}",
                "",
                f"- games: `{row['games']}`",
                f"- cases: `{row['cases']}`",
                "",
                "| Prompt | Fact recall | Field coverage | Mean chars | Tokens | Cap hits |",
                "|---|---:|---:|---:|---:|---:|",
            ]
        )
        for prompt, metrics in sorted(row["prompt_metrics"].items()):
            lines.append(
                f"| {prompt} | {metrics['fact_recall']:.4f} | "
                f"{metrics['field_coverage_rate']:.4f} | "
                f"{metrics['summary_chars']:.1f} | "
                f"{metrics['completion_tokens']:.1f} | "
                f"{metrics['cap_hit_cases']} |"
            )
        lines.extend(
            [
                "",
                "| Handoff - compact | Delta | Bootstrap 95% | W/T/L |",
                "|---|---:|---:|---:|",
            ]
        )
        for metric, delta in row["handoff_minus_compact"].items():
            low, high = delta["game_cluster_bootstrap_95"]
            lines.append(
                f"| {metric} | {delta['game_macro_delta']:.4f} | "
                f"[{low:.4f}, {high:.4f}] | "
                f"{delta['wins']}/{delta['ties']}/{delta['losses']} |"
            )
        lines.append("")
    lines.extend(
        [
            "## Decision",
            "",
            f"- all pre-registered support checks pass: `{report['ok']}`",
            *[
                f"- {name}: `{passed}`"
                for name, passed in sorted(report["support"].items())
            ],
            "",
            report["claim_boundary"],
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--evaluation", type=Path, default=DEFAULT_EVAL)
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--markdown", type=Path, default=DEFAULT_MARKDOWN)
    args = parser.parse_args()
    report = build_report(
        json.loads(args.evaluation.read_text(encoding="utf-8")),
        json.loads(args.cases.read_text(encoding="utf-8")),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    args.markdown.write_text(render_markdown(report), encoding="utf-8")
    print(json.dumps({"ok": report["ok"], "support": report["support"]}, indent=2))


if __name__ == "__main__":
    main()
