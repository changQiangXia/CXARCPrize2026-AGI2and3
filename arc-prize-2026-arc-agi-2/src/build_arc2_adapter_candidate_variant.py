"""Create an immutable adapter candidate by exact substitution from a template."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_DIR = ROOT / "kaggle_kernels" / "candidate_arc2_adapter_diversity_astra"
TEMPLATE_DATASET = "intoxicatinglips/arc2-nabidnur-sft-rot4-r256"
TEMPLATE_ADAPTER_SHA256 = (
    "e975ff4847fba125b210546ea9090d4466fabab22828dc108eb37b49ac3b8546"
)
TEMPLATE_KERNEL_ID = "intoxicatinglips/arc2-adapter-diversity-astra"
TEMPLATE_KERNEL_TITLE = "ARC2 Adapter Diversity Astra"
TEMPLATE_DEV_TASKS = "31f7f899,8f3a5a89,6e453dd6"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _replace(value: Any, replacements: dict[str, str]) -> Any:
    if isinstance(value, str):
        for old, new in replacements.items():
            value = value.replace(old, new)
        return value
    if isinstance(value, list):
        return [_replace(item, replacements) for item in value]
    if isinstance(value, dict):
        return {
            key: _replace(item, replacements)
            for key, item in value.items()
        }
    return value


def transform(
    *,
    adapter_dataset: str,
    adapter_sha256: str,
    kernel_id: str,
    kernel_title: str,
    dev_tasks: str,
    evidence: dict[str, Any] | None = None,
) -> tuple[dict, dict, dict, dict[str, bool]]:
    if len(adapter_sha256) != 64 or any(
        character not in "0123456789abcdef"
        for character in adapter_sha256
    ):
        raise ValueError("adapter SHA-256 must be 64 lowercase hex characters")
    parts = adapter_dataset.split("/")
    if len(parts) != 2 or not all(parts):
        raise ValueError("adapter dataset must be owner/slug")
    if len(kernel_id.split("/")) != 2:
        raise ValueError("kernel ID must be owner/slug")
    dev_task_list = [item.strip() for item in dev_tasks.split(",") if item.strip()]
    if not dev_task_list or len(dev_task_list) != len(set(dev_task_list)):
        raise ValueError("dev tasks must be non-empty and unique")
    replacements = {
        TEMPLATE_DATASET: adapter_dataset,
        TEMPLATE_ADAPTER_SHA256: adapter_sha256,
        TEMPLATE_KERNEL_ID: kernel_id,
        TEMPLATE_KERNEL_TITLE: kernel_title,
        TEMPLATE_DEV_TASKS: ",".join(dev_task_list),
    }
    notebook = _replace(
        json.loads((TEMPLATE_DIR / "source.ipynb").read_text(encoding="utf-8")),
        replacements,
    )
    metadata = _replace(
        json.loads(
            (TEMPLATE_DIR / "kernel-metadata.json").read_text(encoding="utf-8")
        ),
        replacements,
    )
    manifest = _replace(
        json.loads(
            (TEMPLATE_DIR / "candidate_manifest.json").read_text(encoding="utf-8")
        ),
        replacements,
    )
    source_text = "\n".join(
        "".join(cell.get("source", []))
        for cell in notebook["cells"]
        if cell.get("cell_type") == "code"
    )
    joined = (
        json.dumps(notebook, sort_keys=True)
        + json.dumps(metadata, sort_keys=True)
        + json.dumps(manifest, sort_keys=True)
    )
    checks = {
        "new_dataset_present": adapter_dataset in joined,
        "new_sha_present": adapter_sha256 in joined,
        "old_dataset_absent": TEMPLATE_DATASET not in joined,
        "old_sha_absent": TEMPLATE_ADAPTER_SHA256 not in joined,
        "metadata_dataset_exact": metadata.get("dataset_sources")
        == [adapter_dataset],
        "metadata_kernel_id_exact": metadata.get("id") == kernel_id,
        "metadata_title_exact": metadata.get("title") == kernel_title,
        "dev_tasks_exact": ",".join(dev_task_list) in joined,
        "attempt1_frozen": (
            'submission[task_id][index]["attempt_1"] = ranked[0].tolist()'
            in source_text
        ),
        "fail_open": (
            "global adapter load failed; fail open" in source_text
            and "Astra expert fail-open" in source_text
        ),
        "no_credentials": not any(
            marker in joined
            for marker in ("KAGGLE_API_TOKEN", "KAGGLE_KEY", "access_token")
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(f"variant construction failed: {checks}")
    template_checks = manifest.get("construction_checks", {})
    template_evidence = manifest.pop("evidence", None)
    manifest["variant"] = {
        "template": str(TEMPLATE_DIR),
        "template_dataset": TEMPLATE_DATASET,
        "template_adapter_sha256": TEMPLATE_ADAPTER_SHA256,
        "adapter_dataset": adapter_dataset,
        "adapter_sha256": adapter_sha256,
        "kernel_id": kernel_id,
        "kernel_title": kernel_title,
        "dev_tasks": dev_task_list,
    }
    manifest["template_construction_checks"] = template_checks
    manifest["construction_checks"] = {**template_checks, **checks}
    manifest["template_evidence"] = template_evidence
    manifest["evidence"] = (
        evidence
        if evidence is not None
        else {"status": "variant_not_yet_evaluated"}
    )
    manifest["authorization"] = {
        "kernel_push_authorized": False,
        "remote_dev_authorized": False,
        "competition_submission_authorized": False,
    }
    return notebook, metadata, manifest, checks


def build(
    *,
    adapter_dataset: str,
    adapter_sha256: str,
    output_dir: Path,
    kernel_id: str,
    kernel_title: str,
    dev_tasks: str,
    evidence: dict[str, Any] | None = None,
) -> dict:
    if output_dir.exists() and any(output_dir.iterdir()):
        raise RuntimeError(f"output directory is not empty: {output_dir}")
    notebook, metadata, manifest, checks = transform(
        adapter_dataset=adapter_dataset,
        adapter_sha256=adapter_sha256,
        kernel_id=kernel_id,
        kernel_title=kernel_title,
        dev_tasks=dev_tasks,
        evidence=evidence,
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    notebook_path = output_dir / "source.ipynb"
    metadata_path = output_dir / "kernel-metadata.json"
    notebook_path.write_text(
        json.dumps(notebook, indent=1) + "\n",
        encoding="utf-8",
    )
    metadata_path.write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    manifest["files"] = {
        "notebook": {
            "path": str(notebook_path.resolve()),
            "sha256": _sha(notebook_path),
        },
        "metadata": {
            "path": str(metadata_path.resolve()),
            "sha256": _sha(metadata_path),
        },
    }
    manifest["candidate"] = str(output_dir.resolve())
    manifest["created_at"] = datetime.now(timezone.utc).isoformat()
    manifest_path = output_dir / "candidate_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return {
        **manifest,
        "checks": checks,
        "manifest_sha256": _sha(manifest_path),
    }


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--adapter-dataset", required=True)
    parser.add_argument("--adapter-sha256", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--kernel-id", required=True)
    parser.add_argument("--kernel-title", required=True)
    parser.add_argument("--dev-tasks", required=True)
    parser.add_argument("--evidence-json", type=Path)
    args = parser.parse_args()
    evidence = (
        json.loads(args.evidence_json.read_text(encoding="utf-8"))
        if args.evidence_json is not None
        else None
    )
    print(
        json.dumps(
            build(
                adapter_dataset=args.adapter_dataset,
                adapter_sha256=args.adapter_sha256,
                output_dir=args.output_dir.resolve(),
                kernel_id=args.kernel_id,
                kernel_title=args.kernel_title,
                dev_tasks=args.dev_tasks,
                evidence=evidence,
            ),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
