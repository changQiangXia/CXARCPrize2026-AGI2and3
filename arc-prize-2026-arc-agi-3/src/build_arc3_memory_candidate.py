"""Build the ARC3 exact-base plus solved-level-memory candidate."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BASE_NOTEBOOK = (
    ROOT
    / "research"
    / "public_arc3"
    / "dfranzen"
    / "v001__scriptVersionId-354090904"
    / "source.ipynb"
)
BASE_SHA256 = "0c1680f6ea68fd4fa8ec6d92f6588be82a58f58cc1e0e94cb612aead74af5e6c"
MEMORY_MODULE = ROOT / "src" / "solved_level_memory.py"
HARNESS_PATCH = ROOT / "research" / "dprime_harness_changes.patch"
OUTPUT_DIR = ROOT / "kaggle_kernels" / "candidate_duck_memory"
NOTEBOOK_NAME = "candidate_duck_memory.ipynb"
RTX_DOCKER_IMAGE = (
    "gcr.io/kaggle-private-byod/python@"
    "sha256:57e612b484cf3df5026ee4dcc3cb176974b22b2bc0937fb1e16132a8be4cb13c"
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else value


def _lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def _replace_once(
    source: str,
    old: str,
    new: str,
    label: str,
) -> str:
    if source.count(old) != 1:
        raise RuntimeError(f"{label} marker must occur exactly once")
    return source.replace(old, new, 1)


def _harden_launcher(source: str) -> str:
    old_driver = '''if not (libdir / "libcuda.so").exists():
    candidates = []
    for directory in ("/usr/local/nvidia/lib64", "/usr/local/nvidia/lib", "/usr/lib/x86_64-linux-gnu", "/usr/lib64"):
        candidates += sorted(p for p in Path(directory).glob("libcuda.so*") if p.is_file())
    if not candidates:
        code = 'import torch; torch.cuda.init(); print(open("/proc/self/maps").read())'
        maps = run([PYTHON, "-c", code], env=install_env).stdout
        candidates = [Path(p) for p in re.findall(r"(/[^\\s]*libcuda\\.so[^\\s]*)", maps)]
    if not candidates: raise RuntimeError("GPU driver libcuda.so not found")
    link = libdir / "libcuda.so"
    if link.is_symlink(): link.unlink()
    link.symlink_to(candidates[0].resolve())
'''
    new_driver = '''# The wheelhouse may contain a non-empty but unusable libcuda stub, so a
# plain exists() test is insufficient. Always replace both driver names with a
# non-empty host driver and remove system sitecustomize from the venv path.
clean_py_dir = Path(PREFIX) / "clean_python"
clean_py_dir.mkdir(parents=True, exist_ok=True)
(clean_py_dir / "sitecustomize.py").write_text("# Isolated sitecustomize\\n")
for pdir in Path(VENV).glob("lib/python*/site-packages"):
    (pdir / "sitecustomize.py").write_text("# Isolated venv sitecustomize\\n")

candidates = []
for directory in (
    "/usr/local/nvidia/lib64",
    "/usr/local/nvidia/lib",
    "/usr/lib/x86_64-linux-gnu",
    "/usr/lib64",
):
    candidates += [
        path
        for path in Path(directory).glob("libcuda.so*")
        if path.is_file()
        and path.stat().st_size > 0
        and "stub" not in str(path).lower()
    ]
if not candidates:
    code = 'import torch; torch.cuda.init(); print(open("/proc/self/maps").read())'
    maps = run([PYTHON, "-c", code], env=install_env).stdout
    candidates = [
        Path(path)
        for path in re.findall(r"(/[^\\s]*libcuda\\.so[^\\s]*)", maps)
        if "stub" not in path.lower()
    ]
if not candidates:
    raise RuntimeError("Host GPU driver libcuda.so not found")

# Prefer a versioned shared object over a bare/debug symlink, then resolve it.
target_driver = sorted(
    {path.resolve() for path in candidates},
    key=lambda path: (0 if ".so." in path.name else 1, -len(path.name)),
)[0]
print(f"Host GPU driver libcuda: {target_driver}")
for directory in {libdir, lib64}:
    if not directory.exists() or directory.is_symlink():
        continue
    for link_name in ("libcuda.so", "libcuda.so.1"):
        link = directory / link_name
        if link.is_symlink() or link.exists():
            link.unlink()
        link.symlink_to(target_driver)
        print(f"Symlinked {link} -> {target_driver}")
'''
    source = _replace_once(
        source,
        old_driver,
        new_driver,
        "libcuda driver block",
    )
    source = _replace_once(
        source,
        'env = dict(os.environ)\nenv.pop("PYTHONPATH", None)\ncache =',
        'env = dict(os.environ)\nenv["PYTHONPATH"] = str(clean_py_dir)\ncache =',
        "clean PYTHONPATH",
    )
    old_ld = (
        '    "LD_LIBRARY_PATH": '
        'f"{CUDA_HOME}/lib64:{CUDA_HOME}/lib:" + '
        'env.get("LD_LIBRARY_PATH", ""),'
    )
    new_ld = '''    "LD_LIBRARY_PATH": (
        f"{CUDA_HOME}/lib64:{CUDA_HOME}/lib:"
        "/usr/local/nvidia/lib64:/usr/lib/x86_64-linux-gnu:"
        + env.get("LD_LIBRARY_PATH", "")
    ),'''
    return _replace_once(
        source,
        old_ld,
        new_ld,
        "runtime library path",
    )


def build_notebook() -> dict:
    if _sha256(BASE_NOTEBOOK) != BASE_SHA256:
        raise RuntimeError("frozen dfranzen v1 notebook hash changed")
    notebook = json.loads(BASE_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])

    patch_cells = [
        index
        for index, cell in enumerate(cells)
        if _source(cell).startswith(
            "%%writefile /kaggle/harness-changes.patch\n"
        )
    ]
    if len(patch_cells) != 1:
        raise RuntimeError("harness patch cell must occur exactly once")
    cells[patch_cells[0]]["source"] = _lines(
        "%%writefile /kaggle/harness-changes.patch\n"
        + HARNESS_PATCH.read_text(encoding="utf-8")
    )

    timeout_replacement = (
        "SERVER_STARTUP_TIMEOUT = int("
        'os.getenv("ARC3_SERVER_STARTUP_TIMEOUT_S", "3300"))'
    )
    timeout_hits = 0
    for cell in cells:
        if cell.get("cell_type") != "code":
            continue
        source = _source(cell)
        if "SERVER_STARTUP_TIMEOUT = 12 * 60" in source:
            source = source.replace(
                "SERVER_STARTUP_TIMEOUT = 12 * 60",
                timeout_replacement,
                1,
            )
            cell["source"] = _lines(source)
            timeout_hits += 1
    if timeout_hits != 1:
        raise RuntimeError("startup timeout marker must occur exactly once")

    launcher_hits = 0
    for cell in cells:
        if cell.get("cell_type") != "code":
            continue
        source = _source(cell)
        if source.startswith("# Paste this entire file"):
            cell["source"] = _lines(_harden_launcher(source))
            launcher_hits += 1
    if launcher_hits != 1:
        raise RuntimeError("launcher marker must occur exactly once")

    title = {
        "cell_type": "markdown",
        "metadata": {},
        "source": _lines(
            "# ARC3 Franzen Memory Candidate\n\n"
            "This private candidate starts from Daniel Franzen's exact best-scored "
            "Milestone 2 notebook (v1, public score 34.30) and changes one policy "
            "mechanism: cache-safe solved-level memory. It does not include the "
            "D-prime priority replacement or the rejected stagnation interventions.\n\n"
            "The memory design is adapted from `lalalia9/arc3-franzen-v19` v1 "
            "and M85, then hardened with explicit length caps, runtime diagnostics, "
            "and fail-open behavior. Set `ARC3_SOLVED_LEVEL_MEMORY=0` to run the "
            "same notebook as the exact-base control. All solver, model, serving, "
            "and scheduler code remains from the frozen base.\n\n"
            "Credit: Tufa Labs, Jeroen Cottaar, Daniel Franzen, lalalia9, and M85.\n"
        ),
    }
    cells.insert(0, title)

    module_text = MEMORY_MODULE.read_text(encoding="utf-8")
    module_cell = {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": _lines(
            "%%writefile /kaggle/arc3_solved_level_memory.py\n"
            + module_text
        ),
    }
    module_anchor = next(
        (
            index
            for index, cell in enumerate(cells)
            if _source(cell).startswith(
                "# Each bundled repo exposes its importable tree"
            )
        ),
        None,
    )
    if module_anchor is None:
        raise RuntimeError("cannot locate bundled-source import cell")
    cells.insert(module_anchor + 1, module_cell)

    activation_source = """
