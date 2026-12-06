"""Add the fail-closed submission coverage guard to the candidate notebook."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "candidate_nvarc_adaptive.ipynb"
)

OLD_GET_SUBMISSION = """    def get_submission(self, results=None):
        assert self.is_orig==True, 'Must be run on original dataset.'
        submission = {k: [{f'attempt_{i+1}': [[0]] for i in range(2)} for _ in range(len(self.queries[k]['test']))] for k in self.keys}
        if results is not None: self.fill_submission(results, submission)
        return submission
"""

NEW_GET_SUBMISSION = """    def get_submission(self, results=None, require_complete=False):
        assert self.is_orig==True, 'Must be run on original dataset.'
        expected_keys = {
            f'{k}_{i}'
            for k in self.keys
            for i in range(len(self.queries[k]['test']))
        }
        if results is not None and require_complete:
            missing = sorted(expected_keys - set(results))
            empty = sorted(
                key for key, guesses in results.items()
                if key in expected_keys and not guesses
            )
            if missing or empty:
                details = []
                if missing:
                    details.append(f'missing={missing[:10]}')
                if empty:
                    details.append(f'empty={empty[:10]}')
                raise ValueError(
                    'Incomplete candidate coverage: '
                    + ', '.join(details)
                    + f' (missing {len(missing)}, empty {len(empty)})'
                )
        submission = {k: [{f'attempt_{i+1}': [[0]] for i in range(2)} for _ in range(len(self.queries[k]['test']))] for k in self.keys}
        if results is not None: self.fill_submission(results, submission)
        return submission
"""

OLD_FILL_SUBMISSION = """    @staticmethod
    def fill_submission(results, submission):
        print(f'*** Generating submission for {len(results)} outputs...')
        for k, v in results.items():
            base_id, base_nr = k.split('_')
            target_dict = submission[base_id][int(base_nr)]
            for i, g in enumerate(v[:len(target_dict)]):
                target_dict[f'attempt_{i+1}'] = g.tolist()
"""

NEW_FILL_SUBMISSION = """    @staticmethod
    def fill_submission(results, submission):
        print(f'*** Generating submission for {len(results)} outputs...')
        for k, v in results.items():
            base_id, base_nr = k.split('_')
            target_dict = submission[base_id][int(base_nr)]
            if not v:
                continue
            first = v[0].tolist()
            for i in range(len(target_dict)):
                target_dict[f'attempt_{i+1}'] = (
                    v[i].tolist() if i < len(v) else first
                )
