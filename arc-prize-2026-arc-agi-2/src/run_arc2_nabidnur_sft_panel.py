"""Run the public-corpus SFT adapter on the fixed matched ARC2 panel."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import src.run_arc2_global_meta_sft_panel as panel  # noqa: E402


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--adapter",
        type=Path,
        default=(
            ROOT
            / "models"
            / "arc2_nabidnur_sft4000_steps2000_rank256"
        ),
    )
    parser.add_argument(
        "--work-root",
        type=Path,
        default=ROOT / "research" / "arc2_nabidnur_sft_panel",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "research" / "ARC2_NABIDNUR_SFT_PANEL_20261101.json",
    )
    parser.add_argument("--minutes", type=int, default=90)
    parser.add_argument(
        "--stage",
        choices=("prepare", "run", "audit", "all"),
        default="all",
    )
    args = parser.parse_args()
    adapter = args.adapter.resolve()
    work_root = args.work_root.resolve()
    if not (adapter / "adapter_model.safetensors").is_file():
        raise SystemExit(f"missing adapter: {adapter}")
    if work_root.exists() and any(work_root.iterdir()) and args.stage != "audit":
        raise SystemExit(f"non-empty work root: {work_root}")
    panel.ADAPTER = adapter
    panel.ROOT_OUT = work_root
    panel.WORK = work_root / "work"
    panel.OUTPUT = args.output.resolve()

    if args.stage == "prepare":
        print(json.dumps(panel.prepare(), indent=2, sort_keys=True))
        return
    if args.stage in ("run", "all"):
        print(
            json.dumps(
                panel.run(args.minutes),
                indent=2,
                sort_keys=True,
            )
        )
    if args.stage in ("audit", "all"):
        report = panel.audit()
        report["adapter"] = str(adapter)
        report["adapter_sha256"] = _sha(
            adapter / "adapter_model.safetensors"
        )
        report["experiment_id"] = "ARC2_NABIDNUR_SFT_PANEL"
        panel.OUTPUT.write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