# Enable solved-level memory without changing the frozen scheduler or prompts.
import sys as _slm_sys
from pathlib import Path as _SLMPath

_slm_sys.path.insert(0, "/kaggle")
import inference.agent.tool_agent as _slm_tool_agent
from inference.agent.runtime_state import load_runtime_state as _slm_load_state
import arc3_solved_level_memory as _slm

os.environ.setdefault("ARC3_SOLVED_LEVEL_MEMORY", "1")
_SLM_STRICT = os.environ.get("ARC3_SLM_STRICT", "0").strip().lower() in {
    "1", "true", "yes", "on",
}
try:
    _SLM_CONFIG = _slm.MemoryConfig.from_env()
    _SLM_STATUS = _slm.install_solved_level_memory(
        _slm_tool_agent.ToolAgent,
        _slm_load_state,
        config=_SLM_CONFIG,
        strict=_SLM_STRICT,
    )
except Exception as _slm_exc:
    if _SLM_STRICT:
        raise
    _SLM_STATUS = {
        "installed": False,
        "enabled": True,
        "reason": f"activation_error: {_slm_exc!r}",
    }
_SLM_STATUS_PATH = _SLMPath("/kaggle/working/solved_level_memory_status.json")
_SLM_STATUS_PATH.write_text(
    json.dumps(_SLM_STATUS, indent=2, sort_keys=True) + "\\n",
    encoding="utf-8",
)
print("SOLVED_LEVEL_MEMORY_STATUS", _SLM_STATUS, flush=True)
if not _SLM_STATUS.get("installed"):
    print("SOLVED_LEVEL_MEMORY inactive; falling back to exact base", flush=True)
