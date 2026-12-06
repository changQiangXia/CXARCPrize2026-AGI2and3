"""Union of exact_rule_library_plus and cached verified-search programs."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import exact_rule_library_plus


_CACHE = None
_CACHE_PATH = None


def _content_key(
    task: dict,
    test_input: list[list[int]],
) -> str:
    encoded = json.dumps(
        {"train": task["train"], "test_input": test_input},
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _cache():
    global _CACHE, _CACHE_PATH
    path = Path(
        os.environ.get(
            "ARC_VERIFIED_SEARCH_CACHE",
            "/kaggle/working/verified_search_predictions.json",
        )
    )
    if _CACHE is None or path != _CACHE_PATH:
        try:
            _CACHE = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            _CACHE = {}
        _CACHE_PATH = path
    return _CACHE


def exact_predictions(
    task: dict,
    test_input: list[list[int]],
) -> dict:
    predictions = exact_rule_library_plus.exact_predictions(
        task,
        test_input,
    )
    entry = _cache().get(_content_key(task, test_input))
    if entry and valid_grid(entry.get("grid")):
        predictions[
            "verified_search:" + str(entry.get("program"))
        ] = entry["grid"]
    return predictions


def valid_grid(grid: object) -> bool:
    return exact_rule_library_plus.valid_grid(grid)
