"""Build a tested base/adapter two-pass ARC2 finalist candidate."""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
CONTROL = (
    ROOT
    / "kaggle_kernels"
    / "arc2_woguoat_triple_pass_exact"
    / "source.ipynb"
)
CONTROL_SHA256 = (
    "97b69e53f6642f8f045380f40180773618c879b05dee7f4932822d06efcba3fb"
)
ASTRA = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_astra_expert"
    / "candidate_arc2_koushik_v1_astra_expert.ipynb"
)
SELECTOR = ROOT / "src" / "arc2_confident_diversity_selector.py"
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_adapter_diversity_astra"
)
NOTEBOOK = OUTPUT_DIR / "source.ipynb"
KERNEL_ID = "intoxicatinglips/arc2-adapter-diversity-astra"
KERNEL_TITLE = "ARC2 Adapter Diversity Astra"
ADAPTER_DATASET = (
    "intoxicatinglips/arc2-nabidnur-sft-rot4-r256"
)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


SOLVER_WEIGHT_ANCHOR = r'''
    default_weights = get_peft_model_state_dict(model, adapter_name="default")
    default_weights = {k: v.clone().detach() for k, v in default_weights.items()}
'''

SOLVER_WEIGHT_PATCH = r'''
    default_weights = get_peft_model_state_dict(model, adapter_name="default")
    default_weights = {k: v.clone().detach() for k, v in default_weights.items()}

    global_weights = None
    try:
        from safetensors.torch import load_file
        explicit_adapter = os.getenv("ARC_GLOBAL_ADAPTER_FILE", "")
        if explicit_adapter and os.path.isfile(explicit_adapter):
            adapter_candidates = [explicit_adapter]
        else:
            adapter_candidates = sorted(
                glob.glob("/kaggle/input/**/adapter_model.safetensors",
                          recursive=True)
            )
        adapter_candidates = [
            path for path in adapter_candidates
            if "/arc2-nabidnur-sft-rot4-r256/" in path
        ]
        if adapter_candidates:
            adapter_path = adapter_candidates[0]
            loaded = load_file(adapter_path)
            if set(loaded) == set(default_weights):
                global_weights = {
                    key: value.detach().clone()
                    for key, value in loaded.items()
                }
                print(
                    f"[Rank {rank}] loaded global adapter tensors: "
                    f"{len(global_weights)} from {adapter_path}"
                )
            else:
                print(f"[Rank {rank}] global adapter keys mismatch; fail open")
        else:
            print(f"[Rank {rank}] global adapter mount not found; fail open")
    except Exception as adapter_exc:
        global_weights = None
        print(
            f"[Rank {rank}] global adapter load failed; fail open: "
            f"{adapter_exc!r}"
        )
'''

RESET_ANCHOR = r'''        set_peft_model_state_dict(
            model,
            default_weights.copy(),
            adapter_name="default",
        )
'''

RESET_PATCH = r'''        active_weights = (
            global_weights
            if plan["pass_name"] == "C" and global_weights is not None
            else default_weights
        )
        set_peft_model_state_dict(
            model,
            {key: value.clone() for key, value in active_weights.items()},
            adapter_name="default",
        )
'''

UNCERTAINTY_ANCHOR = r'''    if u["c1"] >= max(6, u["views"] // 2) and u["c1"] >= 2 * u["c2"] + 2:
        return 0.0
'''

UNCERTAINTY_PATCH = r'''    support_ratio = u["c1"] / max(u["views"], 1)
    residual = (
        1.0
        - support_ratio
        + 0.25 * min(u["n_unique"], 4) / 4
    )
    contested = (
        support_ratio * (1.0 - u["c2"] / max(u["c1"], 1))
        if support_ratio >= 0.75
        else 0.0
    )
    return residual + 0.75 * contested
'''

PASS_SEED_ANCHOR = (
    '    "B":  dict(train_seed=17, lora_seed=137, '
    'eval_seed=29, suffix=".p2"),\n'
)

