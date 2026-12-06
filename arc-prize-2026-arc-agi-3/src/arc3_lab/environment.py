"""Prepare official-compatible local environment folders for experiments."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


class EnvironmentError(ValueError):
    """A local environment edition cannot be prepared or verified."""


def _git_commit(repo: Path) -> str | None:
    try:
        return subprocess.check_output(
            ["git", "-C", str(repo), "rev-parse", "HEAD"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def link_parametric_edition(
    repo: Path,
    output_dir: Path,
    *,
    seed: int,
    python_executable: str | None = None,
) -> dict:
    """Create a fixed-seed parametric environment folder.

    Evaluation is permitted under the current no-training license. This helper
    never runs a game or derives training data.
    """

    repo = repo.expanduser().resolve()
    linker = repo / "link_games.py"
    games_file = repo / "games.json"
    if not linker.is_file() or not games_file.is_file():
        raise EnvironmentError(f"not a parametric game repository: {repo}")
    games = json.loads(games_file.read_text(encoding="utf-8"))
    output_dir = output_dir.expanduser().resolve()
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    command = [
        python_executable or os.environ.get("ARC3_PARAMETRIC_PYTHON") or sys.executable,
        str(linker),
        str(output_dir),
        "--seed",
        str(int(seed)),
    ]
    env = dict(os.environ)
    source_root = str(repo / "src")
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        source_root if not existing else source_root + os.pathsep + existing
    )
    subprocess.run(command, check=True, env=env)
    missing = [
        item["id"]
        for item in games
        if not (output_dir / item["id"] / "metadata.json").is_file()
    ]
    if missing:
        raise EnvironmentError(
            "parametric edition is incomplete; missing: " + ", ".join(missing)
        )
    manifest = {
        "schema_version": 1,
        "kind": "parametric-25",
        "seed": int(seed),
        "source": str(repo),
        "source_commit": _git_commit(repo),
        "games": [item["id"] for item in games],
        "training_allowed": False,
        "license_notice": "CC BY-NC 4.0 plus no-training notice",
    }
    (output_dir / "arc3_lab_edition.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def verify_environment_edition(
    output_dir: Path,
    *,
    expected_games: list[str] | tuple[str, ...],
    expected_commit: str | None = None,
    expected_seed: int | None = None,
) -> dict:
    output_dir = output_dir.resolve()
    manifest_path = output_dir / "arc3_lab_edition.json"
    if not manifest_path.is_file():
        raise EnvironmentError(f"edition manifest not found: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    actual = set(manifest.get("games") or [])
    expected = set(expected_games)
    missing = sorted(expected - actual)
    extra = sorted(actual - expected)
    if missing or extra:
        raise EnvironmentError(
            f"edition mismatch; missing={missing}, extra={extra}"
        )
    actual_commit = manifest.get("source_commit")
    if expected_commit is not None and actual_commit != expected_commit:
        raise EnvironmentError(
            f"source commit mismatch: expected {expected_commit}, got {actual_commit}"
        )
    actual_seed = manifest.get("seed")
    if expected_seed is not None and actual_seed != expected_seed:
        raise EnvironmentError(
            f"seed mismatch: expected {expected_seed}, got {actual_seed}"
        )
    absent_files = [
        game
        for game in sorted(expected)
        if not (output_dir / game / "metadata.json").is_file()
    ]
    if absent_files:
        raise EnvironmentError(
            "edition files missing: " + ", ".join(absent_files)
        )
    return {
        "ok": True,
        "seed": actual_seed,
        "source_commit": actual_commit,
        "games": len(expected),
    }


def run_parametric_smoke(
    environment_dir: Path,
    output: Path,
    *,
    python_executable: str,
    max_actions: int = 3,
    seed: int = 0,
) -> dict:
    root = Path(__file__).resolve().parents[2]
    env = dict(os.environ)
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(root) if not existing else str(root) + os.pathsep + existing
    command = [
        python_executable,
        "-m",
        "src.arc3_lab.random_smoke",
        str(environment_dir.resolve()),
        "--output",
        str(output.resolve()),
        "--max-actions",
        str(int(max_actions)),
        "--seed",
        str(int(seed)),
    ]
    result = subprocess.run(
        command,
        cwd=root,
        env=env,
        check=True,
        text=True,
        capture_output=True,
    )
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise EnvironmentError(
            f"smoke output is not JSON: {result.stdout!r}"
        ) from exc
