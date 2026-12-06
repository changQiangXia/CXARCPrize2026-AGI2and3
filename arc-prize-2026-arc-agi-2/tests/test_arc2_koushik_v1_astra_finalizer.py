from __future__ import annotations

import json
import sys
import types
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_astra_expert"
    / "candidate_arc2_koushik_v1_astra_expert.ipynb"
)
TASK_IDS = ("0934a4d8", "36a08778", "981571dc", "aa4ec2a5")


def _source(cell):
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def test_koushik_astra_finalizer_executes(monkeypatch, tmp_path):
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    finalizer = _source(notebook["cells"][10])
    baseline = {
        task_id: [
            {
                "attempt_1": [[1, 2], [3, 4]],
                "attempt_2": [[4, 3], [2, 1]],
            }
        ]
        for task_id in TASK_IDS
    }

    class FakeDataset:
        def __init__(self):
            self.keys = list(TASK_IDS)
            self.queries = {
                task_id: {"train": [], "test": [{"input": [[0]]}]}
                for task_id in TASK_IDS
            }

        @classmethod
        def from_file(cls, path):
            return cls()

        def load_replies(self, path):
            return self

        def split_multi_replies(self):
            return self

        def get_submission(self, results):
            return deepcopy(baseline)

        def validate_submission(self, submission):
            changed = (
                submission["0934a4d8"][0]["attempt_2"]
                == [[8, 8], [8, 8]]
            )
            return 4.0 + float(changed)

    class FakeDecoder:
        def __init__(self, dataset, n_guesses):
            self.dataset = dataset

        def load_decoded_results(self, path):
            return None

        def run_selection_algo(self):
            return {"fake": [[[1]]]}

        def benchmark_selection_algos(self):
            return None

    loader = types.ModuleType("arc_loader")
    loader.ArcDataset = FakeDataset
    decoder = types.ModuleType("arc_decoder")
    decoder.ArcDecoder = FakeDecoder
    bridge = types.ModuleType("astra_bridge")

    def run_expert(queries, submission, promote, time_budget_seconds):
        updated = deepcopy(submission)
        updated["0934a4d8"][0]["attempt_2"] = [[8, 8], [8, 8]]
        diagnostics = {
            "0934a4d8:0": {"status": "promoted_to_attempt_2"},
            "36a08778:0": {"status": "abstain"},
        }
        return updated, diagnostics

    bridge.run_expert = run_expert
    monkeypatch.setitem(sys.modules, "arc_loader", loader)
    monkeypatch.setitem(sys.modules, "arc_decoder", decoder)
    monkeypatch.setitem(sys.modules, "astra_bridge", bridge)
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("KAGGLE_IS_COMPETITION_RERUN", raising=False)

    namespace = {"__name__": "koushik_astra_finalizer_test"}
    exec(compile(finalizer, "<koushik-finalizer>", "exec"), namespace)

    submission = json.loads((tmp_path / "submission.json").read_text())
    baseline_written = json.loads(
        (tmp_path / "qwen_baseline_submission.json").read_text()
    )
    diagnostics = json.loads(
        (tmp_path / "astra_expert_diagnostics.json").read_text()
    )
    assert set(submission) == set(TASK_IDS)
    for task_id in TASK_IDS:
        assert (
            submission[task_id][0]["attempt_1"]
            == baseline_written[task_id][0]["attempt_1"]
        )
    assert submission["0934a4d8"][0]["attempt_2"] == [[8, 8], [8, 8]]
    assert (
        baseline_written["0934a4d8"][0]["attempt_2"]
        == [[4, 3], [2, 1]]
    )
    assert diagnostics["0934a4d8:0"]["status"] == "promoted_to_attempt_2"


def test_koushik_astra_finalizer_fail_open(monkeypatch, tmp_path):
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    finalizer = _source(notebook["cells"][10])
    baseline = {
        task_id: [
            {
                "attempt_1": [[1, 2], [3, 4]],
                "attempt_2": [[4, 3], [2, 1]],
            }
        ]
        for task_id in TASK_IDS
    }

    class FakeDataset:
        keys = list(TASK_IDS)
        queries = {
            task_id: {"train": [], "test": [{"input": [[0]]}]}
            for task_id in TASK_IDS
        }

        @classmethod
        def from_file(cls, path):
            return cls()

        def load_replies(self, path):
            return self

        def split_multi_replies(self):
            return self

        def get_submission(self, results):
            return deepcopy(baseline)

        def validate_submission(self, submission):
            return 4.0

    class FakeDecoder:
        def __init__(self, dataset, n_guesses):
            pass

        def load_decoded_results(self, path):
            return None

        def run_selection_algo(self):
            return {}

        def benchmark_selection_algos(self):
            return None

    loader = types.ModuleType("arc_loader")
    loader.ArcDataset = FakeDataset
    decoder = types.ModuleType("arc_decoder")
    decoder.ArcDecoder = FakeDecoder
    bridge = types.ModuleType("astra_bridge")

    def run_expert(queries, submission, promote, time_budget_seconds):
        raise RuntimeError("synthetic expert failure")

    bridge.run_expert = run_expert
    monkeypatch.setitem(sys.modules, "arc_loader", loader)
    monkeypatch.setitem(sys.modules, "arc_decoder", decoder)
    monkeypatch.setitem(sys.modules, "astra_bridge", bridge)
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("KAGGLE_IS_COMPETITION_RERUN", raising=False)

    namespace = {"__name__": "koushik_astra_finalizer_fail_open_test"}
    exec(compile(finalizer, "<koushik-finalizer>", "exec"), namespace)

    submission = json.loads((tmp_path / "submission.json").read_text())
    assert submission == baseline
    assert not (tmp_path / "astra_expert_diagnostics.json").exists()