""".strip()
    activation_anchor = next(
        (
            index
            for index, cell in enumerate(cells)
            if _source(cell).startswith(
                "# Make one-off changes to `bm`"
            )
        ),
        None,
    )
    if activation_anchor is None:
        raise RuntimeError("cannot locate benchmark customization cell")
    cells.insert(
        activation_anchor + 1,
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": _lines(activation_source + "\n"),
        },
    )

    notebook["cells"] = cells
    kaggle_meta = notebook.setdefault("metadata", {}).setdefault(
        "kaggle", {}
    )
    kaggle_meta["isGpuEnabled"] = True
    kaggle_meta["isInternetEnabled"] = False
    kaggle_meta["accelerator"] = "nvidiaRtxPro6000"
    return notebook


def build_metadata() -> dict:
    return {
        "id": "intoxicatinglips/arc3-franzen-memory-candidate",
        "title": "ARC3 Franzen Memory Candidate",
        "code_file": NOTEBOOK_NAME,
        "language": "python",
        "kernel_type": "notebook",
        "is_private": True,
        "enable_gpu": True,
        "enable_tpu": False,
        "enable_internet": False,
        "keywords": ["gpu"],
        "dataset_sources": [
            "dfranzen/pennyroyal-v253",
            "dfranzen/taaf-kaggle-source-bundle-copy",
        ],
        "kernel_sources": [],
        "competition_sources": ["arc-prize-2026-arc-agi-3"],
        "model_sources": [
            "dfranzen/intel-qwen3.8-flash-next-w4a16-autoround/Transformers/default/1",
            "dfranzen/albucino-qwen3-8-flash-next-drafter/Transformers/default/1",
        ],
        "docker_image": RTX_DOCKER_IMAGE,
        "machine_shape": "NvidiaRtxPro6000",
    }


def build(output_dir: Path = OUTPUT_DIR, *, force: bool = False) -> dict:
    output_dir = output_dir.resolve()
    notebook_path = output_dir / NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    if not force and (notebook_path.exists() or metadata_path.exists()):
        raise RuntimeError(f"candidate output already exists: {output_dir}")
    notebook = build_notebook()
    metadata = build_metadata()
    output_dir.mkdir(parents=True, exist_ok=True)
    notebook_path.write_text(
        json.dumps(notebook, ensure_ascii=False),
        encoding="utf-8",
    )
    metadata_path.write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "base": {
            "kernel": "dfranzen/arc-agi-3-milestone-2-solution",
            "version": 1,
            "public_score": 34.3,
            "source_sha256": BASE_SHA256,
        },
        "memory_reference": {
            "kernel": "lalalia9/arc3-franzen-v19",
            "version": 1,
            "public_score": 31.46,
            "source_sha256": "b92f0e033cdd4ef9e12d114284fc5a46f6e783ceb4e4973e92fc5bb44f5d5d8f",
        },
        "files": {
            "notebook": {
                "path": str(notebook_path),
                "sha256": _sha256(notebook_path),
            },
            "metadata": {
                "path": str(metadata_path),
                "sha256": _sha256(metadata_path),
            },
            "memory_module": {
                "path": str(MEMORY_MODULE),
                "sha256": _sha256(MEMORY_MODULE),
            },
        },
        "mechanism": "cache-safe solved-level memory only",
        "control_switch": "ARC3_SOLVED_LEVEL_MEMORY=0",
        "candidate_switch": "ARC3_SOLVED_LEVEL_MEMORY=1",
    }
    manifest_path = output_dir / "candidate_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    manifest = build(args.output_dir, force=args.force)
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