"""

COMPLETION_METHOD = """    @staticmethod
    def _fit_fallback_grid(grid, height, width, fill_value):
        array = np.asarray(grid, dtype=int)
        height = max(1, min(30, int(height)))
        width = max(1, min(30, int(width)))
        source_height = min(height, array.shape[0])
        source_width = min(width, array.shape[1])
        source_top = max(0, (array.shape[0] - source_height) // 2)
        source_left = max(0, (array.shape[1] - source_width) // 2)
        target_top = max(0, (height - source_height) // 2)
        target_left = max(0, (width - source_width) // 2)
        fitted = np.full((height, width), int(fill_value), dtype=int)
        fitted[
            target_top:target_top + source_height,
            target_left:target_left + source_width,
        ] = array[
            source_top:source_top + source_height,
            source_left:source_left + source_width,
        ]
        return fitted

    def _fallback_attempts(self, output_key):
        base_id, index_text = output_key.rsplit('_', 1)
        task = self.queries[base_id]
        test_input = task['test'][int(index_text)]['input']
        train_outputs = [pair['output'] for pair in task['train']]
        if train_outputs:
            shape = Counter(
                (len(output), len(output[0]))
                for output in train_outputs
            ).most_common(1)[0][0]
            fill_value = Counter(
                value
                for output in train_outputs
                for row in output
                for value in row
            ).most_common(1)[0][0]
        else:
            shape = (len(test_input), len(test_input[0]))
            fill_value = 0
        first = self._fit_fallback_grid(
            test_input,
            shape[0],
            shape[1],
            fill_value,
        )
        second = first
        if train_outputs:
            counts = Counter(
                tuple(tuple(row) for row in output)
                for output in train_outputs
            )
            common = np.asarray(counts.most_common(1)[0][0], dtype=int)
            candidate = self._fit_fallback_grid(
                common,
                shape[0],
                shape[1],
                fill_value,
            )
            if not np.array_equal(candidate, first):
                second = candidate
        return [first, second]

    def complete_submission_with_fallback(self, results, submission):
        expected_keys = [
            f'{k}_{i}'
            for k in self.keys
            for i in range(len(self.queries[k]['test']))
        ]
        fallback_keys = [
            key
            for key in expected_keys
            if key not in results or not results[key]
        ]
        for key in fallback_keys:
            base_id, index_text = key.rsplit('_', 1)
            target = submission[base_id][int(index_text)]
            for attempt_index, grid in enumerate(
                self._fallback_attempts(key),
                start=1,
            ):
                target[f'attempt_{attempt_index}'] = grid.tolist()
        self.last_submission_fallbacks = fallback_keys
        return fallback_keys

"""

ASSERT_METHOD = """    def assert_submission_complete(self, submission):
        assert self.is_orig == True, 'Must be run on original dataset.'
        for task_id in self.keys:
            expected = len(self.queries[task_id]['test'])
            if len(submission.get(task_id, [])) != expected:
                raise ValueError(
                    f'Submission task count mismatch for {task_id}: '
                    f'{len(submission.get(task_id, []))} != {expected}'
                )
            for index, output in enumerate(submission[task_id]):
                for attempt in ('attempt_1', 'attempt_2'):
                    grid = np.asarray(output.get(attempt), dtype=int)
                    if not is_valid_solution(grid):
                        raise ValueError(
                            f'Invalid {attempt} grid for '
                            f'{task_id}_{index}: {grid.shape}'
                        )
        return True

"""


def cell_source(cell: dict) -> str:
    source = cell.get("source", "")
    return "".join(source) if isinstance(source, list) else source


def main() -> None:
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    loader_cells = [
        cell
        for cell in notebook["cells"]
        if "def get_submission(self, results=None" in cell_source(cell)
    ]
    if len(loader_cells) != 1:
        raise RuntimeError(
            "expected exactly one legacy get_submission definition, "
            f"found {len(loader_cells)}"
        )
    loader = loader_cells[0]
    loader_source = cell_source(loader)
    changed = False
    if "from collections import Counter" not in loader_source:
        loader_source = loader_source.replace(
            "import json\nimport numpy as np",
            "import json\nfrom collections import Counter\nimport numpy as np",
            1,
        )
        changed = True
    if OLD_GET_SUBMISSION in loader_source:
        loader_source = loader_source.replace(
            OLD_GET_SUBMISSION,
            NEW_GET_SUBMISSION,
            1,
        )
        changed = True
    elif "def get_submission(self, results=None, require_complete=False)" not in loader_source:
        raise RuntimeError("unrecognized get_submission block")
    if OLD_FILL_SUBMISSION in loader_source:
        loader_source = loader_source.replace(
            OLD_FILL_SUBMISSION,
            NEW_FILL_SUBMISSION,
            1,
        )
        changed = True
    elif "if not v:\n                continue" not in loader_source:
        raise RuntimeError("unrecognized fill_submission block")
    if "def complete_submission_with_fallback" not in loader_source:
        anchor = "    def validate_submission(self, submission):"
        if anchor not in loader_source:
            raise RuntimeError("submission fallback insertion point not found")
        loader_source = loader_source.replace(
            anchor,
            COMPLETION_METHOD + anchor,
            1,
        )
        changed = True
    if "def assert_submission_complete" not in loader_source:
        anchor = "    def validate_submission(self, submission):"
        if anchor not in loader_source:
            raise RuntimeError("submission assertion insertion point not found")
        loader_source = loader_source.replace(
            anchor,
            ASSERT_METHOD + anchor,
            1,
        )
        changed = True
    loader["source"] = loader_source

    selection_cells = [
        cell
        for cell in notebook["cells"]
        if "submission = data.get_submission(" in cell_source(cell)
    ]
    if len(selection_cells) != 1:
        raise RuntimeError(
            "expected exactly one submission assembly cell, "
            f"found {len(selection_cells)}"
        )
    selection = selection_cells[0]
    selection_source = cell_source(selection)
    old_call = (
        "    submission = data.get_submission("
        "decoder.run_rank_fusion_selection_algo())"
    )
    new_call = (
        "    results = decoder.run_rank_fusion_selection_algo()\n"
        "    submission = data.get_submission(results)\n"
        "    fallback_keys = data.complete_submission_with_fallback(\n"
        "        results,\n"
        "        submission,\n"
        "    )"
    )
    current_multiline_call = (
        "    submission = data.get_submission(\n"
        "        decoder.run_rank_fusion_selection_algo(),\n"
        "        require_complete=True,\n"
        "    )"
    )
    if old_call in selection_source:
        selection_source = selection_source.replace(
            old_call,
            new_call,
            1,
        )
        changed = True
    elif current_multiline_call in selection_source:
        selection_source = selection_source.replace(
            current_multiline_call,
            new_call,
            1,
        )
        changed = True
    elif "fallback_keys = data.complete_submission_with_fallback(" not in selection_source:
        raise RuntimeError("unrecognized selection call")
    assertion_call = "    data.assert_submission_complete(submission)"
    if assertion_call not in selection_source:
        fallback_call_end = (
            "    fallback_keys = data.complete_submission_with_fallback(\n"
            "        results,\n"
            "        submission,\n"
            "    )"
        )
        if fallback_call_end not in selection_source:
            raise RuntimeError("fallback call block not found")
        selection_source = selection_source.replace(
            fallback_call_end,
            fallback_call_end + "\n" + assertion_call,
            1,
        )
        changed = True
    manifest_block = (
        'with open("selection_manifest.json", "w") as f:\n'
        '    json.dump(\n'
        '        {\n'
        '            "task_count": len(submission),\n'
        '            "selected_output_count": len(results),\n'
        '            "fallback_outputs": fallback_keys,\n'
        '        },\n'
        '        f,\n'
        '        indent=2,\n'
        '    )'
    )
    if manifest_block not in selection_source:
        submission_write = (
            'with open("submission.json", "w") as f:\n'
            '    json.dump(submission, f)'
        )
        if submission_write not in selection_source:
            raise RuntimeError("submission write block not found")
        selection_source = selection_source.replace(
            submission_write,
            submission_write + "\n\n" + manifest_block,
            1,
        )
        changed = True
    old_failure_text = (
        'print("*** selection failed, writing placeholder submission:", repr(e))'
    )
    new_failure_text = (
        'print("*** selection failed; no submission written:", repr(e))'
    )
    if old_failure_text in selection_source:
        selection_source = selection_source.replace(
            old_failure_text,
            new_failure_text,
            1,
        )
        changed = True
    elif new_failure_text not in selection_source:
        raise RuntimeError("unrecognized selection failure message")
    fallback_print = (
        'print("fallback outputs:", len(fallback_keys), fallback_keys[:10])'
    )
    if fallback_print not in selection_source:
        task_print = 'print("tasks in submission:", len(submission))'
        if task_print not in selection_source:
            raise RuntimeError("submission task print not found")
        selection_source = selection_source.replace(
            task_print,
            task_print + "\n" + fallback_print,
            1,
        )
        changed = True
    old_reload_score = (
        '    print("*** Reload score:", '
        'data.validate_submission(reload_submission))'
    )
    new_reload_score = (
        '    reload_score = data.validate_submission(reload_submission)\n'
        '    print("*** Reload task units:", reload_score)\n'
        '    print("*** Reload percentage:", '
        '100.0 * reload_score / len(data.keys))'
    )
    if old_reload_score in selection_source:
        selection_source = selection_source.replace(
            old_reload_score,
            new_reload_score,
            1,
        )
        changed = True
    elif new_reload_score not in selection_source:
        raise RuntimeError("unrecognized local reload score print")
    selection["source"] = selection_source

    if changed:
        NOTEBOOK.write_text(
            json.dumps(notebook, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print("updated", NOTEBOOK)
    else:
        print("already current", NOTEBOOK)


if __name__ == "__main__":
    main()