PASS_SEED_PATCH = (
    '    "B":  dict(train_seed=17, lora_seed=137, '
    'eval_seed=29, suffix=".p2"),\n'
    '    "C":  dict(train_seed=1, lora_seed=42, '
    'eval_seed=2, suffix=".p3"),\n'
)

TAIL_ANCHOR = '''    def _pick_tail(self, now):
'''

TAIL_HELPER = '''    @staticmethod
    def adapter_tail_eligible(unc):
        if not unc:
            return False
        for item in unc.values():
            support = item["c1"] / max(item["views"], 1)
            if (
                support >= 0.75
                and item["c2"] > 0
                and item["n_unique"] > 1
            ):
                return True
        return False

    def _pick_tail(self, now):
'''

PASS_CHOICE_ANCHOR = (
    '        pass_name = "A" if best in failed else "B"\n'
)

PASS_CHOICE_PATCH = (
    '        if best in failed:\n'
    '            pass_name = "A"\n'
    '        elif self.adapter_tail_eligible(\n'
    '            self.s["unc"].get(best)\n'
    '        ):\n'
    '            pass_name = "C"\n'
    '        else:\n'
    '            pass_name = "B"\n'
)

DEV_TASK_ANCHOR = (
    '    ARC_COMMIT_TASKS="0934a4d8,36a08778,981571dc,aa4ec2a5",\n'
)

DEV_TASK_PATCH = (
    '    ARC_GLOBAL_ADAPTER_FILE=adapter_file,\n'
    '    ARC_COMMIT_TASKS="31f7f899,8f3a5a89,6e453dd6",\n'
)

ADAPTER_BUNDLE_SHA256 = (
    "e975ff4847fba125b210546ea9090d4466fabab22828dc108eb37b49ac3b8546"
)

DEV_SETUP_ANCHOR = "import subprocess, sys\n"

DEV_IMPORT_BLOCK = r'''import subprocess, sys, os, gzip, glob, hashlib

adapter_file = ""
compressed_adapters = sorted(
    glob.glob("/kaggle/input/**/adapter_model.safetensors.gz",
              recursive=True)
)
compressed_adapters = [
    path for path in compressed_adapters
    if "/arc2-nabidnur-sft-rot4-r256/" in path
]
if compressed_adapters:
    adapter_file = "/tmp/arc2_adapter_model.safetensors"
    if not os.path.isfile(adapter_file):
        temporary = adapter_file + f".{os.getpid()}.tmp"
        digest = hashlib.sha256()
        try:
            with gzip.open(compressed_adapters[0], "rb") as source, \
                    open(temporary, "wb") as destination:
                for chunk in iter(lambda: source.read(8 * 1024 * 1024), b""):
                    digest.update(chunk)
                    destination.write(chunk)
            if digest.hexdigest() != "__ADAPTER_SHA__":
                raise RuntimeError("adapter bundle digest mismatch")
            os.replace(temporary, adapter_file)
            print("Prepared adapter file:", adapter_file)
        except Exception as adapter_bundle_exc:
            adapter_file = ""
            try:
                os.unlink(temporary)
            except OSError:
                pass
            print("Adapter bundle fail-open:",
                  repr(adapter_bundle_exc))
else:
    raw_adapters = sorted(
        glob.glob("/kaggle/input/**/adapter_model.safetensors",
                  recursive=True)
    )
    raw_adapters = [
        path for path in raw_adapters
        if "/arc2-nabidnur-sft-rot4-r256/" in path
    ]
    if raw_adapters and os.path.getsize(raw_adapters[0]) == 1057197744:
        adapter_file = raw_adapters[0]
        print("Using platform-expanded adapter:", adapter_file)
    else:
        print("Adapter bundle not found; solver will fail open")
'''.replace("__ADAPTER_SHA__", ADAPTER_BUNDLE_SHA256)

DEV_SETUP_PATCH = (
    DEV_IMPORT_BLOCK
    + "\n"
)

