"""Static readiness audit for the ARC-AGI-3 candidate package."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CANDIDATE = ROOT / "kaggle_kernels" / "candidate_duck_dprime"
DEFAULT_EVAL = ROOT / "research" / "V7_LOCAL_EVAL.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def cell_source(cell: dict) -> str:
    source = cell.get("source", "")
    return "".join(source) if isinstance(source, list) else source


def parse_setup_env(source: str) -> tuple[dict[str, object], list[str]]:
    start = source.index("setup_env = {")
    end = source.index("\nif USE_PRIORITY_SCHEDULING:", start)
    tree = ast.parse(source[start:end])
    assignment = next(
        node
        for node in tree.body
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "setup_env"
            for target in node.targets
        )
    )
    assert isinstance(assignment.value, ast.Dict)
    keys = [ast.literal_eval(key) for key in assignment.value.keys]
    values = []
    for value in assignment.value.values:
        try:
            values.append(ast.literal_eval(value))
        except (ValueError, TypeError):
            values.append(ast.unparse(value))
    return dict(zip(keys, values, strict=True)), keys


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", type=Path, default=DEFAULT_CANDIDATE)
    parser.add_argument("--eval", type=Path, default=DEFAULT_EVAL)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    metadata_path = args.candidate / "kernel-metadata.json"
    notebook_path = args.candidate / "candidate_duck_dprime.ipynb"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    source = "\n".join(cell_source(cell) for cell in notebook.get("cells", []))
    env, keys = parse_setup_env(source)
    eval_report = (
        json.loads(args.eval.read_text(encoding="utf-8"))
        if args.eval.is_file()
        else {}
    )

    runtime_match = re.search(r"(?m)^DEV_RUNTIME_S = ([0-9]+)$", source)
    dev_runtime = int(runtime_match.group(1)) if runtime_match else 0
    checks = {
        "private_kernel": metadata.get("is_private") is True,
        "internet_disabled": metadata.get("enable_internet") is False,
        "gpu_enabled": metadata.get("enable_gpu") is True,
        "correct_competition": "arc-prize-2026-arc-agi-3"
        in metadata.get("competition_sources", []),
        "rtx_pro_6000": metadata.get("machine_shape") == "NvidiaRtxPro6000",
        "notebook_matches_metadata": notebook_path.name
        == metadata.get("code_file"),
        "setup_env_keys_unique": len(keys) == len(set(keys)),
        "dev_concurrency_uses_all_games": "DEV_CONCURRENCY = len(DEV_GAMES)"
        in source,
        "dev_runtime_covers_first_trims": dev_runtime >= 1200,
        "dev_gate_diagnostics_enabled": "'ARC3_DIAG_CONCURRENCY': "
        "'1' if not TRUE_SUBMISSION else '0'" in source,
        "internal_gate_is_10": "'ARC3_MAX_ACTIVE_STREAMS': 10" in source,
        "batch_guard_disabled": env.get("ARC3_STAGNATION_BATCH_LIMIT") == "0",
        "reground_disabled": env.get("ARC3_STAGNATION_REGROUND") == "0",
        "priority_decay_disabled": env.get(
            "ARC3_STAGNATION_PRIORITY_DECAY"
        )
        == "0",
        "priority_patch_present": "#OURS_FORM ok version=d_prime" in source,
        "no_submit_command": "kaggle competitions submit" not in source,
        "v7_local_eval_present": eval_report.get("summary", {}).get("games")
        == 15,
    }
    secret_patterns = [
        re.compile(r"KAGGLE_KEY", re.I),
        re.compile(r"KAGGLE_API_TOKEN", re.I),
        re.compile(r"KGAT_[A-Za-z0-9]"),
        re.compile(r"BEGIN (RSA|OPENSSH|PRIVATE) KEY"),
    ]
    secret_hits = []
    for path in args.candidate.rglob("*"):
        if not path.is_file() or path.suffix in {".pkl", ".safetensors"}:
            continue
        text = path.read_text(errors="ignore")
        if any(pattern.search(text) for pattern in secret_patterns):
            secret_hits.append(str(path.relative_to(ROOT)))
    checks["no_credentials"] = not secret_hits
    checks["static_ready_for_dev_request"] = all(checks.values())

    report = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(args.candidate.resolve()),
        "files": {
            "notebook": {
                "path": str(notebook_path.relative_to(ROOT)),
                "sha256": sha256(notebook_path),
            },
            "metadata": {
                "path": str(metadata_path.relative_to(ROOT)),
                "sha256": sha256(metadata_path),
            },
        },
        "effective_environment": {
            key: env[key]
            for key in (
                "ARC3_MAX_ACTIVE_STREAMS",
                "ARC3_STAGNATION_BATCH_LIMIT",
                "ARC3_STAGNATION_REGROUND",
                "ARC3_STAGNATION_PRIORITY_DECAY",
            )
            if key in env
        },
        "dev_config": {
            "concurrency_expression": "len(DEV_GAMES)",
            "runtime_seconds": dev_runtime,
            "gate_diagnostics": "dev only",
            "internal_active_streams": 10,
        },
        "latest_local_eval": eval_report.get("summary"),
        "checks": checks,
        "secret_hits": secret_hits,
    }
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(report, indent=2) + "\n",
            encoding="utf-8",
        )
        print("wrote", args.output)
    print(json.dumps(checks, indent=2))
    if not checks["static_ready_for_dev_request"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
