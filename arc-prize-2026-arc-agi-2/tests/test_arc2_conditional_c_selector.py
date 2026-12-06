from __future__ import annotations

import importlib.util
import bz2
import json
import pickle
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_conditional_c"
    / "candidate_arc2_koushik_v1_conditional_c.ipynb"
)


def _load_decoder(tmp_path):
    notebook = json.loads(NOTEBOOK.read_text())
    source = "".join(notebook["cells"][3]["source"])
    body = source.split("\n", 1)[1]
    path = tmp_path / "arc_decoder.py"
    path.write_text(body)
    spec = importlib.util.spec_from_file_location(
        "conditional_c_arc_decoder",
        path,
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _sample(solution, score):
    return {
        "solution": np.asarray(solution),
        "beam_score": 0.0,
        "score_aug": [1.0 - score] * 8,
    }


def test_low_confidence_uses_stronger_whole_tail_pass(tmp_path):
    module = _load_decoder(tmp_path)
    decoder = module.ArcDecoder(None, 2)
    decoder.decoded_results = {
        "task_0": {
            "task_0.view.out0": _sample([[1]], -1.0),
            "task_0.view2.out0": _sample([[2]], -2.0),
            "task_0.tail.p3.out0": _sample([[3]], 1.0),
            "task_0.tail2.p3.out0": _sample([[4]], 0.0),
        }
    }
    selected = decoder.run_gated_pass_selection_algo(quantile=0.4)
    assert [grid.tolist() for grid in selected["task_0"]] == [[[3]], [[4]]]


def test_confident_output_keeps_primary_top_two(tmp_path):
    module = _load_decoder(tmp_path)
    decoder = module.ArcDecoder(None, 2)
    decoder.decoded_results = {
        "confident_0": {
            "confident_0.view.out0": _sample([[1]], 5.0),
            "confident_0.view2.out0": _sample([[2]], 4.0),
            "confident_0.tail.p3.out0": _sample([[3]], 6.0),
            "confident_0.tail2.p3.out0": _sample([[4]], 0.0),
        },
        "uncertain_0": {
            "uncertain_0.view.out0": _sample([[5]], -1.0),
            "uncertain_0.view2.out0": _sample([[6]], -2.0),
            "uncertain_0.tail.p3.out0": _sample([[7]], 0.0),
            "uncertain_0.tail2.p3.out0": _sample([[8]], -3.0),
        },
    }
    selected = decoder.run_gated_pass_selection_algo(quantile=0.4)
    assert [grid.tolist() for grid in selected["confident_0"]] == [[[1]], [[2]]]
    assert [grid.tolist() for grid in selected["uncertain_0"]] == [[[7]], [[8]]]


def test_missing_tail_falls_back_to_primary(tmp_path):
    module = _load_decoder(tmp_path)
    decoder = module.ArcDecoder(None, 2)
    decoder.decoded_results = {
        "task_0": {
            "task_0.view.out0": _sample([[1]], 2.0),
            "task_0.view2.out0": _sample([[2]], 1.0),
        }
    }
    selected = decoder.run_gated_pass_selection_algo(quantile=0.4)
    assert [grid.tolist() for grid in selected["task_0"]] == [[[1]], [[2]]]


def test_exact_panel_tail_gate_selects_only_low_support_output(tmp_path):
    module = _load_decoder(tmp_path)
    root = ROOT / "research" / "local_ttt_consensus_panel" / "inference_outputs"
    decoded = {}
    for output_key in ("6e453dd6_0", "53fb4810_0", "b5ca7ac4_0"):
        samples = decoded.setdefault(output_key, {})
        for path in sorted(root.glob(f"{output_key}.*")):
            with bz2.BZ2File(path) as handle:
                outputs = pickle.load(handle)
            for index, sample in enumerate(outputs):
                samples[f"{path.name}.out{index}"] = sample
    selection = module.select_low_support_tail_tasks(
        decoded,
        ["6e453dd6", "53fb4810", "b5ca7ac4"],
        quantile=0.4,
        max_support=3,
        max_tasks=32,
    )
    assert selection["tasks"] == ["b5ca7ac4"]
