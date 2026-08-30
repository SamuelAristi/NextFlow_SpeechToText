"""Registra las DLLs de NVIDIA instaladas por pip.

En Windows, `pip install nvidia-cublas-cu12 nvidia-cudnn-cu12` deja las DLLs en
site-packages/nvidia/*/bin, que NO esta en el PATH. Sin registrarlas, CTranslate2
falla al inicializar CUDA con un error opaco del tipo:

    Library cublas64_12.dll is not found or cannot be loaded

Hay que llamar a register_cuda_dlls() ANTES de importar faster_whisper.
"""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

_registered: list[str] | None = None


def register_cuda_dlls() -> list[str]:
    """Anade los directorios bin/ de los paquetes nvidia-* al loader de DLLs.

    Idempotente: la segunda llamada devuelve el resultado cacheado.
    """
    global _registered
    if _registered is not None:
        return _registered

    added: list[str] = []
    if sys.platform != "win32":
        _registered = added
        return added

    spec = importlib.util.find_spec("nvidia")
    if spec is not None and spec.submodule_search_locations:
        for base in spec.submodule_search_locations:
            for bin_dir in sorted(Path(base).glob("*/bin")):
                if not bin_dir.is_dir():
                    continue
                try:
                    os.add_dll_directory(str(bin_dir))
                except OSError:
                    continue
                # PATH tambien, por si alguna dependencia usa la busqueda clasica
                os.environ["PATH"] = str(bin_dir) + os.pathsep + os.environ.get("PATH", "")
                added.append(str(bin_dir))

    _registered = added
    return added
