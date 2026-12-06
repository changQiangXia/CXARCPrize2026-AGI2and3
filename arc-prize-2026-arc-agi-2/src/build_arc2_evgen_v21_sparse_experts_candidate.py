"""Add sparse exact experts to the scored Evgen V21 dual-pass source."""

from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import json
import sys
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.build_arc2_koushik_task_loo_object_union_skip_candidate import (
    _lines,
    _sha,
    _source,
)


BASE_DIR = ROOT / "kaggle_kernels" / "candidate_arc2_evgen_v21_scored"
BASE_NOTEBOOK = BASE_DIR / "candidate_arc2_evgen_v21_scored.ipynb"
BASE_NOTEBOOK_SHA256 = (
    "47b4c4705bae7a9ea7614421dadac32627b08f426878df32703e1bb35b810ade"
)
BASE_METADATA = BASE_DIR / "kernel-metadata.json"
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_evgen_v21_sparse_experts"
)
NOTEBOOK_NAME = "candidate_arc2_evgen_v21_sparse_experts.ipynb"
KERNEL_ID = "intoxicatinglips/arc2-evgen-v21-sparse-experts"
KERNEL_TITLE = "ARC2 Evgen V21 Sparse Experts"
CONNECTOR_PATH = ROOT / "src" / "arc2_connector_assembly_expert.py"
CODE_PACK_PATH = ROOT / "src" / "arc2_code_pack_expert.py"
RULE_WORK = ROOT / "research" / "arc2_candidate_stable_seed_panel_run" / "work"
RULE_MODULES = {
    "exact_rule_library.py": (
        RULE_WORK / "exact_rule_library.py",
        "647aaec3ff85863e174095074a9b068b9e99875394727a2f426586b0458d6c12",
    ),
    "exact_rule_library_extended.py": (
        RULE_WORK / "exact_rule_library_extended.py",
        "efcb7e931bcdfb6d5fcf5a1b7a2a42a5f86d967807a0007851578cba082c2a71",
    ),
    "exact_rule_library_plus.py": (
        RULE_WORK / "exact_rule_library_plus.py",
        "0b8843b37c7942239110baaf6f26fcc727b6ba66e930c539a9fdeb4cdc1a4ae8",
    ),
    "exact_rule_library_union_extended.py": (
        RULE_WORK / "exact_rule_library_union_extended.py",
        "7c60494a8402c50d032c295c3c8ead73a744a3ecceec151ea90486f461d8690a",
    ),
    "exact_rule_attempt2_overlay.py": (
        RULE_WORK / "exact_rule_attempt2_overlay.py",
        "c8f539ddc93a61bacc94fe0e5c87a408fd9849535ebb3a96c0e954c243e32bc0",
    ),
    "verified_solver.py": (
        RULE_WORK / "verified_solver.py",
        "ac1cb54bb623fde46d1231737e5f3cb46c7ef17237840d9940be845d1ad5acc3",
    ),
    "primitives2.py": (
        RULE_WORK / "primitives2.py",
        "50450ac2086c98d77ffd57c318d02aa3092018eed49a47286b3670cba3786892",
    ),
    "arc2_verified_search_bridge.py": (
        RULE_WORK / "arc2_verified_search_bridge.py",
        "2dcfff876c1e23848c1f546887789da8bac02327645432f62704120e53073627",
    ),
}


def _replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one match, found {count}")
    return source.replace(old, new, 1)


def rule_payload_source() -> str:
    payloads = {}
    for name, (path, expected_hash) in RULE_MODULES.items():
        source = path.read_bytes()
        actual_hash = hashlib.sha256(source).hexdigest()
        if actual_hash != expected_hash:
            raise RuntimeError(f"rule source hash changed: {name}")
        payloads[name] = base64.b85encode(
            zlib.compress(source, 9)
        ).decode("ascii")
    return (
        "import base64\n"
        "import zlib\n\n"
        f"_RULE_PAYLOADS = {payloads!r}\n"
        "for _name, _payload in _RULE_PAYLOADS.items():\n"
        "    with open(_name, 'wb') as _file:\n"
        "        _file.write(zlib.decompress(base64.b85decode(_payload)))\n"
        "del _RULE_PAYLOADS, _name, _payload, _file\n"
    )


