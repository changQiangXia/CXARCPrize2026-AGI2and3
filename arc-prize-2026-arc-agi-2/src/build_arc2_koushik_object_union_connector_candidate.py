"""Add the connector-assembly expert to the stable Koushik finalist."""

from __future__ import annotations

import argparse
import copy
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.build_arc2_koushik_object_union_stable_seed_candidate import (
    OUTPUT_DIR as BASE_OUTPUT_DIR,
    build_metadata as build_base_metadata,
    build_notebook as build_base_notebook,
)
from src.build_arc2_koushik_task_loo_object_union_skip_candidate import (
    _lines,
    _sha,
    _source,
)


OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_object_union_connector"
)
NOTEBOOK_NAME = (
    "candidate_arc2_koushik_object_union_connector.ipynb"
)
KERNEL_ID = "intoxicatinglips/arc2-koushik-object-union-connector"
KERNEL_TITLE = "ARC2 Koushik Object Union Connector"
EXPERT_PATH = ROOT / "src" / "arc2_connector_assembly_expert.py"
CODE_PACK_EXPERT_PATH = ROOT / "src" / "arc2_code_pack_expert.py"


def _replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one match, found {count}")
    return source.replace(old, new, 1)


def _connector_overlay_source() -> str:
    return """\


# Sparse connector assembly overlay. It may replace attempt_2 but never
# changes attempt_1 and fails open.
pre_connector_submission = copy.deepcopy(submission)
connector_diagnostics = {}
connector_status = "not_run"
try:
    from connector_assembly_expert import expert_guess as connector_guess

    connector_replaced = 0
    for task_id, task in data.queries.items():
        for index, test_case in enumerate(task["test"]):
            entry = pre_connector_submission[task_id][index]
            grid, info = connector_guess(
                task["train"],
                test_case["input"],
            )
            key = f"{task_id}:{index}"
            connector_diagnostics[key] = info
            if grid is None:
                continue
            valid = (
                isinstance(grid, list)
                and grid
                and isinstance(grid[0], list)
                and 1 <= len(grid) <= 30
                and 1 <= len(grid[0]) <= 30
                and all(
                    len(row) == len(grid[0])
                    and all(
                        isinstance(value, int) and 0 <= value <= 9
                        for value in row
                    )
                    for row in grid
                )
            )
            if not valid:
                continue
            if grid == entry["attempt_1"]:
                continue
            entry["attempt_2"] = copy.deepcopy(grid)
            info["status"] = "promoted_to_attempt_2"
            connector_replaced += 1

    assert set(pre_connector_submission) == set(submission)
    for task_id in submission:
        assert len(pre_connector_submission[task_id]) == len(
            submission[task_id]
        )
        for before, after in zip(
            pre_connector_submission[task_id],
            submission[task_id],
        ):
            assert before["attempt_1"] == after["attempt_1"]

    submission = pre_connector_submission
    connector_status = f"ok:{connector_replaced}"
    with open("connector_assembly_diagnostics.json", "w") as f:
        json.dump(connector_diagnostics, f, indent=2)
    with open("pre_connector_submission.json", "w") as f:
        json.dump(submission, f)
    with open("submission.json", "w") as f:
        json.dump(submission, f)
except Exception as connector_exc:
    submission = pre_connector_submission
    connector_status = (
        f"fail_open:{type(connector_exc).__name__}:{connector_exc}"
    )
    print("*** Connector assembly fail-open:", connector_status)


# Second sparse expert: a multi-color 2x2 code panel plus three rigid,
# monochrome pieces is packed into a unique square. It can replace only
# attempt_2 and fails open independently.
pre_code_pack_submission = copy.deepcopy(submission)
code_pack_diagnostics = {}
code_pack_status = "not_run"
try:
    from arc2_code_pack_expert import expert_guess as code_pack_guess

    code_pack_replaced = 0
    for task_id, task in data.queries.items():
        for index, test_case in enumerate(task["test"]):
            entry = pre_code_pack_submission[task_id][index]
            grid, info = code_pack_guess(
                task["train"],
                test_case["input"],
            )
            key = f"{task_id}:{index}"
            code_pack_diagnostics[key] = info
            if grid is None or grid == entry["attempt_1"]:
                continue
            if grid == entry["attempt_2"]:
                continue
            valid = (
                isinstance(grid, list)
                and grid
                and isinstance(grid[0], list)
                and 1 <= len(grid) <= 30
                and 1 <= len(grid[0]) <= 30
                and all(
                    len(row) == len(grid[0])
                    and all(
                        isinstance(value, int) and 0 <= value <= 9
                        for value in row
                    )
                    for row in grid
                )
            )
            if not valid:
                continue
            entry["attempt_2"] = copy.deepcopy(grid)
            info["status"] = "promoted_to_attempt_2"
            code_pack_replaced += 1

    assert set(pre_code_pack_submission) == set(submission)
    for task_id in submission:
        assert len(pre_code_pack_submission[task_id]) == len(
            submission[task_id]
        )
        for before, after in zip(
            pre_code_pack_submission[task_id],
            submission[task_id],
        ):
            assert before["attempt_1"] == after["attempt_1"]
    submission = pre_code_pack_submission
    code_pack_status = f"ok:{code_pack_replaced}"
    with open("code_pack_diagnostics.json", "w") as f:
        json.dump(code_pack_diagnostics, f, indent=2)
    with open("pre_code_pack_submission.json", "w") as f:
        json.dump(submission, f)
    with open("submission.json", "w") as f:
        json.dump(submission, f)
except Exception as code_pack_exc:
    submission = pre_code_pack_submission
    code_pack_status = (
        f"fail_open:{type(code_pack_exc).__name__}:{code_pack_exc}"
    )
    print("*** Code-pack expert fail-open:", code_pack_status)

"""


