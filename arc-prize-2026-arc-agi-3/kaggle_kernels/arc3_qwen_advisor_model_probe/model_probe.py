from __future__ import annotations

import importlib.metadata
import json
import numbers
import os
import sys
import time
import traceback
from pathlib import Path
from typing import Any


started = time.time()
payload: dict[str, Any] = {
    "started_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
}
for package in ("torch", "transformers", "pillow", "bitsandbytes"):
    try:
        payload[package] = importlib.metadata.version(package)
    except importlib.metadata.PackageNotFoundError:
        payload[package] = None

if not hasattr(numbers, "_IntegralLike"):
    numbers._IntegralLike = numbers.Integral  # type: ignore[attr-defined]
try:
    import PIL._typing as pil_typing

    if not hasattr(pil_typing, "_Ink"):
        pil_typing._Ink = Any  # type: ignore[attr-defined]
except Exception as exc:
    payload["pil_typing_patch_error"] = f"{type(exc).__name__}: {exc}"

model_dir = Path(
    "/kaggle/input/datasets/intoxicatinglips/"
    "arc3-qwen3-1-7b-action-advisor-v1"
)
dependency_root = model_dir
input_root = Path("/kaggle/input")
input_roots = {
    input_root / "datasets/intoxicatinglips/arc3-qwen-advisor-deps-v1",
    input_root / "arc3-qwen-advisor-deps-v1",
}
input_roots.update(
    path
    for path in input_root.glob("**/arc3-qwen-advisor-deps-v1")
    if path.is_dir()
)
payload["dependency_dataset_roots"] = sorted(map(str, input_roots))
bundle = None
for deps_root in sorted(input_roots):
    for candidate in (
        deps_root / "bitsandbytes_bundle",
        deps_root / "bitsandbytes_bundle.zip",
    ):
        if candidate.exists():
            bundle = candidate
            break
    if bundle is not None:
        break
payload["dependency_bundle"] = str(bundle) if bundle is not None else None
if bundle is not None and bundle.is_dir():
    dependency_root = bundle
elif bundle is not None and bundle.is_file():
    import zipfile

    dependency_root = Path("/kaggle/working/arc3_qwen_advisor_deps")
    if not (dependency_root / "bitsandbytes" / "__init__.py").is_file():
        dependency_root.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(bundle) as archive:
            archive.extractall(dependency_root)
for dependency_path in (str(dependency_root), str(model_dir)):
    if dependency_path not in sys.path:
        sys.path.insert(0, dependency_path)
payload["model_dir"] = str(model_dir)
payload["sys_path_head"] = sys.path[:4]
payload["dependency_root"] = str(dependency_root)
payload["dependency_root_entries"] = (
    sorted(path.name for path in dependency_root.iterdir())[:40]
    if dependency_root.is_dir()
    else []
)
payload["model_files"] = {
    path.name: path.stat().st_size
    for path in sorted(model_dir.iterdir())
    if path.is_file()
} if model_dir.is_dir() else {}

import torch
payload["torch"] = torch.__version__
payload["cuda_available"] = torch.cuda.is_available()
try:
    import bitsandbytes as bnb

    payload["bitsandbytes_import"] = {
        "ok": True,
        "version": getattr(bnb, "__version__", None),
        "path": getattr(bnb, "__file__", None),
    }
except Exception:
    payload["bitsandbytes_import"] = {
        "ok": False,
        "traceback": traceback.format_exc(),
    }
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
)

torch.set_num_threads(4)
tokenizer = AutoTokenizer.from_pretrained(model_dir, local_files_only=True)
if tokenizer.pad_token_id is None:
    tokenizer.pad_token = tokenizer.eos_token
probe_path = Path("/kaggle/working/model_probe.json")
probe_path.write_text(
    json.dumps(payload, indent=2, sort_keys=True) + "\n",
    encoding="utf-8",
)
print(json.dumps(payload, indent=2, sort_keys=True), flush=True)
model = AutoModelForCausalLM.from_pretrained(
    model_dir,
    local_files_only=True,
    torch_dtype=torch.bfloat16,
    device_map={"": "cpu"},
    low_cpu_mem_usage=True,
)
model.eval()
prompt = (
    "You are an ARC-AGI-3 planner. The board is unchanged after UP. "
    'Return JSON {"action":"DOWN"}. Assistant: {"action":"'
)
inputs = tokenizer(prompt, return_tensors="pt").to("cpu")
with torch.inference_mode():
    generation = model.generate(
        **inputs,
        max_new_tokens=4,
        do_sample=False,
        pad_token_id=tokenizer.pad_token_id,
        eos_token_id=tokenizer.eos_token_id,
    )
width = inputs["input_ids"].shape[1]
payload.update(
    {
        "status": "ok",
        "generated": tokenizer.decode(
            generation[0, width:],
            skip_special_tokens=True,
        ),
        "elapsed_seconds": time.time() - started,
        "completed_at_utc": time.strftime(
            "%Y-%m-%dT%H:%M:%SZ", time.gmtime()
        ),
    }
)
probe_path.write_text(
    json.dumps(payload, indent=2, sort_keys=True) + "\n",
    encoding="utf-8",
)
print(json.dumps(payload, indent=2, sort_keys=True))