def rule_overlay_source() -> str:
    return """\
import copy
import json
import os

root = "/kaggle/input/competitions/arc-prize-2026-arc-agi-2"
if not os.path.isdir(root):
    root = "/kaggle/input/arc-prize-2026-arc-agi-2"
rerun_mode = bool(os.getenv("KAGGLE_IS_COMPETITION_RERUN"))
challenge_path = os.path.join(
    root,
    "arc-agi_test_challenges.json"
    if rerun_mode
    else "arc-agi_evaluation_challenges.json",
)
with open(challenge_path) as f:
    rule_challenges = json.load(f)
with open("/kaggle/working/submission.json") as f:
    pre_rule_submission = json.load(f)
rule_submission = copy.deepcopy(pre_rule_submission)
rule_status = "not_run"
try:
    import exact_rule_library_union_extended as exact_rule_library
    from exact_rule_attempt2_overlay import overlay_unique_rules

    rule_submission, rule_diagnostics = overlay_unique_rules(
        rule_challenges,
        pre_rule_submission,
        exact_rule_library,
        time_budget_seconds=180,
    )
    assert set(rule_submission) == set(pre_rule_submission)
    for task_id in pre_rule_submission:
        assert len(rule_submission[task_id]) == len(
            pre_rule_submission[task_id]
        )
        for before, after in zip(
            pre_rule_submission[task_id],
            rule_submission[task_id],
        ):
            assert before["attempt_1"] == after["attempt_1"]
    replaced = sum(
        row.get("status") == "attempt2_replaced"
        for row in rule_diagnostics.values()
    )
    rule_status = f"ok:{replaced}"
    with open("/kaggle/working/exact_rule_diagnostics.json", "w") as f:
        json.dump(rule_diagnostics, f, indent=2)
    with open("/kaggle/working/pre_rule_submission.json", "w") as f:
        json.dump(pre_rule_submission, f)
    with open("/kaggle/working/submission.json", "w") as f:
        json.dump(rule_submission, f)
except Exception as exc:
    rule_status = f"fail_open:{type(exc).__name__}:{exc}"
    print("*** exact-rule overlay fail-open:", rule_status)
print("[exact rules]", rule_status)
"""


