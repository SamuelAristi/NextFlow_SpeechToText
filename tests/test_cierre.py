"""Ctrl+C durante un callback de tkinter debe cerrar el proceso de verdad."""
import os
import subprocess
import sys
import time
from pathlib import Path
S = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable
env = dict(os.environ, PYTHONPATH=str(Path(S).parent / "src"))

resultados = {}
for modo in ("sin-arreglo", "con-arreglo"):
    t0 = time.time()
    p = subprocess.Popen([PY, os.path.join(S, "_hijo_cierre.py"), modo, os.path.join(S, "p2.json")],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=env)
    try:
        p.communicate(timeout=6)
        resultados[modo] = True
        print(f"  {modo:12s}: proceso MUERTO en {time.time()-t0:.1f} s")
    except subprocess.TimeoutExpired:
        p.kill(); p.wait()
        resultados[modo] = False
        print(f"  {modo:12s}: SIGUE VIVO tras 6 s  <-- huerfano (hubo que matarlo)")

assert resultados["sin-arreglo"] is False, "el bug deberia reproducirse sin el arreglo"
assert resultados["con-arreglo"] is True, "con el arreglo debe cerrarse solo"
print("\nOK: el bug se reproduce sin el arreglo y desaparece con el")