def build_notebook() -> tuple[dict[str, Any], dict[str, bool]]:
    notebook, checks = build_base_notebook()
    notebook = copy.deepcopy(notebook)
    expert_source = EXPERT_PATH.read_text(encoding="utf-8")
    expert_cell = {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": _lines(
            "%%writefile connector_assembly_expert.py\n" + expert_source
        ),
    }
    code_pack_source = CODE_PACK_EXPERT_PATH.read_text(encoding="utf-8")
    code_pack_cell = {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": _lines(
            "%%writefile arc2_code_pack_expert.py\n" + code_pack_source
        ),
    }
    final_indices = [
        index
        for index, cell in enumerate(notebook["cells"])
        if "# Optional conservative CPU postprocessor." in _source(cell)
    ]
    if len(final_indices) != 1:
        raise RuntimeError("Koushik final overlay cell not found")
    final_index = final_indices[0]
    notebook["cells"].insert(final_index, code_pack_cell)
    notebook["cells"].insert(final_index, expert_cell)
    final_index += 2
    final_cell = notebook["cells"][final_index]
    final_source = _source(final_cell)
    anchor = (
        "\n\nif not rerun_mode:\n"
        "    try:\n"
        "        decoder.benchmark_selection_algos()\n"
    )
    final_source = _replace_once(
        final_source,
        anchor,
        _connector_overlay_source() + anchor.lstrip("\n"),
        "connector overlay insertion",
    )
    final_cell["source"] = _lines(final_source)
    compile(expert_source, "connector_assembly_expert.py", "exec")
    compile(code_pack_source, "arc2_code_pack_expert.py", "exec")
    compile(final_source, "final_overlay.py", "exec")
    for cell in notebook["cells"]:
        if cell.get("cell_type") == "code":
            cell["execution_count"] = None
            cell["outputs"] = []
    joined = "\n".join(_source(cell) for cell in notebook["cells"])
    checks = {
        **checks,
        "connector_module_present_once": (
            joined.count("%%writefile connector_assembly_expert.py\n") == 1
        ),
        "code_pack_module_present_once": (
            joined.count("%%writefile arc2_code_pack_expert.py\n") == 1
        ),
        "connector_import_present_once": (
            joined.count(
                "from connector_assembly_expert import expert_guess "
                "as connector_guess"
            )
            == 1
        ),
        "connector_attempt1_guard": (
            'before["attempt_1"] == after["attempt_1"]' in joined
        ),
        "connector_attempt2_only": (
            'entry["attempt_2"] = copy.deepcopy(grid)' in joined
            and 'entry["attempt_1"] =' not in joined
        ),
        "connector_fail_open": "Connector assembly fail-open" in joined,
        "code_pack_import_present_once": (
            joined.count(
                "from arc2_code_pack_expert import expert_guess "
                "as code_pack_guess"
            )
            == 1
        ),
        "code_pack_attempt2_only": (
            'entry["attempt_2"] = copy.deepcopy(grid)' in joined
        ),
        "code_pack_fail_open": "Code-pack expert fail-open" in joined,
    }
    if not all(checks.values()):
        raise RuntimeError(f"connector candidate build failed: {checks}")
    return notebook, checks


