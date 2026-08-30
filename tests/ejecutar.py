"""Lanza todas las pruebas de VozFlow.

    python tests/ejecutar.py           # las rapidas (segundos)
    python tests/ejecutar.py --todas   # incluye las que cargan el modelo (minutos)

Las pruebas marcadas como lentas cargan Whisper en la GPU y sintetizan voz con
el motor de Windows. Las rapidas no necesitan ni modelo ni microfono.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
PROYECTO = RAIZ.parent

RAPIDAS = [
    "test_combo.py",         # combinaciones de teclas
    "test_bloqueo.py",       # supresion de la tecla Windows
    "test_modificadores.py", # no envenenar el teclado del usuario
    "test_alucina.py",       # filtro de muletillas inventadas
    "test_orbe.py",          # formas y botones del indicador
    "test_final.py",         # no perder el final del dictado
    "test_app.py",           # maquina de estados
    "test_guardia.py",       # guardia de ventana
    "test_nopierde.py",      # el texto nunca se pierde
    "test_cancelar.py",      # cancelar y deshacer
    "test_cierre.py",        # Ctrl+C cierra de verdad
]

LENTAS = [
    "test_stream.py",     # modo frase sobre voz real
    "test_palabras.py",   # modo palabra sobre voz real
    "test_precision.py",  # efecto del contexto en la precision
    "test_latencia.py",   # cuanto tarda cada palabra
]


def ejecutar(nombre: str, entorno: dict) -> bool:
    inicio = time.perf_counter()
    proc = subprocess.run(
        [sys.executable, str(RAIZ / nombre)],
        capture_output=True, text=True, env=entorno, cwd=str(RAIZ),
    )
    ok = proc.returncode == 0
    print(f"  {'OK  ' if ok else 'FALLA'} {nombre:<24} {time.perf_counter() - inicio:5.1f} s")
    if not ok:
        for linea in (proc.stdout + proc.stderr).strip().splitlines()[-8:]:
            print(f"        {linea}")
    return ok


def main() -> int:
    todas = "--todas" in sys.argv
    entorno = dict(os.environ, PYTHONPATH=str(PROYECTO / "src"))
    pruebas = RAPIDAS + (LENTAS if todas else [])

    print(f"\nVozFlow: {len(pruebas)} suites" + ("" if todas else "  (usa --todas para incluir las lentas)"))
    print("-" * 52)
    fallos = [n for n in pruebas if not ejecutar(n, entorno)]
    print("-" * 52)

    if fallos:
        print(f"FALLAN {len(fallos)} de {len(pruebas)}: {', '.join(fallos)}\n")
        return 1
    print(f"Las {len(pruebas)} suites pasan.\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