def rule_precompute_source() -> str:
    return """\
import json
import os

root = "/kaggle/input/competitions/arc-prize-2026-arc-agi-2"
if not os.path.isdir(root):
    root = "/kaggle/input/arc-prize-2026-arc-agi-2"
rerun_mode = bool(os.getenv("KAGGLE_IS_COMPETITION_RERUN"))
challenge_path = os.path.join(
    root,
    "arc-agi_test_challenges.json"
    if rerun_mode
    else "arc-agi_evaluation_challenges.json",
)
with open(challenge_path) as f:
    rule_challenges = json.load(f)

os.environ.setdefault(
    "ARC_VERIFIED_SEARCH_CACHE",
    "/kaggle/working/verified_search_predictions.json",
)

rule_skip_tasks = []
rule_skip_predictions = {}
initial_rule_skip_tasks = []
initial_rule_skip_predictions = {}
try:
    import exact_rule_library_union_extended as exact_rule_library
    from exact_rule_attempt2_overlay import _prediction_groups

    def collect_rule_coverage():
        uncovered = []
        skip_tasks = []
        skip_predictions = {}
        for task_id, task in rule_challenges.items():
            grids = []
            for test_case in task["test"]:
                try:
                    predictions = exact_rule_library.exact_predictions(
                        task,
                        test_case["input"],
                    )
                except Exception:
                    grids = []
                    break
                groups = _prediction_groups(predictions)
                if len(groups) != 1:
                    grids = []
                    break
                group = next(iter(groups.values()))
                grid = group["grid"]
                if not exact_rule_library.valid_grid(grid):
                    grids = []
                    break
                grids.append(grid)
            if len(grids) == len(task["test"]):
                skip_tasks.append(task_id)
                skip_predictions[task_id] = grids
            else:
                uncovered.append(task_id)
        return uncovered, skip_tasks, skip_predictions

    uncovered, rule_skip_tasks, rule_skip_predictions = (
        collect_rule_coverage()
    )
    initial_rule_skip_tasks = list(rule_skip_tasks)
    initial_rule_skip_predictions = dict(rule_skip_predictions)
    from arc2_verified_search_bridge import build_cache

    search_cache, search_receipt = build_cache(
        {
            task_id: rule_challenges[task_id]
            for task_id in uncovered
        },
        workers=4,
        max_depth=2,
        time_limit=3.0,
        max_states=20000,
        beam=80,
    )
    with open(
        "/kaggle/working/verified_search_predictions.json",
        "w",
    ) as f:
        json.dump(search_cache, f)
    with open(
        "/kaggle/working/verified_search_receipt.json",
        "w",
    ) as f:
        json.dump(search_receipt, f, indent=2)
    # The union module memoizes the cache file on first use.
    exact_rule_library._CACHE = None
    exact_rule_library._CACHE_PATH = None
    _, rule_skip_tasks, rule_skip_predictions = (
        collect_rule_coverage()
    )
except Exception as exc:
    rule_skip_tasks = initial_rule_skip_tasks
    rule_skip_predictions = initial_rule_skip_predictions
    print(
        "[exact-rule prefilter] fail-open:",
        type(exc).__name__,
        exc,
    )

with open("/kaggle/working/rule_skip_tasks.json", "w") as f:
    json.dump(rule_skip_tasks, f)
with open("/kaggle/working/rule_skip_predictions.json", "w") as f:
    json.dump(rule_skip_predictions, f)
print(
    "[exact-rule prefilter] fully covered tasks:",
    len(rule_skip_tasks),
    "/",
    len(rule_challenges),
)
"""