def build_metadata() -> dict[str, Any]:
    metadata = build_base_metadata()
    metadata.update(
        {
            "id": KERNEL_ID,
            "title": KERNEL_TITLE,
            "code_file": NOTEBOOK_NAME,
            "is_private": True,
        }
    )
    return metadata


def build(
    output_dir: Path = OUTPUT_DIR,
    *,
    force: bool = False,
) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    paths = {
        "notebook": output_dir / NOTEBOOK_NAME,
        "metadata": output_dir / "kernel-metadata.json",
        "readme": output_dir / "README.md",
        "manifest": output_dir / "candidate_manifest.json",
    }
    if not force and any(path.exists() for path in paths.values()):
        raise RuntimeError(f"output already exists: {output_dir}")
    notebook, checks = build_notebook()
    metadata = build_metadata()
    output_dir.mkdir(parents=True, exist_ok=True)
    paths["notebook"].write_text(
        json.dumps(notebook, ensure_ascii=False),
        encoding="utf-8",
    )
    paths["metadata"].write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    paths["readme"].write_text(
        "# ARC2 Koushik Object Union Connector\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Full Koushik/Astra/V23/exact-rule/object-union candidate\n"
        "- Adds connector assembly and 2x2 code-pack experts\n"
        "- Both experts can override only attempt_2\n"
        "- Never changes attempt_1 and fails open\n"
        "- No remote authorization\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "base_candidate": str(BASE_OUTPUT_DIR),
        "treatment": {
            "name": "sparse_exact_experts_attempt2_override",
            "expert_source": str(EXPERT_PATH),
            "code_pack_expert_source": str(CODE_PACK_EXPERT_PATH),
            "attempt_1_changed": False,
            "replaces_unique_attempt_2": True,
            "public_evaluation_evidence": {
                "trigger_tasks": 1,
                "exact_outputs": 2,
                "wrong_outputs": 0,
                "baseline_replay_before_percent": 28.194444444444446,
                "baseline_replay_after_percent": 29.02777777777778,
                "delta_points": 0.8333333333333335,
                "code_pack_trigger_tasks": 1,
                "code_pack_exact_outputs": 1,
                "code_pack_wrong_outputs": 0,
                "code_pack_delta_points": 0.41666666666666674,
                "combined_replay_before_percent": 28.194444444444446,
                "combined_replay_after_percent": 29.444444444444446,
                "combined_delta_points": 1.25,
            },
            "training_corpus_trigger_tasks": 0,
        },
        "construction_checks": checks,
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
        "files": {
            "notebook": {
                "path": str(paths["notebook"]),
                "sha256": _sha(paths["notebook"]),
                "bytes": paths["notebook"].stat().st_size,
            },
            "metadata": {
                "path": str(paths["metadata"]),
                "sha256": _sha(paths["metadata"]),
                "bytes": paths["metadata"].stat().st_size,
            },
            "readme": {
                "path": str(paths["readme"]),
                "sha256": _sha(paths["readme"]),
                "bytes": paths["readme"].stat().st_size,
            },
        },
        "claim_boundary": (
            "The expert is demonstration-exact and uniquely reconstructs both "
            "public held-out outputs, but hidden-family transfer remains to be "
            "tested."
        ),
    }
    paths["manifest"].write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    manifest["files"]["manifest"] = {
        "path": str(paths["manifest"]),
        "sha256": _sha(paths["manifest"]),
        "bytes": paths["manifest"].stat().st_size,
    }
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(json.dumps(build(args.output_dir, force=args.force), indent=2))


if __name__ == "__main__":
    main()
