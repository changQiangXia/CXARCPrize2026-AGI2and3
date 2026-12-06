"""Build the exact 31.94 triple-pass source plus q=0.4 rank fusion."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTROL_DIR = ROOT / "kaggle_kernels" / "arc2_woguoat_triple_pass_exact"
CONTROL = CONTROL_DIR / "source.ipynb"
OUTPUT_DIR = ROOT / "kaggle_kernels" / "arc2_woguoat_triple_pass_rank_fused"
OUTPUT = OUTPUT_DIR / "source.ipynb"
CONTROL_SHA256 = (
    "97b69e53f6642f8f045380f40180773618c879b05dee7f4932822d06efcba3fb"
)

MODULE_HELPERS = '''

def ranked_kgmon(guesses):
    grouped = {}
    for guess in guesses.values():
        key = hashable(guess["solution"])
        grouped.setdefault(
            key, {"solution": guess["solution"], "guesses": []}
        )["guesses"].append(guess)
    ranked = [
        (getter_kgmon(group["guesses"]), group["solution"])
        for group in grouped.values()
    ]
    ranked.sort(
        key=lambda item: (
            -float(item[0]),
            tuple(map(tuple, item[1])),
        )
    )
    return ranked


def _append_unique_grid(chosen, solution, limit):
    if any(np.array_equal(existing, solution) for existing in chosen):
        return chosen
    if len(chosen) < limit:
        return chosen + [solution]
    return chosen
'''

METHOD_HELPERS = '''
    @staticmethod
    def split_passes(decoded_results):
        primary = {}
        secondary = {}
        for output_key, samples in decoded_results.items():
            primary_samples = {
                sample_id: sample
                for sample_id, sample in samples.items()
                if ".p2" not in sample_id.split(".out", 1)[0]
            }
            secondary_samples = {
                sample_id: sample
                for sample_id, sample in samples.items()
                if ".p2" in sample_id.split(".out", 1)[0]
            }
            if primary_samples:
                primary[output_key] = primary_samples
            if secondary_samples:
                secondary[output_key] = secondary_samples
        return primary, secondary

    def run_rank_fusion_selection_algo(self, quantile=0.4):
        """Rerank only low-confidence outputs with cross-pass rank votes."""
        primary, secondary = self.split_passes(self.decoded_results)
        primary_ranked = {
            output_key: ranked_kgmon(samples)
            for output_key, samples in primary.items()
        }
        secondary_ranked = {
            output_key: ranked_kgmon(samples)
            for output_key, samples in secondary.items()
        }
        confidences = [
            ranked[0][0]
            for ranked in primary_ranked.values()
            if ranked
        ]
        threshold = (
            float(np.quantile(confidences, quantile))
            if confidences
            else float("-inf")
        )

        selected = {}
        for output_key in sorted(set(primary) | set(secondary)):
            base = primary_ranked.get(output_key, [])
            alternate = secondary_ranked.get(output_key, [])
            if base and base[0][0] > threshold:
                selected[output_key] = [
                    solution for _, solution in base[: self.n_guesses]
                ]
                continue

            fused = {}
            for ranked in (base, alternate):
                for rank, (_, solution) in enumerate(ranked[:6], start=1):
                    key = hashable(solution)
                    entry = fused.setdefault(
                        key,
                        {
                            "solution": solution,
                            "top_votes": 0,
                            "best_reciprocal_rank": 0.0,
                        },
                    )
                    entry["top_votes"] += int(rank == 1)
                    entry["best_reciprocal_rank"] = max(
                        entry["best_reciprocal_rank"], 1.0 / rank
                    )
            ordered = sorted(
                fused.values(),
                key=lambda entry: (
                    -entry["top_votes"],
                    -entry["best_reciprocal_rank"],
                    hashable(entry["solution"]),
                ),
            )
            chosen = [
                entry["solution"] for entry in ordered[: self.n_guesses]
            ]
            if len(chosen) < self.n_guesses:
                for ranked in (base, alternate):
                    for _, solution in ranked:
                        chosen = _append_unique_grid(
                            chosen, solution, self.n_guesses
                        )
                        if len(chosen) == self.n_guesses:
                            break
                    if len(chosen) == self.n_guesses:
                        break
            selected[output_key] = chosen
        return selected
'''


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict) -> str:
    return "".join(cell.get("source", []))


def build_notebook(control: dict) -> tuple[dict, dict]:
    if len(control["cells"]) != 11:
        raise RuntimeError("control must have 11 cells")
    treatment = copy.deepcopy(control)
    decoder_cell = treatment["cells"][4]
    decoder_source = _source(decoder_cell)
    if not decoder_source.startswith("%%writefile arc_decoder.py"):
        raise RuntimeError("unexpected decoder cell")
    helper_marker = "\nselection_algorithms = ["
    if decoder_source.count(helper_marker) != 1:
        raise RuntimeError("decoder module marker changed")
    decoder_source = decoder_source.replace(
        helper_marker,
        MODULE_HELPERS.rstrip() + helper_marker,
        1,
    )
    method_marker = "\n    def benchmark_selection_algos(self):"
    if decoder_source.count(method_marker) != 1:
        raise RuntimeError("decoder method marker changed")
    decoder_source = decoder_source.replace(
        method_marker,
        METHOD_HELPERS.rstrip() + method_marker,
        1,
    )
    decoder_cell["source"] = decoder_source.splitlines(keepends=True)

    finalizer = treatment["cells"][9]
    finalizer_source = _source(finalizer)
    old = "submission = data.get_submission(decoder.run_selection_algo())"
    new = (
        "submission = data.get_submission("
        "decoder.run_rank_fusion_selection_algo(quantile=0.4))"
    )
    if finalizer_source.count(old) != 1:
        raise RuntimeError("final selection marker changed")
    finalizer["source"] = finalizer_source.replace(
        old,
        new,
        1,
    ).splitlines(keepends=True)
    for cell in treatment["cells"]:
        if cell["cell_type"] == "code":
            cell["outputs"] = []
            cell["execution_count"] = None
    unchanged = [
        index
        for index, (before, after) in enumerate(
            zip(control["cells"], treatment["cells"], strict=True)
        )
        if _source(before) != _source(after)
    ]
    if unchanged != [4, 9]:
        raise RuntimeError(f"unexpected changed cells: {unchanged}")
    return treatment, {
        "changed_cells": unchanged,
        "decoder_helpers_installed": (
            "def ranked_kgmon" in decoder_source
            and "def split_passes" in decoder_source
            and "def run_rank_fusion_selection_algo" in decoder_source
        ),
        "single_selection_change": finalizer_source.count(old) == 1,
    }


def build() -> dict:
    if _sha256(CONTROL) != CONTROL_SHA256:
        raise RuntimeError("control source hash changed")
    control = json.loads(CONTROL.read_text(encoding="utf-8"))
    treatment, patch_audit = build_notebook(control)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps(treatment, indent=1) + "\n",
        encoding="utf-8",
    )
    metadata = {
        "id": "intoxicatinglips/arc2-woguoat-triple-pass-rank-fused",
        "title": "ARC2 Woguoat Triple Pass Rank Fused",
        "code_file": "source.ipynb",
        "language": "python",
        "kernel_type": "notebook",
        "is_private": True,
        "enable_gpu": True,
        "enable_tpu": False,
        "enable_internet": False,
        "keywords": ["gpu"],
        "dataset_sources": [],
        "kernel_sources": ["sorokin/pip-install-unsloth-flash-patch"],
        "competition_sources": ["arc-prize-2026-arc-agi-2"],
        "model_sources": [
            "sorokin/qwen3_4b_grids15_sft139/"
            "Transformers/bfloat16/1"
        ],
        "docker_image": (
            "gcr.io/kaggle-private-byod/python@sha256:"
            "320043e14c68293f1c946585b9257123385205a58af4b94b17d31868cae4e868"
        ),
        "machine_shape": "NvidiaL4",
    }
    (OUTPUT_DIR / "kernel-metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    (OUTPUT_DIR / "README.md").write_text(
        "# ARC2 Woguoat Triple Pass Rank Fused\n\n"
        "Private single-variable treatment over the exact verified `31.94` "
        "triple-pass source.\n\n"
        "- Control: `arc2_woguoat_triple_pass_exact`\n"
        "- Changed cells: `[4, 9]`\n"
        "- Cell 4: add Pass A/`.p2` splitting and frozen q=0.4 rank fusion\n"
        "- Cell 9: replace global KGMon selection with rank fusion\n"
        "- Model, scheduler, TTT, DFS, pass allocation, and submission "
        "writer remain exact\n\n"
        "No push, dev, or scoring authorization is created by this build.\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "control": str(CONTROL_DIR),
        "control_sha256": CONTROL_SHA256,
        "treatment": str(OUTPUT_DIR),
        "treatment_sha256": _sha256(OUTPUT),
        "public_control_score": 31.94,
        "changed_cells": patch_audit["changed_cells"],
        "patch_audit": patch_audit,
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
    }
    (OUTPUT_DIR / "candidate_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


if __name__ == "__main__":
    print(json.dumps(build(), indent=2, sort_keys=True))
