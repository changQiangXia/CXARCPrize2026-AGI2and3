"""Build an AGI Boys system-effect tree-prior candidate from the frozen prior."""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
BASE_DIR = ROOT / "kaggle_kernels" / "arc3_agi_boys_tree_system_prior"
BASE_NOTEBOOK = BASE_DIR / "arc3_agi_boys_tree_system_prior.ipynb"
BASE_NOTEBOOK_SHA256 = (
    "af3c6ed6a1c7bd500e78d29f7db64a55a0739f345a82739439d29de9a163a251"
)
MODALITY_ADVISOR_MODULE = (
    ROOT / "src" / "arc3_tree_direction_advisor_modality.py"
)
OUTPUT_DIR = (
    ROOT / "kaggle_kernels" / "arc3_agi_boys_tree_effect_prior"
)
NOTEBOOK_NAME = "arc3_agi_boys_tree_effect_prior.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-agi-boys-tree-effect-prior"
KERNEL_TITLE = "ARC3 AGI Boys Tree Effect Prior"
OLD_TITLE = "ARC3 AGI Boys Tree System Prior"
MODULE_PROMPT_OLD = (
    "        line = (\n"
    '            "Local counterfactual direction prior (low-frequency private prior; "\n'
    '            f"may be wrong): prefer {ordered}. Ignore it if stronger observed "\n'
    '            "evidence points elsewhere."\n'
    "        )\n"
)
MODULE_PROMPT_NEW = (
    "        margin = advice.get(\"margin\")\n"
    "        margin_prefix = (\n"
    "            f\"margin={float(margin):.6f}; \"\n"
    "            if margin is not None\n"
    "            else \"\"\n"
    "        )\n"
    "        line = (\n"
    '            "Local counterfactual direction prior (low-frequency private prior; "\n'
    '            f"may be wrong): {margin_prefix}prefer {ordered}. Ignore it if "\n'
    '            "stronger observed evidence points elsewhere."\n'
    "        )\n"
)
MODULE_CACHE_TYPE_OLD = (
    "        self._cache: collections.OrderedDict[str, tuple[str, ...]] = (\n"
)
MODULE_CACHE_TYPE_NEW = (
    "        self._cache: collections.OrderedDict[\n"
    "            str, tuple[tuple[str, ...], float]\n"
    "        ] = (\n"
)
MODULE_CACHE_HIT_OLD = (
    "            if key in self._cache:\n"
    "                candidates = self._cache.pop(key)\n"
    "                self._cache[key] = candidates\n"
    "                self._status[\"cache_hits\"] += 1\n"
    "                self._status[\"injected\"] += 1\n"
    "                return {\"status\": \"cached\", \"actions\": list(candidates)}\n"
)
MODULE_CACHE_HIT_NEW = (
    "            if key in self._cache:\n"
    "                candidates, cached_margin = self._cache.pop(key)\n"
    "                self._cache[key] = (candidates, cached_margin)\n"
    "                self._status[\"cache_hits\"] += 1\n"
    "                self._status[\"injected\"] += 1\n"
    "                return {\n"
    "                    \"status\": \"cached\",\n"
    "                    \"actions\": list(candidates),\n"
    "                    \"margin\": cached_margin,\n"
    "                }\n"
)
MODULE_CACHE_STORE_OLD = "                self._cache[key] = candidates\n"
MODULE_CACHE_STORE_NEW = (
    "                self._cache[key] = (candidates, margin)\n"
)
SYSTEM_BRIDGE_SOURCE = r'''
_SYSTEM_PRIOR_USER_RE = _sys_re.compile(
    r"Local counterfactual direction prior[^\n]*",
    _sys_re.IGNORECASE,
)
_SYSTEM_PRIOR_RE = _sys_re.compile(
    r"(?:A read-only immediate-effect model predicts|"
    r"Previous action caused no visible change)[^\n]*",
    _sys_re.IGNORECASE,
)
_SYSTEM_PRIOR_ORDER_RE = _sys_re.compile(
    r"prefer ([^.\n]+)\.",
    _sys_re.IGNORECASE,
)
_SYSTEM_PRIOR_MARGIN_RE = _sys_re.compile(
    r"margin=([0-9.]+)",
    _sys_re.IGNORECASE,
)
_system_previous_prompt = _sys_agent.ToolAgent._build_user_prompt


@_sys_functools.wraps(_system_previous_prompt)
def _system_prompt_with_prior(self, action_num, **kwargs):
    prompt = _system_previous_prompt(
        self,
        action_num,
        **kwargs,
    )
    user_prior = _SYSTEM_PRIOR_USER_RE.search(prompt)
    prompt = _SYSTEM_PRIOR_USER_RE.sub("", prompt).rstrip()
    current_system = str(getattr(self, "_system_prompt", "") or "")
    current_system = _SYSTEM_PRIOR_RE.sub("", current_system).rstrip()
    if user_prior is not None:
        order_match = _SYSTEM_PRIOR_ORDER_RE.search(user_prior.group(0))
        if order_match is not None:
            ordered = order_match.group(1)
            margin_match = _SYSTEM_PRIOR_MARGIN_RE.search(
                user_prior.group(0)
            )
            if margin_match is not None:
                margin = float(margin_match.group(1))
                self._arc3_tree_last_margin = margin
            else:
                margin = float(
                    getattr(self, "_arc3_tree_last_margin", 0.0)
                )
            if margin >= 0.20:
                current_system += (
                    "\n\nPrevious action caused no visible change. "
                    "Highest immediate-effect candidates: "
                    f"{ordered.replace(', then ', ', ')}. "
                    "Test one before repeating that no-op."
                )
            else:
                current_system += (
                    "\n\nA read-only immediate-effect model predicts that "
                    f"{ordered.replace(', then ', ' and ')} are the two most "
                    "likely board-changing actions. If direct observation "
                    "contradicts neither, test one before repeating a no-op "
                    "action."
                )
    self._system_prompt = current_system
    return prompt


_system_previous_init = _sys_agent.ToolAgent.__init__


@_sys_functools.wraps(_system_previous_init)
def _system_init_with_prior(self, *args, **kwargs):
    _system_previous_init(self, *args, **kwargs)
    self._build_user_prompt = _system_prompt_with_prior.__get__(
        self,
        type(self),
    )


_sys_agent.ToolAgent._build_user_prompt = _system_prompt_with_prior
_sys_agent.ToolAgent.__init__ = _system_init_with_prior
_sys_agent._arc3_tree_system_prior_installed = True
'''


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _lines(value: str) -> list[str]:
    return value.splitlines(keepends=True)


