"""Build Astra plus a lossless demonstration-exact-rule slot filler."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import textwrap
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
BASE_DIR = ROOT / "kaggle_kernels" / "candidate_arc2_koushik_v1_astra_expert"
BASE_NOTEBOOK = BASE_DIR / "candidate_arc2_koushik_v1_astra_expert.ipynb"
BASE_SHA256 = "57561747776f4ab647b53a741a38fbaf7fbe18a9222012e05fdc925126272afd"
RULES_SOURCE = (
    ROOT
    / "research"
    / "public_refresh_20261101"
    / "trm_source_cd"
    / "merge_agreement.py"
)
RULES_SHA256 = "647aaec3ff85863e174095074a9b068b9e99875394727a2f426586b0458d6c12"
OVERLAY_SOURCE = ROOT / "src" / "arc2_exact_rule_safe_overlay.py"
OUTPUT_DIR = (
    ROOT / "kaggle_kernels" / "candidate_arc2_koushik_v1_exact_rules_safe"
)
NOTEBOOK_NAME = "candidate_arc2_koushik_v1_exact_rules_safe.ipynb"
KERNEL_ID = "intoxicatinglips/arc2-koushik-v1-exact-rules-safe"
KERNEL_TITLE = "ARC2 Koushik V1 Exact Rules Safe"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def _portable_overlay_source() -> str:
    source = OVERLAY_SOURCE.read_text(encoding="utf-8")
    local_preamble = (
        'ROOT = Path(__file__).resolve().parents[1]\n'
        'SOURCE = ROOT / "research" / "public_refresh_20261101" / "trm_source_cd"\n'
        "sys.path.insert(0, str(SOURCE))\n\n"
    )
    if source.count(local_preamble) != 1:
        raise RuntimeError("cannot locate local overlay path preamble")
    return source.replace(local_preamble, "", 1)


def _finalizer(original: str) -> str:
    anchor = (
        '    print("*** Astra expert fail-open:", expert_status)\n\n\n'
        "if not rerun_mode:\n"
    )
    if original.count(anchor) != 1:
        raise RuntimeError("cannot locate Astra-to-benchmark boundary")
    extension = (
        '    print("*** Astra expert fail-open:", expert_status)\n\n'
        + textwrap.dedent(
            """
            # Lossless exact-rule overlay: attempt 1 is immutable and attempt 2 is only
            # filled when the two Qwen attempts are identical or either is a placeholder.
            exact_rule_before = copy.deepcopy(submission)
            exact_rule_summary = {}
            exact_rule_status = "not_run"
            try:
                from arc2_exact_rule_safe_overlay import apply_safe_rules
                submission, exact_rule_summary = apply_safe_rules(
                    data.queries,
                    exact_rule_before,
                    task_ids=set(data.keys),
                )
                assert set(submission) == set(exact_rule_before)
                for task_id in exact_rule_before:
                    assert len(submission[task_id]) == len(exact_rule_before[task_id])
                    for after, before in zip(
                        submission[task_id], exact_rule_before[task_id]
                    ):
                        assert after["attempt_1"] == before["attempt_1"]
                        for name in ("attempt_1", "attempt_2"):
                            grid = after[name]
                            assert isinstance(grid, list)
                            assert grid and isinstance(grid[0], list)
                            assert 1 <= len(grid) <= 30
                            assert 1 <= len(grid[0]) <= 30
                            assert all(
                                len(row) == len(grid[0])
                                and all(
                                    isinstance(value, int) and 0 <= value <= 9
                                    for value in row
                                )
                                for row in grid
                            )
                exact_rule_status = (
                    f"ok:{exact_rule_summary.get('activated_count', 0)}"
                )
                with open("exact_rule_summary.json", "w") as f:
                    json.dump(exact_rule_summary, f, indent=2)
                with open("submission_before_exact_rules.json", "w") as f:
                    json.dump(exact_rule_before, f)
            except Exception as exact_rule_exc:
                submission = exact_rule_before
                exact_rule_status = (
                    "fail_open:"
                    f"{type(exact_rule_exc).__name__}:{exact_rule_exc}"
                )
                print("*** Exact-rule overlay fail-open:", exact_rule_status)
            with open("submission.json", "w") as f:
                json.dump(submission, f)


            if not rerun_mode:
            """
        )
    )
    return original.replace(anchor, extension, 1)


def build_notebook() -> dict[str, Any]:
    if _sha(BASE_NOTEBOOK) != BASE_SHA256:
        raise RuntimeError(f"base notebook hash changed: {_sha(BASE_NOTEBOOK)}")
    if _sha(RULES_SOURCE) != RULES_SHA256:
        raise RuntimeError(f"rule source hash changed: {_sha(RULES_SOURCE)}")
    notebook = json.loads(BASE_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    finalizer_indices = [
        index
        for index, cell in enumerate(cells)
        if "decoder.load_decoded_results" in _source(cell)
    ]
    if len(finalizer_indices) != 1:
        raise RuntimeError(
            f"expected one finalizer cell, found {len(finalizer_indices)}"
        )
    finalizer_index = finalizer_indices[0]
    cells[finalizer_index]["source"] = _lines(
        _finalizer(_source(cells[finalizer_index]))
    )
    rules_text = RULES_SOURCE.read_text(encoding="utf-8")
    overlay_text = _portable_overlay_source()
    insertion = [
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": _lines("%%writefile merge_agreement.py\n" + rules_text),
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": _lines(
                "%%writefile arc2_exact_rule_safe_overlay.py\n" + overlay_text
            ),
        },
    ]
    notebook["cells"] = (
        cells[:finalizer_index] + insertion + cells[finalizer_index:]
    )
    return notebook


def build_metadata() -> dict[str, Any]:
    metadata = json.loads(
        (BASE_DIR / "kernel-metadata.json").read_text(encoding="utf-8")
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


def build(output_dir: Path = OUTPUT_DIR, *, force: bool = False) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    paths = {
        "notebook": output_dir / NOTEBOOK_NAME,
        "metadata": output_dir / "kernel-metadata.json",
        "readme": output_dir / "README.md",
        "manifest": output_dir / "candidate_manifest.json",
    }
    if not force and any(path.exists() for path in paths.values()):
        raise RuntimeError(f"output already exists: {output_dir}")
    notebook = build_notebook()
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
        "# ARC2 Koushik V1 Exact Rules Safe\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Base: Koushik v1 + Astra expert\n"
        "- Treatment: audited demonstration-exact CPU rules\n"
        "- `attempt_1` is immutable\n"
        "- Rules may only fill duplicate or placeholder `attempt_2` slots\n"
        "- All rules must reproduce every demonstration exactly\n"
        "- The one noisy `near2:` rule is excluded\n"
        "- Fail-open on any rule or schema error\n"
        "- Rule source: public ARC 2026 source bundle, MIT-0\n"
        "- Remote dev/scoring authorization: NOT GRANTED\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "base": {
            "candidate": str(BASE_DIR),
            "notebook_sha256": BASE_SHA256,
            "public_score": 33.89,
        },
        "single_treatment": {
            "name": "safe_demonstration_exact_rule_attempt2_fill",
            "rule_source_sha256": RULES_SHA256,
            "rule_source_license": "MIT-0",
            "rule_source": (
                "christopherdaleman/arc-proof-search-trm-2026-source "
                "merge_agreement.py"
            ),
            "attempt_1_frozen": True,
            "eligible_slots": (
                "attempt_1 == attempt_2 or either attempt is [[0]]"
            ),
            "near2_rule_excluded": True,
            "fail_open": True,
        },
        "local_evidence": {
            "placeholder_test_outputs": 259,
            "placeholder_unambiguous_rule_outputs": 68,
            "placeholder_rule_precision": 1.0,
            "public_evaluation_rule_activations": 0,
            "claim_boundary": (
                "The local test challenge is a public training-task placeholder. "
                "Its 68/68 checks validate the implementation and precision; they "
                "do not estimate hidden-test coverage."
            ),
        },
        "authorization": {
            "push": False,
            "dev": False,
            "scoring": False,
        },
    }
    paths["manifest"].write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return {
        "candidate": str(output_dir),
        "notebook_sha256": _sha(paths["notebook"]),
        "metadata_sha256": _sha(paths["metadata"]),
        "manifest": manifest,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(json.dumps(build(args.output_dir, force=args.force), indent=2))


if __name__ == "__main__":
    main()
