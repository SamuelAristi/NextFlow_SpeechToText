"""Indicadores de progreso en consola.

Motivo de existir: la carga del modelo son ~8 s (y hasta minutos la primera vez,
mientras descarga) de silencio absoluto en pantalla. Eso parece un cuelgue, y lo
que hace un usuario ante un cuelgue es matar el proceso con Ctrl+C.
"""

from __future__ import annotations

import itertools
import sys
import threading
import time


class Spinner:
    """Muestra actividad durante una operacion larga y bloqueante.

    Degrada a una linea estatica si la salida no es una terminal (por ejemplo si
    se esta redirigiendo a un archivo), para no ensuciar los logs.
    """

    FRAMES = "|/-\\"

    def __init__(self, message: str, enabled: bool = True):
        self.message = message
        self.interactive = enabled and sys.stdout.isatty()
        self.enabled = enabled
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._t0 = 0.0

    def __enter__(self) -> "Spinner":
        self._t0 = time.perf_counter()
        if not self.enabled:
            return self
        if not self.interactive:
            print(f"  {self.message}...", flush=True)
            return self
        self._thread = threading.Thread(target=self._spin, daemon=True)
        self._thread.start()
        return self

    def _spin(self) -> None:
        for frame in itertools.cycle(self.FRAMES):
            if self._stop.is_set():
                return
            elapsed = time.perf_counter() - self._t0
            sys.stdout.write(f"\r  {frame} {self.message}... {elapsed:5.1f} s")
            sys.stdout.flush()
            time.sleep(0.12)

    def __exit__(self, *exc_info) -> bool:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=0.5)
            # Limpia la linea del spinner para que no quede residuo en pantalla.
            sys.stdout.write("\r" + " " * (len(self.message) + 24) + "\r")
            sys.stdout.flush()
        return False  # nunca traga la excepcion