FINALIZER = r'''import os
import json
import copy
from arc_loader import ArcDataset
from arc_decoder import ArcDecoder, score_kgmon
from arc2_confident_diversity_selector import select_all

data_dir = "/kaggle/input/competitions/arc-prize-2026-arc-agi-2"
if not os.path.isdir(data_dir):
    data_dir = "/kaggle/input/arc-prize-2026-arc-agi-2"

if RERUN:
    data = ArcDataset.from_file(f"{data_dir}/arc-agi_test_challenges.json")
else:
    data = ArcDataset.from_file(f"{data_dir}/arc-agi_evaluation_challenges.json")
    data = data.load_replies(f"{data_dir}/arc-agi_evaluation_solutions.json")

decoder = ArcDecoder(data.split_multi_replies(), n_guesses=2)
decoder.load_decoded_results("/kaggle/inference_outputs")
selection, selection_diagnostics = select_all(decoder.decoded_results)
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
expert_status = "not_run"
try:
    from astra_bridge import run_expert
    expert_task_ids = (
        set(data.keys)
        if RERUN
        else {"0934a4d8", "36a08778", "981571dc", "aa4ec2a5"}
    )
    expert_queries = {
        key: data.queries[key]
        for key in expert_task_ids
        if key in data.queries
    }
    submission, expert_diagnostics = run_expert(
        expert_queries,
        copy.deepcopy(submission),
        promote=True,
        time_budget_seconds=300,
    )
    for task_id, outputs in baseline_submission.items():
        for index, output in enumerate(outputs):
            assert submission[task_id][index]["attempt_1"] == output["attempt_1"]
    expert_status = "ok"
    with open("astra_expert_diagnostics.json", "w") as f:
        json.dump(expert_diagnostics, f, indent=2)
except Exception as expert_exc:
    submission = baseline_submission
    expert_status = f"fail_open:{type(expert_exc).__name__}:{expert_exc}"
    print("*** Astra expert fail-open:", expert_status)

for task_id, outputs in submission.items():
    assert len(outputs) == len(baseline_submission[task_id])
    for index, output in enumerate(outputs):
        assert output["attempt_1"] == baseline_submission[task_id][index]["attempt_1"]
        for name in ("attempt_1", "attempt_2"):
            grid = output[name]
            assert isinstance(grid, list)
            assert grid and isinstance(grid[0], list)
            assert 1 <= len(grid) <= 30
            assert 1 <= len(grid[0]) <= 30
            assert all(
                len(row) == len(grid[0])
                and all(isinstance(value, int) and 0 <= value <= 9 for value in row)
                for row in grid
            )

with open("selection_diagnostics.json", "w") as f:
    json.dump(selection_diagnostics, f, indent=2)
with open("qwen_baseline_submission.json", "w") as f:
    json.dump(baseline_submission, f)
with open("submission.json", "w") as f:
    json.dump(submission, f)
print(
    "tasks in submission:", len(submission),
    "diversity filled:",
    sum(info.get("alternate_filled", False) for info in selection_diagnostics.values()),
    "expert status:", expert_status,
)

if not RERUN:
    try:
        submission["_diagnostic_only"] = data.validate_submission(submission)
        print("*** Reload score:", submission.pop("_diagnostic_only"))
    except Exception as benchmark_exc:
        submission.pop("_diagnostic_only", None)
        print("benchmark failed:", repr(benchmark_exc))
'''


def _selector_cell() -> dict[str, Any]:
    body = SELECTOR.read_text(encoding="utf-8")
    compile(body, "<confident-diversity-selector>", "exec")
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": _lines(
            "%%writefile arc2_confident_diversity_selector.py\n" + body
        ),
    }


def _patch_solver(source: str) -> str:
    if source.count(SOLVER_WEIGHT_ANCHOR) != 1:
        raise RuntimeError("cannot locate solver weight anchor")
    source = source.replace(
        SOLVER_WEIGHT_ANCHOR,
        SOLVER_WEIGHT_PATCH,
        1,
    )
    if source.count(RESET_ANCHOR) != 1:
        raise RuntimeError("cannot locate solver reset anchor")
    source = source.replace(RESET_ANCHOR, RESET_PATCH, 1)
    return source


