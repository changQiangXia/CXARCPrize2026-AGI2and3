"""Configure a single-game, non-submission ARC-AGI-3 development run."""

from __future__ import annotations

import argparse
import ast
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_duck_dprime"
    / "candidate_duck_dprime.ipynb"
)


def source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else value


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--game", default="wa30")
    parser.add_argument(
        "--games",
        default="",
        help="comma-separated panel; overrides --game",
    )
    parser.add_argument("--runtime-seconds", type=int, default=20 * 60)
    parser.add_argument(
        "--outer-concurrency",
        type=int,
        default=0,
        help="outer session limit; 0 admits every configured dev game",
    )
    args = parser.parse_args()
    if args.runtime_seconds < 60:
        raise SystemExit("--runtime-seconds must be at least 60")

    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    cells = [
        cell
        for cell in notebook["cells"]
        if cell["cell_type"] == "code"
        and "demo_excluded_games = [] if TRUE_SUBMISSION else [" in source(cell)
    ]
    if len(cells) != 1:
        raise RuntimeError(f"expected one dev config cell, found {len(cells)}")
    text = source(cells[0])

    requested_games = [
        game.strip() for game in args.games.split(",") if game.strip()
    ]
    if not requested_games:
        requested_games = [args.game]
    text = re.sub(
        r"(?m)^DEV_GAME = .+$",
        "",
        text,
        count=1,
    )
    text = re.sub(
        r"(?m)^DEV_GAMES = .+\nDEV_CONCURRENCY = .+\n",
        "",
        text,
        count=1,
    )
    text = re.sub(
        r"(?m)^DEV_RUNTIME_S = .+$",
        f"DEV_RUNTIME_S = {args.runtime_seconds}",
        text,
        count=1,
    )
    outer_concurrency = (
        "len(DEV_GAMES)"
        if args.outer_concurrency == 0
        else str(max(1, args.outer_concurrency))
    )
    config_anchor = (
        f"DEV_GAMES = {requested_games!r}\n"
        f"DEV_CONCURRENCY = {outer_concurrency}\n"
    )
    if "DEV_RUNTIME_S =" not in text:
        anchor = "bm.game_weights = None\n"
        if text.count(anchor) != 1:
            raise RuntimeError("dev config anchor did not occur exactly once")
        text = text.replace(
            anchor,
            anchor
            + config_anchor
            + f"DEV_RUNTIME_S = {args.runtime_seconds}\n",
        )
    else:
        anchor = "bm.game_weights = None\n"
        if text.count(anchor) != 1:
            raise RuntimeError("dev config anchor did not occur exactly once")
        text = text.replace(anchor, anchor + config_anchor, 1)

    match = re.search(
        r"(?m)^demo_excluded_games = .+$",
        text,
    )
    if match is None:
        raise RuntimeError("single-line demo game list was not found")
    line = match.group(0)
    if " if g not in DEV_GAMES]" in line:
        list_text = line.split("else [g for g in ", 1)[1].split(
            " if g not in DEV_GAMES]", 1
        )[0]
    elif "else [g for g in " in line:
        list_text = line.split("else [g for g in ", 1)[1].split(
            " if g != DEV_GAME]", 1
        )[0]
    else:
        list_text = line.split("else ", 1)[1]
    game_ids = list(ast.literal_eval(list_text))
    public_audit = json.loads(
        (ROOT / "research" / "public_audit_100.json").read_text()
    )
    all_game_ids = sorted(
        {record["game_id"] for record in public_audit["records"]}
    )
    missing = sorted(set(requested_games) - set(all_game_ids))
    if missing:
        raise RuntimeError(f"dev games are not in the public game list: {missing}")
    replacement = (
        "demo_excluded_games = [] if TRUE_SUBMISSION else "
        f"[g for g in {all_game_ids!r} if g not in DEV_GAMES]"
    )
    text = text[: match.start()] + replacement + text[match.end() :]

    runtime_line = (
        "bm.solver.max_runtime_s_per_game = 5*60  "
        "# rehearsal only proves the run completes"
    )
    if runtime_line in text:
        text = text.replace(
            runtime_line,
            "bm.solver.max_runtime_s_per_game = DEV_RUNTIME_S",
        )
    if "bm.solver.max_runtime_s_per_game = DEV_RUNTIME_S" not in text:
        raise RuntimeError("dev runtime assignment was not found")
    concurrency_line = (
        "bm.solver.concurrency = "
        "(25 - len(demo_excluded_games)) * bm.n_passes"
    )
    if concurrency_line in text:
        text = text.replace(
            concurrency_line,
            "bm.solver.concurrency = DEV_CONCURRENCY",
        )
    if "bm.solver.concurrency = DEV_CONCURRENCY" not in text:
        raise RuntimeError("dev concurrency assignment was not found")
    cells[0]["source"] = text

    setup_cells = [
        cell
        for cell in notebook["cells"]
        if cell["cell_type"] == "code"
        and "setup_env = {" in source(cell)
        and "if USE_PRIORITY_SCHEDULING: setup_env.update({" in source(cell)
    ]
    if len(setup_cells) != 1:
        raise RuntimeError(
            f"expected one priority setup_env cell, found {len(setup_cells)}"
        )
    setup_text = source(setup_cells[0])
    diagnostic_line = (
        "    'ARC3_DIAG_CONCURRENCY': "
        "'1' if not TRUE_SUBMISSION else '0',\n"
    )
    setup_text = re.sub(
        r"(?m)^    'ARC3_DIAG_CONCURRENCY': .+\n",
        "",
        setup_text,
    )
    priority_header = "if USE_PRIORITY_SCHEDULING: setup_env.update({\n"
    if setup_text.count(priority_header) != 1:
        raise RuntimeError("priority environment block was not found")
    setup_text = setup_text.replace(
        priority_header,
        priority_header + diagnostic_line,
        1,
    )
    setup_cells[0]["source"] = setup_text

    NOTEBOOK.write_text(
        json.dumps(notebook, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
    )
    print(
        f"configured non-submission dev run: games={requested_games} "
        f"concurrency={outer_concurrency} "
        f"runtime={args.runtime_seconds}s"
    )


if __name__ == "__main__":
    main()
