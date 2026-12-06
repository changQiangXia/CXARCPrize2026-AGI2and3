"""Add the consensus selector on top of the Koushik+Astra treatment."""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
CONTROL_DIR = (
    ROOT / "kaggle_kernels" / "candidate_arc2_koushik_v1_astra_expert"
)
CONTROL_NOTEBOOK = (
    CONTROL_DIR / "candidate_arc2_koushik_v1_astra_expert.ipynb"
)
CONTROL_SHA256 = (
    "57561747776f4ab647b53a741a38fbaf7fbe18a9222012e05fdc925126272afd"
)
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_consensus_astra_expert"
)
NOTEBOOK_NAME = "candidate_arc2_koushik_v1_consensus_astra_expert.ipynb"
KERNEL_ID = "intoxicatinglips/arc2-koushik-v1-consensus-astra-expert"
KERNEL_TITLE = "ARC2 Koushik V1 Consensus Astra Expert"
DECODER_CELL = 3
FINALIZER_CELL = 10


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def _decoder_source(original: str) -> str:
    anchor = (
        "def score_kgmon(guesses):\n"
        "    return score_sum(guesses, getter_kgmon)\n"
    )
    if original.count(anchor) != 1:
        raise RuntimeError("cannot locate score_kgmon anchor")
    addition = (
        anchor
        + "\n"
        + "def score_consensus_probmul(guesses):\n"
        + "    \"\"\"Preserve agreed kgmon order; use probmul on top-1 disagreement.\"\"\"\n"
        + "    kgmon = score_kgmon(guesses)\n"
        + "    probmul = score_full_probmul_3(guesses)\n"
        + "    if not kgmon:\n"
        + "        return probmul\n"
        + "    if not probmul:\n"
        + "        return kgmon\n"
        + "    if np.array_equal(np.asarray(kgmon[0]), np.asarray(probmul[0])):\n"
        + "        return kgmon\n"
        + "    return probmul\n"
    )
    return original.replace(anchor, addition, 1)


def _finalizer_source(original: str) -> str:
    import_anchor = "from arc_decoder import ArcDecoder\n"
    if original.count(import_anchor) != 1:
        raise RuntimeError("cannot locate arc_decoder import")
    original = original.replace(
        import_anchor,
        (
            "from arc_decoder import (\n"
            "    ArcDecoder,\n"
            "    score_consensus_probmul,\n"
            ")\n"
        ),
        1,
    )
    selection_anchor = (
        "submission = data.get_submission(decoder.run_selection_algo())\n"
    )
    if original.count(selection_anchor) != 1:
        raise RuntimeError("cannot locate selection call")
    return original.replace(
        selection_anchor,
        (
            "submission = data.get_submission(\n"
            "    decoder.run_selection_algo(score_consensus_probmul)\n"
            ")\n"
        ),
        1,
    )


def build_notebook() -> dict[str, Any]:
    if _sha(CONTROL_NOTEBOOK) != CONTROL_SHA256:
        raise RuntimeError(f"control hash changed: {_sha(CONTROL_NOTEBOOK)}")
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    cells[DECODER_CELL]["source"] = _lines(
        _decoder_source(_source(cells[DECODER_CELL]))
    )
    cells[FINALIZER_CELL]["source"] = _lines(
        _finalizer_source(_source(cells[FINALIZER_CELL]))
    )
    notebook["cells"] = cells
    return notebook


def build_metadata() -> dict[str, Any]:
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
    control = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    notebook = build_notebook()
    if len(notebook["cells"]) != len(control["cells"]):
        raise RuntimeError("candidate must preserve control cell count")
    for index in range(len(control["cells"])):
        if index in {DECODER_CELL, FINALIZER_CELL}:
            continue
        if _source(notebook["cells"][index]) != _source(
            control["cells"][index]
        ):
            raise RuntimeError(f"unexpected control change at cell {index}")
    output_dir.mkdir(parents=True, exist_ok=True)
    paths["notebook"].write_text(
        json.dumps(notebook, ensure_ascii=False),
        encoding="utf-8",
    )
    paths["metadata"].write_text(
        json.dumps(build_metadata(), indent=2) + "\n",
        encoding="utf-8",
    )
    paths["readme"].write_text(
        "# ARC2 Koushik V1 Consensus Astra Expert\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control: `candidate_arc2_koushik_v1_astra_expert`\n"
        "- Treatment: zero-compute selector agreement gate\n"
        "- Agreed top-1: preserve kgmon top-2\n"
        "- Disagreed top-1: use full-probmul top-2\n"
        "- Astra expert remains attempt-2-only after selection\n"
        "- Local two-seed audit: mean `+0.4167` point, zero losses\n"
        "- Exact serial local TTT panel: selector neutral, 0 gained / 0 lost\n"
        "- Promotion status: shadow only\n"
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
        "promotion_status": "shadow_only",
        "selector_treatment": {
            "name": "consensus_probmul",
            "module": "score_consensus_probmul",
            "agreed_top1": "kgmon",
            "disagreed_top1": "full_probmul",
            "extra_compute": "none",
            "local_audit": "research/ARC2_CONSENSUS_SELECTOR_AUDIT_20261030.json",
            "seed_scores": {
                "0": {
                    "kgmon": 28.47222222222222,
                    "consensus": 28.47222222222222,
                },
                "1": {
                    "kgmon": 26.527777777777775,
                    "consensus": 27.361111111111107,
                },
            },
            "local_lost_outputs": [],
            "exact_local_ttt_panel": {
                "tasks": [
                    "6e453dd6",
                    "53fb4810",
                    "b5ca7ac4",
                ],
                "top1_disagreements": [],
                "gained": [],
                "lost": [],
                "kgmon_solved": [
                    "6e453dd6_0",
                    "53fb4810_0",
                ],
                "consensus_solved": [
                    "6e453dd6_0",
                    "53fb4810_0",
                ],
                "decision": "neutral",
                "audit": "research/ARC2_CONSENSUS_TTT_PANEL_20261030.json",
            },
        },
        "astra_stack": {
            "retained": True,
            "seed_scores": {
                "0": {
                    "kgmon": 29.305555555555554,
                    "consensus": 29.305555555555554,
                },
                "1": {
                    "kgmon": 27.361111111111107,
                    "consensus": 28.194444444444446,
                },
            },
            "local_lost_outputs": [],
        },
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_after_dev_authorized": False,
        },
        "files": {
            name: {
                "path": str(path),
                "sha256": _sha(path),
                "bytes": path.stat().st_size,
            }
            for name, path in paths.items()
            if name != "manifest" and path.exists()
        },
    }
    paths["manifest"].write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            build(args.output_dir, force=args.force),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
