"""Build and audit an offline ARC-AGI-3 panel from the Skyfall generator.

The upstream repository is a producer of Apache-2.0 games, not an evaluator.
This adapter converts its packaged games into the directory layout understood
by the competition's ``arc_agi.Arcade`` and records enough provenance to make
the local panel reproducible.
"""

from __future__ import annotations

import argparse
import ast
import copy
import csv
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


EXPECTED_COMMIT = "ac03407fdf00d5fc5df674bfd13547b24f4813d6"
SOURCE_URL = "https://github.com/Skyfall-Research/arc-agi-3-games"
SOURCE_LICENSE = "Apache-2.0"
GAME_BASES = {
    "conduit-watch": "conduitwatch",
    "convoy-in-the-fog": "convoyfog",
    "core-ward-phase-gates": "coreward",
    "echo-quilt": "echoquilt",
    "key-strip-rover": "keystrip",
    "lantern-path-parity-trace": "lanternpath",
    "pump-flow-match-glow": "pumpflow",
    "pump-phase-time-echo": "pumpphase",
    "seamlock": "seamlock",
    "tidegate-mosaic": "tidegate",
    "twin-signal-rendezvous": "twinsignal",
}


class SkyfallError(ValueError):
    """The source tree or generated panel is inconsistent."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git_commit(repo: Path) -> str:
    try:
        return subprocess.check_output(
            ["git", "-C", str(repo), "rev-parse", "HEAD"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.CalledProcessError) as exc:
        raise SkyfallError(f"cannot resolve source commit for {repo}") from exc


def _load_game_class_name(game_source: Path) -> str:
    tree = ast.parse(game_source.read_text(encoding="utf-8"))
    names = []
    for node in tree.body:
        if not isinstance(node, ast.ClassDef):
            continue
        for base in node.bases:
            if isinstance(base, ast.Name) and base.id == "ARCBaseGame":
                names.append(node.name)
    if len(names) != 1:
        raise SkyfallError(
            f"{game_source} must define exactly one direct ARCBaseGame subclass; "
            f"found {names}"
        )
    return names[0]


def _game_records(repo: Path) -> list[dict[str, Any]]:
    games_root = repo / "games"
    records = []
    for game_dir in sorted(path for path in games_root.iterdir() if path.is_dir()):
        slug = game_dir.name
        if slug not in GAME_BASES:
            raise SkyfallError(f"unexpected game slug: {slug}")
        game_root = game_dir / "game"
        game_source = game_root / "game.py"
        metadata_path = game_root / "metadata.json"
        manifest_path = game_root / "package" / "manifest.json"
        trajectory_path = game_root / "package" / "tsv" / "level-set.tsv"
        for path in (game_source, metadata_path, manifest_path, trajectory_path):
            if not path.is_file():
                raise SkyfallError(f"missing required packaged file: {path}")
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        source_game_id = str(metadata["game_id"])
        if not source_game_id.startswith(slug + "-"):
            raise SkyfallError(
                f"metadata game_id {source_game_id!r} does not match {slug!r}"
            )
        version = source_game_id.rsplit("-", 1)[1]
        if len(version) != 8:
            raise SkyfallError(f"unexpected version suffix in {source_game_id}")
        class_name = _load_game_class_name(game_source)
        records.append(
            {
                "slug": slug,
                "base_id": GAME_BASES[slug],
                "version": version,
                "source_game_id": source_game_id,
                "class_name": class_name,
                "game_source": game_source,
                "metadata_path": metadata_path,
                "manifest_path": manifest_path,
                "trajectory_path": trajectory_path,
                "metadata": metadata,
                "manifest": manifest,
            }
        )
    actual = {item["slug"] for item in records}
    missing = sorted(set(GAME_BASES) - actual)
    if missing:
        raise SkyfallError(f"source tree is missing games: {', '.join(missing)}")
    return records


def prepare_environment(repo: Path, output_dir: Path) -> dict[str, Any]:
    """Create an ``arc_agi``-compatible offline environment directory."""

    repo = repo.expanduser().resolve()
    commit = _git_commit(repo)
    if commit != EXPECTED_COMMIT:
        raise SkyfallError(
            f"source commit mismatch: expected {EXPECTED_COMMIT}, got {commit}"
        )
    if not (repo / "LICENSE").is_file() or not (repo / "NOTICE").is_file():
        raise SkyfallError("source repository is missing LICENSE or NOTICE")

    output_dir = output_dir.expanduser().resolve()
    if output_dir.exists() and any(output_dir.iterdir()):
        raise SkyfallError(
            f"output directory is not empty; refusing to overwrite: {output_dir}"
        )
    output_dir.mkdir(parents=True, exist_ok=True)

    games = []
    for item in _game_records(repo):
        game_dir = output_dir / item["base_id"] / item["version"]
        game_dir.mkdir(parents=True, exist_ok=False)
        source_file = game_dir / f"{item['class_name'].lower()}.py"
        metadata_file = game_dir / "metadata.json"
        shutil.copy2(item["game_source"], source_file)

        metadata = copy.deepcopy(item["metadata"])
        metadata.update(
            {
                "game_id": f"{item['base_id']}-{item['version']}",
                "class_name": item["class_name"],
                "tags": sorted(
                    set(metadata.get("tags") or []) | {"skyfall-generated"}
                ),
                "source_game_id": item["source_game_id"],
                "source_commit": commit,
                "source_license": SOURCE_LICENSE,
            }
        )
        metadata_file.write_text(
            json.dumps(metadata, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        games.append(
            {
                "base_id": item["base_id"],
                "source_slug": item["slug"],
                "source_game_id": item["source_game_id"],
                "version": item["version"],
                "class_name": item["class_name"],
                "levels": len(metadata.get("baseline_actions") or []),
                "source_sha256": _sha256(source_file),
                "metadata_sha256": _sha256(metadata_file),
            }
        )

    manifest = {
        "schema_version": 1,
        "kind": "skyfall-generated-offline-panel",
        "created_at": _utc_now(),
        "source": SOURCE_URL,
        "source_commit": commit,
        "source_license": SOURCE_LICENSE,
        "training_allowed": False,
        "intended_use": "local OOD validation and tool/parser stress testing",
        "games": games,
    }
    (output_dir / "arc3_lab_edition.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def verify_environment(output_dir: Path) -> dict[str, Any]:
    output_dir = output_dir.expanduser().resolve()
    manifest_path = output_dir / "arc3_lab_edition.json"
    if not manifest_path.is_file():
        raise SkyfallError(f"edition manifest not found: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("source_commit") != EXPECTED_COMMIT:
        raise SkyfallError("generated edition has the wrong source commit")
    if manifest.get("training_allowed"):
        raise SkyfallError("generated edition must remain a no-training panel")
    expected = set(GAME_BASES.values())
    actual = {item["base_id"] for item in manifest.get("games", [])}
    if actual != expected:
        raise SkyfallError(
            f"panel mismatch; missing={sorted(expected - actual)}, "
            f"extra={sorted(actual - expected)}"
        )
    for item in manifest["games"]:
        game_dir = output_dir / item["base_id"] / item["version"]
        source = game_dir / f"{item['class_name'].lower()}.py"
        metadata = game_dir / "metadata.json"
        for path in (source, metadata):
            if not path.is_file():
                raise SkyfallError(f"missing generated file: {path}")
        if _sha256(source) != item["source_sha256"]:
            raise SkyfallError(f"source hash mismatch: {source}")
        if _sha256(metadata) != item["metadata_sha256"]:
            raise SkyfallError(f"metadata hash mismatch: {metadata}")
    return manifest


def _trajectory_metrics(path: Path) -> dict[str, Any]:
    csv.field_size_limit(10**9)
    rows = []
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        for row in reader:
            action = row.get("action")
            if not action:
                continue
            parsed_action = json.loads(action)
            row["_action"] = parsed_action
            row["_frame_sha256"] = hashlib.sha256(
                row["observation"].encode("utf-8")
            ).hexdigest()
            rows.append(row)

    level_actions = Counter(int(row["level"]) for row in rows)
    action_names = Counter(row["_action"][0] for row in rows)
    seen_pairs: dict[int, set[tuple[str, str]]] = defaultdict(set)
    seen_states: dict[int, set[str]] = defaultdict(set)
    noop = repeated_state_action = revisited_state = 0
    nonempty_labels = {
        name: sum(bool(row.get(name)) for row in rows)
        for name in (
            "explore_exploit",
            "world_model_path",
            "goal",
            "exploration_output",
        )
    }
    for index, row in enumerate(rows):
        level = int(row["level"])
        frame_hash = row["_frame_sha256"]
        action_key = json.dumps(row["_action"], sort_keys=True, separators=(",", ":"))
        pair = (frame_hash, action_key)
        if frame_hash in seen_states[level]:
            revisited_state += 1
        if pair in seen_pairs[level]:
            repeated_state_action += 1
        seen_states[level].add(frame_hash)
        seen_pairs[level].add(pair)
        if index + 1 < len(rows):
            following = rows[index + 1]
            if (
                int(following["level"]) == level
                and following["_frame_sha256"] == frame_hash
            ):
                noop += 1

    return {
        "actions": len(rows),
        "levels": len(level_actions),
        "level_actions": dict(sorted(level_actions.items())),
        "action_histogram": dict(sorted(action_names.items())),
        "terminal_win_rows": sum(
            row.get("terminated") == "True" for row in rows
        ),
        "reward_sum": sum(int(row.get("reward") or 0) for row in rows),
        "invalid_action_rows": sum(
            row.get("action_valid") != "True" for row in rows
        ),
        "truncated_rows": sum(
            row.get("truncated") != "False" for row in rows
        ),
        "noop_transitions": noop,
        "repeated_state_action_pairs": repeated_state_action,
        "revisited_states": revisited_state,
        "nonempty_analysis_labels": nonempty_labels,
    }


def _mechanism_coverage(repo: Path) -> dict[str, Any]:
    try:
        import yaml
    except ImportError as exc:
        raise SkyfallError("mechanism audit requires PyYAML") from exc

    occurrence_path = repo / "canon" / "mechanics" / "term-occurrence-final.csv"
    objectives_path = repo / "canon" / "mechanics" / "objectives.csv"
    with occurrence_path.open(newline="", encoding="utf-8") as handle:
        occurrence_rows = list(csv.DictReader(handle))
    official_terms = {
        row["term"]: int(row["official"]) for row in occurrence_rows
    }

    generated_terms: Counter[str] = Counter()
    generated_games: dict[str, list[str]] = defaultdict(list)
    generated_objectives: Counter[str] = Counter()
    loci: Counter[str] = Counter()
    actions: Counter[str] = Counter()
    refusal_modes: Counter[str] = Counter()
    for spec_path in sorted((repo / "games").glob("*/game/spec.yaml")):
        game = yaml.safe_load(spec_path.read_text(encoding="utf-8"))["game"]
        for term in game.get("terms") or []:
            generated_terms[str(term)] += 1
            generated_games[str(term)].append(str(game["slug"]))
        generated_objectives[str(game["objective"]["primary"])] += 1
        loci[str(game.get("locus"))] += 1
        actions.update(
            action
            for action, declaration in (game.get("actions") or {}).items()
            if declaration == "declared"
        )
        refusal_modes[str((game.get("knobs") or {}).get("refusal"))] += 1

    with objectives_path.open(newline="", encoding="utf-8") as handle:
        official_objectives = Counter(
            row["objective_primary"]
            for row in csv.DictReader(handle)
            if row["corpus"] == "official"
        )
    covered_terms = {
        term for term, official_count in official_terms.items()
        if official_count > 0 and generated_terms[term] > 0
    }
    missing_terms = [
        {
            "term": term,
            "official_games": official_count,
        }
        for term, official_count in official_terms.items()
        if official_count > 0 and generated_terms[term] == 0
    ]
    missing_terms.sort(key=lambda item: (-item["official_games"], item["term"]))
    official_term_count = sum(count > 0 for count in official_terms.values())
    return {
        "official_terms_with_games": official_term_count,
        "covered_official_terms": len(covered_terms),
        "official_term_coverage": round(
            len(covered_terms) / max(1, official_term_count), 4
        ),
        "generated_unique_terms": len(generated_terms),
        "unknown_terms": sorted(set(generated_terms) - set(official_terms)),
        "generated_term_histogram": dict(sorted(generated_terms.items())),
        "generated_term_games": dict(sorted(generated_games.items())),
        "missing_official_terms": missing_terms,
        "official_objectives": dict(sorted(official_objectives.items())),
        "generated_objectives": dict(sorted(generated_objectives.items())),
        "loci": dict(sorted(loci.items())),
        "declared_actions": dict(sorted(actions.items())),
        "refusal_modes": dict(sorted(refusal_modes.items())),
    }


def static_audit(repo: Path) -> dict[str, Any]:
    repo = repo.expanduser().resolve()
    commit = _git_commit(repo)
    if commit != EXPECTED_COMMIT:
        raise SkyfallError(
            f"source commit mismatch: expected {EXPECTED_COMMIT}, got {commit}"
        )
    games = []
    for item in _game_records(repo):
        metrics = _trajectory_metrics(item["trajectory_path"])
        validated = (item["manifest"].get("seeds") or {}).get("validated") or []
        games.append(
            {
                "slug": item["slug"],
                "game_id": item["source_game_id"],
                "levels": len(item["metadata"].get("baseline_actions") or []),
                "baseline_actions": item["metadata"].get("baseline_actions") or [],
                "game_sha256": _sha256(item["game_source"]),
                "spec_sha256": _sha256(item["game_source"].parent / "spec.yaml"),
                "manifest_verdict": item["manifest"].get("verdict"),
                "validated_win_seeds": sum(bool(seed.get("win")) for seed in validated),
                "trajectory": metrics,
            }
        )
    return {
        "schema_version": 1,
        "created_at": _utc_now(),
        "source": SOURCE_URL,
        "source_commit": commit,
        "source_license": SOURCE_LICENSE,
        "games": games,
        "summary": {
            "games": len(games),
            "levels": sum(item["levels"] for item in games),
            "actions": sum(item["trajectory"]["actions"] for item in games),
            "validated_seed_instances": sum(
                item["validated_win_seeds"] for item in games
            ),
            "failed_action_rows": sum(
                item["trajectory"]["invalid_action_rows"] for item in games
            ),
            "truncated_rows": sum(
                item["trajectory"]["truncated_rows"] for item in games
            ),
            "nonempty_exploration_labels": sum(
                sum(item["trajectory"]["nonempty_analysis_labels"].values())
                for item in games
            ),
        },
        "mechanism_coverage": _mechanism_coverage(repo),
        "suitability": {
            "offline_ood_validation": True,
            "tool_and_parser_stress": True,
            "direct_exploration_sft": False,
            "reason": (
                "Each shipped TSV is one validated winning trajectory. The four "
                "exploration/world-model label columns are empty and failure rows "
                "are not packaged, so this corpus does not demonstrate recovery "
                "behaviour or failed-counterfactual supervision."
            ),
        },
    }


def _load_game_module(path: Path, slug: str):
    spec = importlib.util.spec_from_file_location(
        "skyfall_" + slug.replace("-", "_"), path
    )
    if spec is None or spec.loader is None:
        raise SkyfallError(f"cannot load game module: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def runtime_audit(repo: Path) -> dict[str, Any]:
    """Replay every canonical trajectory and exercise every validated seed."""

    try:
        from arcengine import ARCBaseGame, ActionInput, GameAction
    except ImportError as exc:
        raise SkyfallError(
            "runtime audit requires Python >=3.12 with arcengine installed"
        ) from exc

    repo = repo.expanduser().resolve()
    commit = _git_commit(repo)
    if commit != EXPECTED_COMMIT:
        raise SkyfallError(
            f"source commit mismatch: expected {EXPECTED_COMMIT}, got {commit}"
        )
    action_by_verb = {
        "RESET": GameAction.RESET,
        "UP": GameAction.ACTION1,
        "DOWN": GameAction.ACTION2,
        "LEFT": GameAction.ACTION3,
        "RIGHT": GameAction.ACTION4,
        "INTERACT": GameAction.ACTION5,
        "CLICK": GameAction.ACTION6,
        "ACTION7": GameAction.ACTION7,
    }
    csv.field_size_limit(10**9)
    games = []
    for item in _game_records(repo):
        started = time.monotonic()
        module = _load_game_module(item["game_source"], item["slug"])
        game_class = getattr(module, item["class_name"])
        if not issubclass(game_class, ARCBaseGame):
            raise SkyfallError(f"{item['class_name']} is not an ARCBaseGame")

        game = game_class()
        with item["trajectory_path"].open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle, delimiter="\t"))
        mismatches = []
        rendered_frames = 0
        multi_frame_actions = 0
        action_rows = [row for row in rows if row.get("action")]
        for index, row in enumerate(action_rows):
            verb, payload = json.loads(row["action"])
            result = game.perform_action(
                ActionInput(id=action_by_verb[verb], data=payload)
            )
            rendered_frames += len(result.frame)
            multi_frame_actions += len(result.frame) > 1
            final_frame = (
                result.frame[-1]
                if result.frame and isinstance(result.frame[0][0], list)
                else result.frame
            )
            expected = json.loads(rows[index + 1]["observation"])
            if final_frame != expected:
                mismatches.append(index + 1)

        seed_results = []
        validated = (item["manifest"].get("seeds") or {}).get("validated") or []
        for seed_entry in validated:
            if not seed_entry.get("win"):
                continue
            seed = int(seed_entry["seed"])
            outputs = []
            for _ in range(2):
                seeded_game = game_class(layout_seed=seed)
                action_ids = list(getattr(seeded_game, "_available_actions", []))
                action_id = next((value for value in action_ids if value != 6), action_ids[0])
                payload = {"x": 32, "y": 32} if action_id == 6 else {}
                result = seeded_game.perform_action(
                    ActionInput(id=GameAction.from_id(action_id), data=payload)
                )
                final_frame = (
                    result.frame[-1]
                    if result.frame and isinstance(result.frame[0][0], list)
                    else result.frame
                )
                outputs.append(
                    (
                        hashlib.sha256(
                            json.dumps(
                                final_frame, separators=(",", ":")
                            ).encode("utf-8")
                        ).hexdigest(),
                        str(result.state),
                        result.levels_completed,
                        len(getattr(seeded_game, "_levels", [])),
                        tuple(action_ids),
                    )
                )
            seed_results.append(
                {
                    "seed": seed,
                    "deterministic": outputs[0] == outputs[1],
                    "initial_action_sha256": outputs[0][0],
                    "levels": outputs[0][3],
                    "available_actions": list(outputs[0][4]),
                }
            )

        games.append(
            {
                "slug": item["slug"],
                "canonical_replay": {
                    "pass": not mismatches and getattr(game, "_state", None) == "WIN",
                    "actions": len(action_rows),
                    "transition_mismatches": mismatches,
                    "rendered_frames": rendered_frames,
                    "multi_frame_actions": multi_frame_actions,
                    "final_state": str(getattr(game, "_state", None)),
                    "levels_completed": int(getattr(game, "_score", 0)),
                    "win_levels": int(getattr(game, "win_score", 0)),
                },
                "validated_seed_checks": seed_results,
                "unique_initial_action_layouts": len(
                    {entry["initial_action_sha256"] for entry in seed_results}
                ),
                "seconds": round(time.monotonic() - started, 3),
            }
        )

    canonical = [item["canonical_replay"] for item in games]
    seeds = [
        seed for item in games for seed in item["validated_seed_checks"]
    ]
    return {
        "schema_version": 1,
        "created_at": _utc_now(),
        "source_commit": commit,
        "games": games,
        "summary": {
            "games": len(games),
            "canonical_replay_passed": sum(item["pass"] for item in canonical),
            "canonical_actions": sum(item["actions"] for item in canonical),
            "transition_mismatches": sum(
                len(item["transition_mismatches"]) for item in canonical
            ),
            "rendered_frames": sum(item["rendered_frames"] for item in canonical),
            "validated_seed_instances": len(seeds),
            "deterministic_seed_instances": sum(
                item["deterministic"] for item in seeds
            ),
            "unique_seeded_initial_actions": sum(
                item["unique_initial_action_layouts"] for item in games
            ),
        },
    }


def arcade_audit(repo: Path, environment_dir: Path) -> dict[str, Any]:
    """Replay canonical actions through the official offline Arcade and scorecard."""

    try:
        from arc_agi import Arcade, OperationMode
        from arcengine import GameAction
    except ImportError as exc:
        raise SkyfallError(
            "arcade audit requires Python >=3.12 with arc-agi and arcengine"
        ) from exc

    repo = repo.expanduser().resolve()
    environment_dir = environment_dir.expanduser().resolve()
    edition = verify_environment(environment_dir)
    source_games = {item["base_id"]: item for item in _game_records(repo)}
    action_by_verb = {
        "UP": GameAction.ACTION1,
        "DOWN": GameAction.ACTION2,
        "LEFT": GameAction.ACTION3,
        "RIGHT": GameAction.ACTION4,
        "INTERACT": GameAction.ACTION5,
        "CLICK": GameAction.ACTION6,
        "ACTION7": GameAction.ACTION7,
        "RESET": GameAction.RESET,
    }
    arcade = Arcade(
        operation_mode=OperationMode.OFFLINE,
        environments_dir=str(environment_dir),
    )
    card_id = arcade.open_scorecard()
    games = []
    for item in sorted(edition["games"], key=lambda value: value["base_id"]):
        base_id = item["base_id"]
        source = source_games[base_id]
        environment = arcade.make(base_id, scorecard_id=card_id)
        if environment is None:
            raise SkyfallError(f"Arcade could not make {base_id}")
        frame = environment.reset()
        with source["trajectory_path"].open(
            newline="", encoding="utf-8"
        ) as handle:
            rows = list(csv.DictReader(handle, delimiter="\t"))
        executed = 0
        for row in rows:
            if not row.get("action"):
                continue
            verb, payload = json.loads(row["action"])
            frame = environment.step(
                action_by_verb[verb],
                data=payload,
            )
            executed += 1
            if frame is None:
                raise SkyfallError(
                    f"{base_id}: Arcade returned no frame at action {executed}"
                )
        games.append(
            {
                "base_id": base_id,
                "actions": executed,
                "state": str(frame.state),
                "levels_completed": int(frame.levels_completed),
                "win_levels": int(frame.win_levels),
            }
        )
    scorecard = arcade.close_scorecard(card_id)
    if scorecard is None:
        raise SkyfallError("Arcade did not return a scorecard")
    scorecard_payload = json.loads(str(scorecard))
    by_full_id = {
        item["id"]: item for item in scorecard_payload.get("environments", [])
    }
    for game in games:
        edition_item = next(
            item
            for item in edition["games"]
            if item["base_id"] == game["base_id"]
        )
        record = by_full_id.get(
            f"{game['base_id']}-{edition_item['version']}"
        )
        run = (record or {}).get("runs", [{}])[-1]
        game["score"] = run.get("score")
        game["completed"] = run.get("completed")

    return {
        "schema_version": 1,
        "created_at": _utc_now(),
        "source_commit": edition["source_commit"],
        "environment_dir": str(environment_dir),
        "games": games,
        "scorecard": scorecard_payload,
        "summary": {
            "games": len(games),
            "wins": sum(game["state"].endswith("WIN") for game in games),
            "score_100_games": sum(game.get("score") == 100.0 for game in games),
            "actions": sum(game["actions"] for game in games),
            "scorecard_score": scorecard_payload.get("score"),
        },
    }


def taaf_smoke(
    environment_dir: Path,
    taaf_src: Path,
    *,
    actions_per_game: int = 1,
) -> dict[str, Any]:
    """Exercise the TAAF GameAPI over one or more actions in every game."""

    environment_dir = environment_dir.expanduser().resolve()
    taaf_src = taaf_src.expanduser().resolve()
    framework_src = taaf_src
    inference_src = taaf_src.parents[1] / "ARC3-Inference"
    for path in (framework_src, inference_src):
        if not path.is_dir():
            raise SkyfallError(f"missing TAAF source directory: {path}")
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))
    edition = verify_environment(environment_dir)
    try:
        from arc_agi import OperationMode
        from arcengine import ActionInput, GameAction
        from taaf.game_api import ArcadeSpec, GameAPI
    except ImportError as exc:
        raise SkyfallError(
            "TAAF smoke requires Python >=3.12 and the TAAF runtime dependencies"
        ) from exc

    spec = ArcadeSpec(
        operation_mode=OperationMode.OFFLINE,
        environments_dir=str(environment_dir),
    )
    games = []
    for item in sorted(edition["games"], key=lambda value: value["base_id"]):
        errors = []
        game = GameAPI(env_name=item["base_id"], arcade_spec=spec)
        try:
            state = game.start_game()
            initial_actions = list(state.raw.available_actions)
            executed = 0
            for _ in range(max(0, int(actions_per_game))):
                available = list(game.current_state.raw.available_actions)
                if not available:
                    break
                action_id = next(
                    (value for value in available if value != 6),
                    available[0],
                )
                payload = {"x": 32, "y": 32} if action_id == 6 else {}
                game.execute_action(
                    ActionInput(
                        id=GameAction.from_id(action_id),
                        data=payload,
                    )
                )
                executed += 1
            game.finish_game()
            run = game.game_run
            games.append(
                {
                    "base_id": item["base_id"],
                    "game_id": game.game_id,
                    "levels": game.number_of_levels,
                    "baseline_actions": game.base_actions_per_level,
                    "initial_available_actions": initial_actions,
                    "actions_executed": executed,
                    "terminal_state": run.state if run is not None else None,
                    "score": run.final_score if run is not None else None,
                    "errors": errors,
                }
            )
        except Exception as exc:
            errors.append(f"{type(exc).__name__}: {exc}")
            games.append(
                {
                    "base_id": item["base_id"],
                    "errors": errors,
                }
            )

    return {
        "schema_version": 1,
        "created_at": _utc_now(),
        "source_commit": edition["source_commit"],
        "taaf_src": str(taaf_src),
        "actions_per_game": int(actions_per_game),
        "games": games,
        "summary": {
            "games": len(games),
            "started_and_finished": sum(
                not item["errors"] and item.get("terminal_state") is not None
                for item in games
            ),
            "actions": sum(item.get("actions_executed", 0) for item in games),
            "errors": sum(bool(item["errors"]) for item in games),
        },
    }


def _write_json(path: Path | None, payload: dict[str, Any]) -> None:
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    if path is None:
        print(text, end="")
        return
    path = path.expanduser().resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    print(path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        choices=(
            "prepare",
            "verify",
            "static-audit",
            "runtime-audit",
            "arcade-audit",
            "taaf-smoke",
        ),
    )
    parser.add_argument("--repo", type=Path)
    parser.add_argument("--environment-dir", type=Path)
    parser.add_argument("--taaf-src", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)

    if args.command == "prepare":
        if args.repo is None or args.environment_dir is None:
            parser.error("prepare requires --repo and --environment-dir")
        payload = prepare_environment(args.repo, args.environment_dir)
    elif args.command == "verify":
        if args.environment_dir is None:
            parser.error("verify requires --environment-dir")
        payload = verify_environment(args.environment_dir)
    elif args.command == "static-audit":
        if args.repo is None:
            parser.error("static-audit requires --repo")
        payload = static_audit(args.repo)
    elif args.command == "runtime-audit":
        if args.repo is None:
            parser.error("runtime-audit requires --repo")
        payload = runtime_audit(args.repo)
    elif args.command == "arcade-audit":
        if args.repo is None or args.environment_dir is None:
            parser.error("arcade-audit requires --repo and --environment-dir")
        payload = arcade_audit(args.repo, args.environment_dir)
    else:
        if args.environment_dir is None or args.taaf_src is None:
            parser.error("taaf-smoke requires --environment-dir and --taaf-src")
        payload = taaf_smoke(args.environment_dir, args.taaf_src)
    _write_json(args.output, payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
