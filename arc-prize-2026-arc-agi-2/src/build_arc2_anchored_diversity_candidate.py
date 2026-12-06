"""Build the anchored adapter-novelty variant from the verified D4 candidate."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_d4_adapter_diversity_astra"
)
SELECTOR_SOURCE = ROOT / "src" / "arc2_confident_diversity_selector.py"
ANCHORED_SELECTOR_SOURCE = (
    ROOT / "src" / "arc2_anchored_diversity_selector.py"
)
OUTPUT = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_d4_adapter_anchored_astra"
)
OLD_KERNEL_ID = "intoxicatinglips/arc2-d4-adapter-diversity-astra"
OLD_TITLE = "ARC2 D4 Adapter Diversity Astra"
NEW_KERNEL_ID = "intoxicatinglips/arc2-d4-adapter-anchored-astra"
NEW_TITLE = "ARC2 D4 Adapter Anchored Astra"


def _current_anchor_appendix() -> str:
    source = ANCHORED_SELECTOR_SOURCE.read_text(encoding="utf-8")
    start = "# ANCHOR_APPENDIX_START"
    end = "# ANCHOR_APPENDIX_END"
    if source.count(start) != 1 or source.count(end) != 1:
        raise RuntimeError("anchored selector appendix markers missing")
    return source.split(start, 1)[1].split(end, 1)[0].strip() + "\n"


# Build from the executable source that is covered by tests.
ANCHOR_APPENDIX = _current_anchor_appendix()


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", [])
    return "".join(value) if isinstance(value, list) else str(value)


def _lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def _replace_strings(value: Any) -> Any:
    if isinstance(value, str):
        return value.replace(OLD_KERNEL_ID, NEW_KERNEL_ID).replace(
            OLD_TITLE,
            NEW_TITLE,
        )
    if isinstance(value, list):
        return [_replace_strings(item) for item in value]
    if isinstance(value, dict):
        return {key: _replace_strings(item) for key, item in value.items()}
    return value


def transform() -> tuple[dict, dict, dict, dict[str, bool]]:
    notebook = _replace_strings(
        json.loads((TEMPLATE / "source.ipynb").read_text(encoding="utf-8"))
    )
    selector_cells = [
        cell
        for cell in notebook["cells"]
        if cell.get("cell_type") == "code"
        and "def select_output(samples" in _source(cell)
    ]
    if len(selector_cells) != 1:
        raise RuntimeError(
            f"expected one selector cell, found {len(selector_cells)}"
        )
    selector_cell = selector_cells[0]
    selector_source = SELECTOR_SOURCE.read_text(encoding="utf-8").rstrip()
    selector_cell["source"] = [
        "%%writefile arc2_confident_diversity_selector.py\n",
        *_lines(selector_source + "\n\n" + ANCHOR_APPENDIX),
    ]

    finalizer_cells = [
        cell
        for cell in notebook["cells"]
        if cell.get("cell_type") == "code"
        and "select_all(decoder.decoded_results)" in _source(cell)
    ]
    if len(finalizer_cells) != 1:
        raise RuntimeError(
            f"expected one finalizer cell, found {len(finalizer_cells)}"
        )
    finalizer = finalizer_cells[0]
    final_source = _source(finalizer)
    final_source = final_source.replace(
        "from arc2_confident_diversity_selector import select_all",
        "from arc2_confident_diversity_selector import "
        "overlay_anchored_novelty",
    )
    old_selection_block = '''selection, selection_diagnostics = select_all(decoder.decoded_results)
submission = data.get_submission(selection)

# Pin attempt 1 to the primary/base pass even if a future selector changes.
for output_key, samples in decoder.decoded_results.items():
    primary = {
        sample_id: sample
        for sample_id, sample in samples.items()
        if (
            ".p2" not in sample_id.split(".out", 1)[0]
            and ".p3" not in sample_id.split(".out", 1)[0]
        )
    }
    ranked = score_kgmon(primary)
    if ranked:
        task_id, index_text = output_key.rsplit("_", 1)
        index = int(index_text)
        submission[task_id][index]["attempt_1"] = ranked[0].tolist()

baseline_submission = copy.deepcopy(submission)
'''
    new_selection_block = '''qwen_baseline_submission = data.get_submission(
    decoder.run_selection_algo()
)
submission, selection_diagnostics = overlay_anchored_novelty(
    decoder.decoded_results,
    qwen_baseline_submission,
    max_novel_rank=2,
    skip_full_support=True,
)
baseline_submission = copy.deepcopy(submission)
'''
    if old_selection_block not in final_source:
        raise RuntimeError("candidate finalizer selection block not found")
    final_source = final_source.replace(
        old_selection_block,
        new_selection_block,
        1,
    )
    final_source = final_source.replace(
        'sum(info.get("alternate_filled", False) for info in selection_diagnostics.values())',
        'sum(info.get("selected", False) for info in selection_diagnostics.values())',
    )
    final_source = final_source.replace(
        '''with open("qwen_baseline_submission.json", "w") as f:
    json.dump(baseline_submission, f)''',
        '''with open("qwen_baseline_submission.json", "w") as f:
    json.dump(qwen_baseline_submission, f)''',
        1,
    )
    finalizer["source"] = _lines(final_source)

    metadata = _replace_strings(
        json.loads(
            (TEMPLATE / "kernel-metadata.json").read_text(encoding="utf-8")
        )
    )
    manifest = _replace_strings(
        json.loads(
            (TEMPLATE / "candidate_manifest.json").read_text(
                encoding="utf-8"
            )
        )
    )
    source_text = "\n".join(
        _source(cell)
        for cell in notebook["cells"]
        if cell.get("cell_type") == "code"
    )
    checks = {
        "selector_anchor_equals_primary_top1": (
            "_hash(primary_ranked[0]) == _hash(adapter_ranked[0])"
            in source_text
        ),
        "support_gate_uses_primary_top1": (
            "attempt1 = primary_ranked[0] if primary_ranked else base_ranked[0]"
            in source_text
            and "view_support(base_samples, attempt1)" in source_text
        ),
        "unanchored_alternate_rejected": (
            "alternate_rejected_unanchored" in source_text
        ),
        "finalizer_uses_anchored_selector": (
            "overlay_anchored_novelty(" in source_text
            and "qwen_baseline_submission," in source_text
        ),
        "novelty_rank_two_cap": (
            "max_novel_rank=2" in source_text
        ),
        "full_support_attempt2_frozen": (
            "skip_full_support=True" in source_text
        ),
        "attempt1_pinned": (
            "qwen_baseline_submission = data.get_submission("
            in source_text
        ),
        "baseline_selector_preserved": (
            "decoder.run_selection_algo()" in source_text
            and "submission = data.get_submission(selection)"
            not in source_text
        ),
        "astra_attempt2_only": (
            "output[\"attempt_1\"] == baseline_submission" in source_text
        ),
        "kernel_id_exact": metadata.get("id") == NEW_KERNEL_ID,
        "title_exact": metadata.get("title") == NEW_TITLE,
        "adapter_dataset_exact": metadata.get("dataset_sources") == [
            manifest["treatment"]["adapter_dataset"]
        ],
        "old_kernel_absent": OLD_KERNEL_ID
        not in json.dumps(notebook, sort_keys=True),
        "old_title_absent": OLD_TITLE
        not in json.dumps(notebook, sort_keys=True),
    }
    if not all(checks.values()):
        raise RuntimeError(f"anchored candidate construction failed: {checks}")
    manifest["variant"]["kernel_id"] = NEW_KERNEL_ID
    manifest["variant"]["kernel_title"] = NEW_TITLE
    manifest["variant"]["template"] = str(TEMPLATE.resolve())
    manifest["variant"]["selector"] = "anchored adapter novelty"
    manifest["template_construction_checks"] = manifest.get(
        "construction_checks",
        {},
    )
    manifest["construction_checks"] = {
        **manifest.get("construction_checks", {}),
        **checks,
    }
    manifest["evidence"] = {
        "status": "local_variant_built_confirmation_pending",
        "development_cases": {
            "31f7f899_0": {
                "adapter_top1_matches_base_top1": True,
                "truth_adapter_rank": 2,
            },
            "8f3a5a89_0": {
                "adapter_top1_matches_base_top1": True,
                "truth_adapter_rank": 2,
            },
        },
        "novelty_rank_cap": 2,
        "source_proxy_churn": {
            "seed0": {"unrestricted": 9, "rank2": 5},
            "seed1": {"unrestricted": 12, "rank2": 2},
        },
        "confirmation_panel": (
            "research/arc2_adapter_tail_public16/panel_manifest.json"
        ),
        "claim_boundary": (
            "The anchored gate is supported by two development cases and "
            "awaits independent panel confirmation."
        ),
    }
    manifest["authorization"] = {
        "kernel_push_authorized": False,
        "remote_dev_authorized": False,
        "competition_submission_authorized": False,
    }
    return notebook, metadata, manifest, checks


def build(*, force: bool = False) -> dict:
    if OUTPUT.exists() and any(OUTPUT.iterdir()) and not force:
        raise RuntimeError(f"output directory is not empty: {OUTPUT}")
    notebook, metadata, manifest, checks = transform()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    notebook_path = OUTPUT / "source.ipynb"
    metadata_path = OUTPUT / "kernel-metadata.json"
    notebook_path.write_text(
        json.dumps(notebook, indent=1) + "\n",
        encoding="utf-8",
    )
    metadata_path.write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    manifest["candidate"] = str(OUTPUT.resolve())
    manifest["files"] = {
        "notebook": {
            "path": str(notebook_path.resolve()),
            "sha256": _sha(notebook_path),
        },
        "metadata": {
            "path": str(metadata_path.resolve()),
            "sha256": _sha(metadata_path),
        },
    }
    manifest_path = OUTPUT / "candidate_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return {
        "candidate": manifest["candidate"],
        "kernel_id": manifest["kernel_id"],
        "notebook_sha256": manifest["files"]["notebook"]["sha256"],
        "metadata_sha256": manifest["files"]["metadata"]["sha256"],
        "manifest_sha256": _sha(manifest_path),
        "checks": checks,
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            build(force=args.force),
            indent=2,
            sort_keys=True,
        )
    )
