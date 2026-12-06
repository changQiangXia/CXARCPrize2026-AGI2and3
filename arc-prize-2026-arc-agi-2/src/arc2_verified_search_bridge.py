"""Task-ID-free bridge to the MIT-0 public verified CPU program search."""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
import hashlib
import json

import numpy as np

import verified_solver


# These symbolic programs were the only programs with at least one exact
# prediction and zero wrong predictions across all 1,000 public training tasks.
# Programs that were exact at least once but wrong elsewhere are excluded.
# This is a program-level audit, not a task-ID or answer lookup.
VERIFIED_PROGRAM_ALLOWLIST = frozenset(
    {
        "complete_mirror_crop",
        "connect_lines",
        "crop_nonbg |> dedup_lines",
        "crop_nonbg |> upscale2",
        "crop_obj[largest,4c] |> crop_nonbg",
        "crop_obj[largest,8m]",
        "crop_obj[most_colours,8m]",
        "crop_obj[smallest,4c]",
        "crop_obj[unique_colour,4c]",
        "crop_obj[unique_colour,4c] |> dedup_lines",
        "dedup_lines",
        "dedup_lines |> drop_bg_lines",
        "denoise",
        "fill_enclosed |> colour_map",
        "fliplr",
        "fliplr |> crop_nonbg",
        "flipud",
        "gravity_down",
        "gravity_left |> gravity_up |> local_rule[box]",
        "gravity_up",
        "gravity_up |> gravity_right |> local_rule[box]",
        "halves_or |> colour_map",
        "halves_xor |> colour_map",
        "input |> abstract_rule[cross]",
        "input |> colour_map",
        "input |> local_rule[cross]",
        "input |> recolour_objects[size]",
        "input |> recolour_objects[size_rank]",
        "mirror_du",
        "mirror_rl |> tileflip1x2_lr",
        "rays_d |> connect_lines |> abstract_rule[cross]",
        "rays_l |> rays_ud |> abstract_rule[cross]",
        "rays_udlr |> abstract_rule[cross]",
        "rays_udlr |> fill_enclosed |> colour_map",
        "rot180 |> tileflip2x2_both",
        "rot180 |> tileflip3x3_both",
        "symmetrize_lr |> split_left",
        "symmetrize_rot180",
        "tileflip1x2_lr",
        "tileflip1x2_ud",
        "tileflip1x2_ud |> drop_bg_lines",
        "tileflip2x1_ud",
        "tileflip2x2_both",
        "tileflip2x2_lr |> most_common_obj",
        "tileflip2x2_rowlr |> most_common_obj",
        "transpose",
    }
)


def valid_grid(grid: object) -> bool:
    if not isinstance(grid, np.ndarray):
        return False
    return (
        grid.ndim == 2
        and 1 <= grid.shape[0] <= 30
        and 1 <= grid.shape[1] <= 30
        and np.issubdtype(grid.dtype, np.integer)
        and int(grid.min()) >= 0
        and int(grid.max()) <= 9
    )


def content_key(
    task: dict,
    test_input: list[list[int]],
) -> str:
    payload = {
        "train": task["train"],
        "test_input": test_input,
    }
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _task_key(task: dict) -> str:
    encoded = json.dumps(
        task,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def solve_task_agreed(
    task: dict,
    *,
    max_depth: int = 2,
    time_limit: float = 3.0,
    max_states: int = 20000,
    beam: int = 80,
) -> dict:
    task_token = _task_key(task)
    result = verified_solver.solve_task(
        task,
        task_token,
        max_depth=max_depth,
        time_limit=time_limit,
        max_states=max_states,
        beam=beam,
    )
    outputs = []
    for index, test_case in enumerate(task["test"]):
        predictions = []
        for fit in result.fits:
            if index >= len(fit.test_out):
                continue
            grid = fit.test_out[index]
            if grid is None or not valid_grid(grid):
                continue
            key = (tuple(grid.shape), grid.tobytes())
            if all(existing["key"] != key for existing in predictions):
                predictions.append(
                    {
                        "key": key,
                        "grid": grid.astype(int).tolist(),
                        "program": fit.program,
                        "cost": float(fit.cost),
                    }
                )
        agreed = (
            predictions[0]
            if len(predictions) == 1
            else None
        )
        outputs.append(
            {
                "content_key": content_key(
                    task,
                    test_case["input"],
                ),
                "grid": agreed["grid"] if agreed is not None else None,
                "program": agreed["program"] if agreed is not None else None,
                "cost": agreed["cost"] if agreed is not None else None,
                "distinct_verified": len(predictions),
            }
        )
    return {
        "task_token": task_token,
        "outputs": outputs,
        "fits": len(result.fits),
        "states": int(result.n_states),
        "elapsed_seconds": float(result.elapsed),
        "timed_out": bool(result.timed_out),
    }


def _worker(payload: dict) -> dict:
    return solve_task_agreed(
        payload["task"],
        max_depth=payload["max_depth"],
        time_limit=payload["time_limit"],
        max_states=payload["max_states"],
        beam=payload["beam"],
    )


def build_cache(
    tasks: dict[str, dict],
    *,
    workers: int = 4,
    max_depth: int = 2,
    time_limit: float = 3.0,
    max_states: int = 20000,
    beam: int = 80,
) -> tuple[dict, dict]:
    payloads = [
        {
            "task": task,
            "max_depth": max_depth,
            "time_limit": time_limit,
            "max_states": max_states,
            "beam": beam,
        }
        for _, task in sorted(tasks.items())
    ]
    records = []
    with ProcessPoolExecutor(max_workers=max(1, workers)) as executor:
        records.extend(executor.map(_worker, payloads))

    cache = {}
    raw_agreed = 0
    rejected_unlisted_program = 0
    rejected_invalid_grid = 0
    for record in records:
        for output in record["outputs"]:
            if output["grid"] is None:
                continue
            raw_agreed += 1
            if output["program"] not in VERIFIED_PROGRAM_ALLOWLIST:
                rejected_unlisted_program += 1
                continue
            grid = np.asarray(output["grid"])
            if valid_grid(grid):
                cache[output["content_key"]] = {
                    "grid": output["grid"],
                    "program": output["program"],
                    "cost": output["cost"],
                }
            else:
                rejected_invalid_grid += 1
    receipt = {
        "tasks": len(records),
        "tasks_with_fits": sum(record["fits"] > 0 for record in records),
        "outputs_with_agreed_raw": raw_agreed,
        "outputs_with_agreed": len(cache),
        "rejected_unlisted_program": rejected_unlisted_program,
        "rejected_invalid_grid": rejected_invalid_grid,
        "timed_out_tasks": sum(record["timed_out"] for record in records),
        "elapsed_seconds": sum(
            record["elapsed_seconds"] for record in records
        ),
        "settings": {
            "workers": workers,
            "max_depth": max_depth,
            "time_limit": time_limit,
            "max_states": max_states,
            "beam": beam,
        },
    }
    return cache, receipt