def _patch_scheduler(source: str) -> str:
    if source.count(UNCERTAINTY_ANCHOR) != 1:
        raise RuntimeError("cannot locate uncertainty anchor")
    source = source.replace(UNCERTAINTY_ANCHOR, UNCERTAINTY_PATCH, 1)
    if source.count(PASS_SEED_ANCHOR) != 1:
        raise RuntimeError("cannot locate pass seed anchor")
    source = source.replace(PASS_SEED_ANCHOR, PASS_SEED_PATCH, 1)
    if source.count(TAIL_ANCHOR) != 1:
        raise RuntimeError("cannot locate tail anchor")
    source = source.replace(TAIL_ANCHOR, TAIL_HELPER, 1)
    if source.count(PASS_CHOICE_ANCHOR) != 1:
        raise RuntimeError("cannot locate tail pass choice")
    return source.replace(PASS_CHOICE_ANCHOR, PASS_CHOICE_PATCH, 1)


def build_notebook() -> tuple[dict[str, Any], dict[str, bool]]:
    if _sha(CONTROL) != CONTROL_SHA256:
        raise RuntimeError("control source hash changed")
    control = json.loads(CONTROL.read_text(encoding="utf-8"))
    astra = json.loads(ASTRA.read_text(encoding="utf-8"))
    if len(control["cells"]) != 11 or len(astra["cells"]) != 12:
        raise RuntimeError("unexpected source cell layouts")
    candidate = copy.deepcopy(control)
    candidate["cells"][5]["source"] = _lines(
        _patch_scheduler(_source(candidate["cells"][5]))
    )
    candidate["cells"][6]["source"] = _lines(
        _patch_solver(_source(candidate["cells"][6]))
    )
    astra_cells = [
        copy.deepcopy(astra["cells"][index])
        for index in (7, 8, 9)
    ]
    candidate["cells"][9:9] = astra_cells
    candidate["cells"].insert(12, _selector_cell())
    candidate["cells"][13]["source"] = _lines(FINALIZER)
    dev_source = _source(candidate["cells"][8])
    if dev_source.count(DEV_SETUP_ANCHOR) != 1:
        raise RuntimeError("cannot locate dev setup anchor")
    dev_source = dev_source.replace(
        DEV_SETUP_ANCHOR,
        DEV_SETUP_PATCH,
        1,
    )
    if dev_source.count(DEV_TASK_ANCHOR) != 1:
        raise RuntimeError("cannot locate dev task anchor")
    candidate["cells"][8]["source"] = _lines(
        dev_source.replace(DEV_TASK_ANCHOR, DEV_TASK_PATCH, 1)
    )
    compile(_source(candidate["cells"][8]), "<adapter-dev-setup>", "exec")
    for index, name in ((5, "arc_sched.py"), (6, "arc_solver.py")):
        body = _source(candidate["cells"][index]).partition("\n")[2]
        compile(body, name, "exec")
    compile(FINALIZER, "<finalizer>", "exec")
    for cell in candidate["cells"]:
        if cell["cell_type"] == "code":
            cell["outputs"] = []
            cell["execution_count"] = None
    checks = {
        "cell_count_15": len(candidate["cells"]) == 15,
        "dev_setup_syntax_and_env_order": (
            "env = dict(\n    os.environ,\n"
            in _source(candidate["cells"][8])
            and "ARC_GLOBAL_ADAPTER_FILE=adapter_file"
            in _source(candidate["cells"][8])
        ),
        "base_global_weights_present": (
            "global_weights" in _source(candidate["cells"][6])
            and "base_weights =" not in _source(candidate["cells"][6])
        ),
        "pass_c_adapter_selected": (
            'plan["pass_name"] == "C"' in _source(candidate["cells"][6])
        ),
        "residual_uncertainty_not_settled": (
            'support_ratio = u["c1"] / max(u["views"], 1)'
            in _source(candidate["cells"][5])
            and "0.75 * contested" in _source(candidate["cells"][5])
        ),
        "adapter_pass_matches_observed_a_seeds": (
            'train_seed=1, lora_seed=42, eval_seed=2, suffix=".p3"'
            in _source(candidate["cells"][5])
        ),
        "base_tail_preserved": (
            'train_seed=17, lora_seed=137, eval_seed=29, suffix=".p2"'
            in _source(candidate["cells"][5])
        ),
        "dev_panel_exercises_diversity": (
            DEV_TASK_PATCH in _source(candidate["cells"][8])
        ),
        "adapter_bundle_predecompressed_once": (
            "adapter_model.safetensors.gz" in _source(candidate["cells"][8])
            and "ARC_GLOBAL_ADAPTER_FILE=adapter_file"
            in _source(candidate["cells"][8])
        ),
        "adapter_bundle_digest_pinned": (
            ADAPTER_BUNDLE_SHA256 in _source(candidate["cells"][8])
            and "ARC_GLOBAL_ADAPTER_FILE" in _source(candidate["cells"][6])
        ),
        "adapter_platform_expansion_fallback": (
            "Using platform-expanded adapter"
            in _source(candidate["cells"][8])
            and "1057197744" in _source(candidate["cells"][8])
        ),
        "selector_module_present": (
            "def select_all(" in _source(candidate["cells"][12])
        ),
        "attempt1_pinned": (
            "score_kgmon(primary)" in _source(candidate["cells"][13])
        ),
        "astra_attempt2_only": (
            "expert_task_ids" in _source(candidate["cells"][13])
        ),
        "fail_open_adapter_load": (
            "global adapter load failed; fail open"
            in _source(candidate["cells"][6])
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(f"candidate construction failed: {checks}")
    return candidate, checks


def build(*, write: bool = False) -> dict[str, Any]:
    notebook, checks = build_notebook()
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(OUTPUT_DIR),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "control": {
            "path": str(CONTROL),
            "sha256": CONTROL_SHA256,
            "public_score": 31.94,
        },
        "treatment": {
            "base_main_pass": True,
            "base_uncertain_tail_pass": True,
            "adapter_confident_contested_tail": True,
            "adapter_dataset": ADAPTER_DATASET,
            "attempt1_frozen": True,
            "confident_novelty_attempt2": True,
            "astra_fail_open_attempt2_only": True,
        },
        "evidence": {
            "eight_task_control_score": 22.916666666666664,
            "eight_task_adapter_score": 35.41666666666667,
            "eight_task_gained": ["31f7f899_0"],
            "eight_task_lost": [],
            "independent_confirmation": (
                "research/ARC2_ADAPTER_CONFIDENT_NOVELTY_EVAL16_20261101.json"
            ),
        },
        "construction_checks": checks,
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
    }
    if write:
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        (OUTPUT_DIR / "source.ipynb").write_text(
            json.dumps(notebook, indent=1) + "\n",
            encoding="utf-8",
        )
        metadata = {
            "id": KERNEL_ID,
            "title": KERNEL_TITLE,
            "code_file": "source.ipynb",
            "language": "python",
            "kernel_type": "notebook",
            "is_private": True,
            "enable_gpu": True,
            "enable_tpu": False,
            "enable_internet": False,
            "keywords": ["gpu"],
            "dataset_sources": [ADAPTER_DATASET],
            "kernel_sources": ["sorokin/pip-install-unsloth-flash-patch"],
            "competition_sources": ["arc-prize-2026-arc-agi-2"],
            "model_sources": [
                "sorokin/qwen3_4b_grids15_sft139/Transformers/bfloat16/1"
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
        manifest["files"] = {
            "notebook": {
                "path": str(OUTPUT_DIR / "source.ipynb"),
                "sha256": _sha(OUTPUT_DIR / "source.ipynb"),
            },
            "metadata": {
                "path": str(OUTPUT_DIR / "kernel-metadata.json"),
                "sha256": _sha(OUTPUT_DIR / "kernel-metadata.json"),
            },
        }
        (OUTPUT_DIR / "candidate_manifest.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    return manifest


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    print(json.dumps(build(write=args.write), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