def build_module_source() -> str:
    source = MODALITY_ADVISOR_MODULE.read_text(encoding="utf-8")
    replacements = (
        (MODULE_PROMPT_OLD, MODULE_PROMPT_NEW, "prompt margin marker"),
        (MODULE_CACHE_TYPE_OLD, MODULE_CACHE_TYPE_NEW, "cache type"),
        (MODULE_CACHE_HIT_OLD, MODULE_CACHE_HIT_NEW, "cache hit margin"),
        (MODULE_CACHE_STORE_OLD, MODULE_CACHE_STORE_NEW, "cache store margin"),
    )
    for old, new, label in replacements:
        if source.count(old) != 1:
            raise RuntimeError(f"cannot locate {label}")
        source = source.replace(old, new, 1)
    return source


def build_notebook() -> dict[str, Any]:
    if _sha256(BASE_NOTEBOOK) != BASE_NOTEBOOK_SHA256:
        raise RuntimeError("system-prior base notebook hash changed")
    notebook = json.loads(BASE_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    title = _source(cells[0])
    if title.count(OLD_TITLE) != 1:
        raise RuntimeError("expected exactly one old candidate title")
    cells[0]["source"] = _lines(title.replace(OLD_TITLE, KERNEL_TITLE, 1))

    module_cells = [
        index
        for index, cell in enumerate(cells)
        if _source(cell).startswith(
            "%%writefile /kaggle/arc3_tree_direction_advisor.py"
        )
    ]
    if module_cells != [40]:
        raise RuntimeError(f"expected module cell 40: {module_cells}")
    module_source = _source(cells[40])
    cells[40]["source"] = _lines(
        module_source.split("\n", 1)[0]
        + "\n"
        + build_module_source()
    )

    activation_cells = [
        index
        for index, cell in enumerate(cells)
        if "ARC3_TREE_DIRECTION_ADVISOR_STATUS" in _source(cell)
    ]
    if activation_cells != [41]:
        raise RuntimeError(f"expected activation cell 41: {activation_cells}")
    activation = _source(cells[41])
    start = activation.find("_SYSTEM_PRIOR_USER_RE =")
    start = activation.rfind("\n", 0, start) + 1
    marker = "_sys_agent._arc3_tree_system_prior_installed = True"
    installed = activation.find(marker)
    if start < 0 or installed < start:
        raise RuntimeError("cannot locate system bridge block")
    end = installed + len(marker)
    bridge = "".join(
        "        " + line if line.strip() else line
        for line in SYSTEM_BRIDGE_SOURCE.lstrip("\n").splitlines(
            keepends=True
        )
    ).rstrip()
    cells[41]["source"] = _lines(
        activation[:start] + bridge + activation[end:]
    )
    changed = [40, 41]
    notebook["cells"] = cells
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
        raise RuntimeError(f"candidate output already exists: {output_dir}")
    notebook = build_notebook()
    module_source = build_module_source()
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
        "# ARC3 AGI Boys Tree Effect Prior\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Runtime base: `arc3_agi_boys_tree_system_prior`\n"
        "- Public lineage: AGI Boys v83\n"
        "- Prompt channel: system message\n"
        "- Prior wording: tiered short/long immediate-effect evidence\n"
        "- Runtime trigger margin: `0.04`\n"
        "- Strong short-prior margin: `0.20`\n"
        "- MOUSE-last abstain: enabled\n"
        "- Non-SPACE second-choice reorder: enabled\n"
        "- Push/dev/scoring authorization: NOT GRANTED\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "promotion_status": "local_candidate_pending_dev",
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
        "base": {
            "candidate": BASE_DIR.name,
            "notebook_sha256": BASE_NOTEBOOK_SHA256,
            "public_lineage": "romantamrazov/the-agi-boys-i-am-better v83",
            "public_score": 35.35,
        },
        "single_treatment": {
            "name": "tiered_effect_system_prior",
            "changed_cells": [40, 41],
            "module_sha256": hashlib.sha256(
                module_source.encode("utf-8")
            ).hexdigest(),
            "prompt_channel": "system",
            "old_proxy_game_macro_delta": 0.025993883792048922,
            "new_proxy_game_macro_delta": 0.2706422018348623,
            "new_proxy_game_wins": 2,
            "new_proxy_game_ties": 4,
            "new_proxy_game_losses": 0,
            "new_proxy_bootstrap_95": [0.0, 0.6039755351681957],
            "evidence": "research/ARC3_TREE_PROMPT_TIERED_QWEN_20261031.json",
            "crosscheck_proxy_game_macro_delta": 0.11126401630988789,
            "crosscheck_proxy_game_wins": 3,
            "crosscheck_proxy_game_ties": 3,
            "crosscheck_proxy_game_losses": 0,
            "crosscheck_evidence": (
                "research/"
                "ARC3_TREE_PROMPT_SHORT_MARGIN_ADVISOR_QWEN_20261031.json"
            ),
            "expanded_noop_proxy_states": 191,
            "expanded_noop_proxy_games": 13,
            "expanded_noop_proxy_batch_size": 1,
            "expanded_noop_proxy_game_macro_delta": 0.35103033921166676,
            "expanded_noop_proxy_game_wins": 10,
            "expanded_noop_proxy_game_ties": 3,
            "expanded_noop_proxy_game_losses": 0,
            "expanded_noop_proxy_bootstrap_95": [
                0.20804661549399814,
                0.5047574454387729
            ],
            "expanded_noop_proxy_evidence": (
                "research/"
                "ARC3_TREE_PROMPT_TIERED_EXPANDED_NOOP_BATCH1_"
                "QWEN_20261031.json"
            ),
            "expanded_noop_batch4_delta": 0.3272476998326972,
            "expanded_noop_batch4_bootstrap_95": [
                0.18005959382106168,
                0.4892054464693427
            ],
            "expanded_noop_crosscheck_delta": 0.13264422212074667,
            "expanded_noop_crosscheck_wins": 7,
            "expanded_noop_crosscheck_ties": 5,
            "expanded_noop_crosscheck_losses": 1,
            "expanded_noop_crosscheck_evidence": (
                "research/"
                "ARC3_TREE_PROMPT_TIERED_EXPANDED_ADVISOR_"
                "QWEN_20261031.json"
            ),
            "read_only": True,
            "fail_open": True,
            "top_k": 2,
            "min_margin": 0.04,
            "strong_short_margin": 0.20,
            "skip_mouse_repeat": True,
            "prefer_non_space_second": True,
        },
        "files": {
            name: {
                "path": str(path),
                "sha256": _sha256(path),
                "bytes": path.stat().st_size,
            }
            for name, path in paths.items()
            if name != "manifest"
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