def overlay_source() -> str:
    return """\
import copy
import json
import os

root = "/kaggle/input/competitions/arc-prize-2026-arc-agi-2"
if not os.path.isdir(root):
    root = "/kaggle/input/arc-prize-2026-arc-agi-2"
rerun_mode = bool(os.getenv("KAGGLE_IS_COMPETITION_RERUN"))
challenge_path = os.path.join(
    root,
    "arc-agi_test_challenges.json"
    if rerun_mode
    else "arc-agi_evaluation_challenges.json",
)
with open(challenge_path) as f:
    challenges = json.load(f)
with open("/kaggle/working/submission.json") as f:
    sparse_baseline = json.load(f)
sparse_submission = copy.deepcopy(sparse_baseline)
sparse_diagnostics = {}

def sparse_valid(grid):
    return (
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

experts = []
try:
    from connector_assembly_expert import expert_guess as connector_guess
    experts.append(("connector", connector_guess))
except Exception as exc:
    sparse_diagnostics["connector_import"] = (
        f"fail_open:{type(exc).__name__}:{exc}"
    )
try:
    from arc2_code_pack_expert import expert_guess as code_pack_guess
    experts.append(("code_pack", code_pack_guess))
except Exception as exc:
    sparse_diagnostics["code_pack_import"] = (
        f"fail_open:{type(exc).__name__}:{exc}"
    )

for expert_name, expert in experts:
    expert_diagnostics = {}
    replaced = 0
    try:
        for task_id, task in challenges.items():
            for index, test_case in enumerate(task["test"]):
                entry = sparse_submission[task_id][index]
                grid, info = expert(task["train"], test_case["input"])
                key = f"{task_id}:{index}"
                expert_diagnostics[key] = info
                if grid is None or not sparse_valid(grid):
                    continue
                if grid == entry["attempt_1"]:
                    continue
                if grid == entry["attempt_2"]:
                    continue
                entry["attempt_2"] = copy.deepcopy(grid)
                info["status"] = "promoted_to_attempt_2"
                replaced += 1
        sparse_diagnostics[expert_name] = {
            "status": f"ok:{replaced}",
            "outputs": expert_diagnostics,
        }
    except Exception as exc:
        sparse_diagnostics[expert_name] = {
            "status": f"fail_open:{type(exc).__name__}:{exc}",
            "outputs": expert_diagnostics,
        }

assert set(sparse_submission) == set(sparse_baseline)
for task_id in sparse_baseline:
    assert len(sparse_submission[task_id]) == len(sparse_baseline[task_id])
    for before, after in zip(
        sparse_baseline[task_id],
        sparse_submission[task_id],
    ):
        assert before["attempt_1"] == after["attempt_1"]
        assert sparse_valid(after["attempt_2"])

with open("/kaggle/working/pre_sparse_experts_submission.json", "w") as f:
    json.dump(sparse_baseline, f)
with open("/kaggle/working/sparse_experts_diagnostics.json", "w") as f:
    json.dump(sparse_diagnostics, f, indent=2)
with open("/kaggle/working/submission.json", "w") as f:
    json.dump(sparse_submission, f)

if not rerun_mode:
    with open(os.path.join(root, "arc-agi_evaluation_solutions.json")) as f:
        solutions = json.load(f)

    def sparse_score(submission):
        units = 0.0
        for task_id, expected_outputs in solutions.items():
            hits = 0
            for index, expected in enumerate(expected_outputs):
                row = submission[task_id][index]
                if (
                    row["attempt_1"] == expected
                    or row["attempt_2"] == expected
                ):
                    hits += 1
            units += hits / len(expected_outputs)
        return units

    print(
        "[sparse experts] local task units:",
        sparse_score(sparse_baseline),
        "->",
        sparse_score(sparse_submission),
    )
print("[sparse experts] submission saved")
"""


