"""Build Astra with a strictly no-loss input fallback for vacant attempt slots."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import textwrap
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTROL_DIR = ROOT / "kaggle_kernels" / "candidate_arc2_koushik_v1_astra_expert"
CONTROL_NOTEBOOK = (
    CONTROL_DIR / "candidate_arc2_koushik_v1_astra_expert.ipynb"
)
CONTROL_SHA256 = (
    "57561747776f4ab647b53a741a38fbaf7fbe18a9222012e05fdc925126272afd"
)
OUTPUT_DIR = (
    ROOT / "kaggle_kernels" / "candidate_arc2_koushik_v1_astra_safe_empty"
)
NOTEBOOK_NAME = "candidate_arc2_koushik_v1_astra_safe_empty.ipynb"
KERNEL_ID = "intoxicatinglips/arc2-koushik-v1-astra-safe-empty"
KERNEL_TITLE = "ARC2 Koushik V1 Astra Safe Empty"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def _patch_finalizer(source: str) -> str:
    anchor = "submission = data.get_submission(decoder.run_selection_algo())\n"
    if source.count(anchor) != 1:
        raise RuntimeError("finalizer selection anchor must occur exactly once")
    insertion = textwrap.dedent(
        r'''
        # Strict no-loss fallback: only fill a vacant attempt_2 sentinel.
        # attempt_1 is never replaced, and every existing attempt_2 is preserved.
        import copy
        safe_empty_count = 0
        vacated_count = 0
        for task_id, task in data.queries.items():
            for index, test_case in enumerate(task["test"]):
                row = submission[task_id][index]
                if row["attempt_2"] == [[0]]:
                    row["attempt_2"] = copy.deepcopy(test_case["input"])
                    safe_empty_count += 1
                if row["attempt_1"] == [[0]]:
                    vacated_count += 1
        '''
    )
    replacement = anchor + insertion
    source = source.replace(anchor, replacement, 1)
    write_anchor = (
        'with open("submission.json", "w") as f:\n'
        "    json.dump(submission, f)\n"
    )
    if source.count(write_anchor) < 1:
        raise RuntimeError("finalizer write anchor missing")
    source = source.replace(
        write_anchor,
        write_anchor
        + (
            'print("safe empty attempt_2 fills:", safe_empty_count, '
            '"remaining attempt_1 sentinels:", vacated_count)\n'
        ),
        1,
    )
    return source


def build(output_dir: Path = OUTPUT_DIR, *, force: bool = False) -> dict:
    if _sha(CONTROL_NOTEBOOK) != CONTROL_SHA256:
        raise RuntimeError("control notebook hash changed")
    paths = {
        "notebook": output_dir / NOTEBOOK_NAME,
        "metadata": output_dir / "kernel-metadata.json",
        "readme": output_dir / "README.md",
        "manifest": output_dir / "candidate_manifest.json",
    }
    if not force and any(path.exists() for path in paths.values()):
        raise RuntimeError(f"output already exists: {output_dir}")
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    if len(notebook["cells"]) != 12:
        raise RuntimeError("control must have 12 cells")
    control_cells = copy.deepcopy(notebook["cells"])
    notebook = copy.deepcopy(notebook)
    notebook["cells"][10]["source"] = _lines(
        _patch_finalizer(_source(control_cells[10]))
    )
    for cell in notebook["cells"]:
        if cell["cell_type"] == "code":
            cell["outputs"] = []
            cell["execution_count"] = None
    metadata = json.loads(
        (CONTROL_DIR / "kernel-metadata.json").read_text(encoding="utf-8")
    )
    metadata.update(
        {
            "id": KERNEL_ID,
            "title": KERNEL_TITLE,
            "code_file": NOTEBOOK_NAME,
            "is_private": True,
        }
    )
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
        "# ARC2 Koushik V1 Astra Safe Empty\n\n"
        "- Control: `candidate_arc2_koushik_v1_astra_expert` v4\n"
        "- Only change: replace a sentinel `attempt_2` with the test input\n"
        "- `attempt_1` and every non-sentinel `attempt_2` are untouched\n"
        "- No model, TTT, decoding, or selection change\n"
        "- This can only fill an otherwise unusable second slot\n"
        "- Push/dev/scoring authorization: NOT GRANTED\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "control": {
            "candidate": str(CONTROL_DIR),
            "kernel": "intoxicatinglips/arc2-koushik-v1-astra-expert",
            "notebook_sha256": CONTROL_SHA256,
        },
        "single_treatment": {
            "name": "strict_no_loss_sentinel_attempt2_fill",
            "changed_cell_indices": [10],
            "attempt_1_frozen": True,
            "only_sentinel_attempt2_changes": True,
            "model_ttt_decode_selection_unchanged": True,
        },
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_after_dev_authorized": False,
        },
    }
    paths["manifest"].write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(json.dumps(build(args.output_dir, force=args.force), indent=2))


if __name__ == "__main__":
    main()