def build_notebook() -> tuple[dict[str, Any], dict[str, bool]]:
    if _sha(BASE_NOTEBOOK) != BASE_NOTEBOOK_SHA256:
        raise RuntimeError("exact Evgen V21 source hash changed")
    notebook = copy.deepcopy(
        json.loads(BASE_NOTEBOOK.read_text(encoding="utf-8"))
    )
    connector_source = CONNECTOR_PATH.read_text(encoding="utf-8")
    code_pack_source = CODE_PACK_PATH.read_text(encoding="utf-8")
    rules_cells = [
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": _lines(rule_payload_source()),
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": _lines(rule_precompute_source()),
        },
    ]
    pass_a_indices = [
        index
        for index, cell in enumerate(notebook["cells"])
        if _source(cell).startswith("# Pass A: original Boyko")
    ]
    if len(pass_a_indices) != 1:
        raise RuntimeError("Evgen Pass A cell not found")
    pass_a_index = pass_a_indices[0]
    notebook["cells"][pass_a_index:pass_a_index] = rules_cells
    pass_a_index += len(rules_cells)

    pass_a_cell = notebook["cells"][pass_a_index]
    pass_a_source = _source(pass_a_cell)
    old_scope = (
        "in_scope = (list(arc_challenges) if RERUN_MODE\n"
        "            else [k for k in os.getenv('ARC_DEBUG_KEYS', "
        "'0934a4d8,36a08778,981571dc,aa4ec2a5').split(',')\n"
        "                  if k in arc_challenges])\n"
    )
    new_scope = (
        old_scope
        + "\n"
        + "with open('/kaggle/working/rule_skip_tasks.json') as f:\n"
        + "    rule_skip_tasks = set(json.load(f))\n"
        + "in_scope = [k for k in in_scope if k not in rule_skip_tasks]\n"
        + "print(f'[V16] exact-rule prefilter removed {len(rule_skip_tasks)} "
        "tasks; remaining={len(in_scope)}')\n"
    )
    pass_a_source = _replace_once(
        pass_a_source,
        old_scope,
        new_scope,
        "Pass A rule prefilter",
    )
    common_anchor = (
        "    ARC_TASK_CAP='950',\n"
        "    ARC_N_TRAIN_AUG='8',\n"
        "    ARC_N_EVAL_AUG='1',\n"
        ")\n"
    )
    common_replacement = (
        "    ARC_TASK_CAP='950',\n"
        "    ARC_N_TRAIN_AUG='8',\n"
        "    ARC_N_EVAL_AUG='1',\n"
        "    ARC_SKIP_TASKS_FILE='/kaggle/working/rule_skip_tasks.json',\n"
        ")\n"
    )
    pass_a_source = _replace_once(
        pass_a_source,
        common_anchor,
        common_replacement,
        "starter skip environment",
    )
    b_anchor = (
        "start_pass('B',in_scope,passB,B_DIR,min_remaining=min_b)\n"
        "print('[V16] GPU passes ended; remaining (min):',"
        "round((global_end_time-time.time())/60,2))\n"
    )
    b_replacement = (
        b_anchor
        + "\n"
        + "# The exact-rule prefilter has priority, not exclusivity. If the\n"
        + "# remaining tasks finish early, spend only genuinely leftover time on\n"
        + "# a conservative neural hedge for rule-covered tasks.\n"
        + "if RERUN_MODE and rule_skip_tasks:\n"
        + "    start_pass('rulehedge', sorted(rule_skip_tasks), passA, A_DIR, "
        "min_remaining=10*60)\n"
    )
    pass_a_source = _replace_once(
        pass_a_source,
        b_anchor,
        b_replacement,
        "rule hedge pass",
    )
    pass_a_cell["source"] = _lines(pass_a_source)

    starter_indices = [
        index
        for index, cell in enumerate(notebook["cells"])
        if _source(cell).startswith("%%writefile starter.py\n")
    ]
    if len(starter_indices) != 1:
        raise RuntimeError("Evgen starter cell not found")
    starter_cell = notebook["cells"][starter_indices[0]]
    starter_source = _source(starter_cell)
    starter_anchor = (
        "    if args.order == \"cheap\":\n"
        "        keys = sorted(keys, key=lambda k: (estimated_work(data[k]), k))\n"
        "    elif args.order == \"sorted\":\n"
        "        keys = sorted(keys)\n"
    )
    starter_replacement = (
        starter_anchor
        + "\n"
        + "    skip_path = os.getenv(\"ARC_SKIP_TASKS_FILE\", \"\")\n"
        + "    if skip_path and os.path.isfile(skip_path):\n"
        + "        with open(skip_path) as f:\n"
        + "            skipped = set(json.load(f))\n"
        + "        before = len(keys)\n"
        + "        keys = [key for key in keys if key not in skipped]\n"
        + "        print(f\"[starter] rule skip removed {before-len(keys)} "
        "tasks\", flush=True)\n"
    )
    starter_source = _replace_once(
        starter_source,
        starter_anchor,
        starter_replacement,
        "starter rule skip",
    )
    starter_cell["source"] = _lines(starter_source)

    extra_cells = [
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": _lines(
                "%%writefile connector_assembly_expert.py\n"
                + connector_source
            ),
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": _lines(
                "%%writefile arc2_code_pack_expert.py\n"
                + code_pack_source
            ),
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": _lines(rule_overlay_source()),
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": _lines(overlay_source()),
        },
    ]
    notebook["cells"].extend(extra_cells)
    for cell in notebook["cells"]:
        if cell.get("cell_type") == "code":
            cell["execution_count"] = None
            cell["outputs"] = []
    joined = "\n".join(_source(cell) for cell in notebook["cells"])
    compile(connector_source, "connector_assembly_expert.py", "exec")
    compile(code_pack_source, "arc2_code_pack_expert.py", "exec")
    compile(rule_payload_source(), "rule_payload.py", "exec")
    compile(rule_precompute_source(), "rule_precompute.py", "exec")
    compile(starter_source.partition("\n")[2], "starter.py", "exec")
    compile(pass_a_source, "pass_a.py", "exec")
    compile(rule_overlay_source(), "exact_rule_overlay.py", "exec")
    compile(overlay_source(), "sparse_experts_overlay.py", "exec")
    checks = {
        "base_source_hash_exact": True,
        "connector_module_present_once": (
            joined.count("%%writefile connector_assembly_expert.py\n") == 1
        ),
        "code_pack_module_present_once": (
            joined.count("%%writefile arc2_code_pack_expert.py\n") == 1
        ),
        "rule_payload_present_once": (
            joined.count("_RULE_PAYLOADS = {") == 1
        ),
        "rule_precompute_present_once": (
            joined.count("[exact-rule prefilter]") >= 1
        ),
        "starter_rule_skip_present": (
            "ARC_SKIP_TASKS_FILE" in starter_source
        ),
        "pass_a_rule_skip_present": (
            "rule_skip_tasks = set(json.load(f))" in pass_a_source
        ),
        "opportunistic_rule_hedge_present": (
            "if RERUN_MODE and rule_skip_tasks:" in pass_a_source
            and "start_pass('rulehedge'" in pass_a_source
        ),
        "rule_overlay_present_once": (
            joined.count("overlay_unique_rules(") == 1
        ),
        "both_experts_imported": (
            "expert_guess as connector_guess" in joined
            and "expert_guess as code_pack_guess" in joined
        ),
        "attempt1_guard": (
            'before["attempt_1"] == after["attempt_1"]' in joined
        ),
        "rule_attempt1_guard": (
            'before["attempt_1"] == after["attempt_1"]' in joined
        ),
        "attempt2_only": (
            'entry["attempt_2"] = copy.deepcopy(grid)' in joined
        ),
        "per_expert_fail_open": (
            joined.count("fail_open:{type(exc).__name__}:{exc}") >= 2
        ),
        "rule_fail_open": "exact-rule overlay fail-open" in joined,
        "no_competition_submit_call": "competitions submit" not in joined,
    }
    if not all(checks.values()):
        raise RuntimeError(f"sparse Evgen build failed: {checks}")
    return notebook, checks


def build_metadata() -> dict[str, Any]:
    metadata = json.loads(BASE_METADATA.read_text(encoding="utf-8"))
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
        "# ARC2 Evgen V21 Sparse Experts\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Exact scored V21 dual-pass base\n"
        "- Adds exact-rule union, connector assembly and 2x2 code-pack experts\n"
        "- Both experts can change only attempt_2 and fail open\n"
        "- No remote authorization\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "base_candidate": str(BASE_DIR),
        "base_notebook_sha256": BASE_NOTEBOOK_SHA256,
        "public_base_evidence": {
            "scored_version": 21,
            "public_score": 32.64,
            "public_range": [31.81, 32.64],
            "source_runs": 4,
        },
        "sparse_public_replay": {
            "before_percent": 28.194444444444446,
            "after_percent": 29.444444444444446,
            "delta_points": 1.25,
            "gained_outputs": 3,
            "lost_outputs": 0,
        },
        "rule_public_evidence": {
            "evaluation_activations": 0,
            "test_shaped_exact_outputs": 82,
            "test_shaped_covered_tasks": 76,
            "test_shaped_wrong_outputs": 0,
            "test_shaped_floor_percent": 31.666666666666664,
            "initial_exact_rule_skipped_tasks": 68,
            "verified_search_tasks": 172,
            "verified_search_cache_entries": 9,
            "verified_search_timeouts": 0,
            "verified_search_wall_seconds": 73.17,
            "pre_starter_skipped_tasks": 76,
            "rule_hedge_min_remaining_seconds": 600,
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
            "The base has public evidence near 32; the sparse expert gain is "
            "measured on the public evaluation replay and remains to be "
            "validated on hidden data."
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
