"""Beeps de estado.

Se emiten en un hilo daemon porque winsound.Beep es bloqueante: sonar el beep de
inicio en el hilo del listener retrasaria el arranque de la grabacion.
"""

from __future__ import annotations

import sys
import threading

try:
    import winsound
except ImportError:  # no-Windows
    winsound = None

# (frecuencia Hz, duracion ms)
_TONES = {
    "start": [(880, 70)],
    "done": [(660, 70)],
    "error": [(300, 120), (240, 120)],
}


class Feedback:
    def __init__(self, enabled: bool = True):
        self.enabled = enabled and winsound is not None and sys.platform == "win32"

    def _play(self, name: str) -> None:
        for freq, ms in _TONES[name]:
            try:
                winsound.Beep(freq, ms)
            except RuntimeError:
                return

    def _fire(self, name: str) -> None:
        if not self.enabled:
            return
        threading.Thread(target=self._play, args=(name,), daemon=True).start()

    def start(self) -> None:
        self._fire("start")

    def done(self) -> None:
        self._fire("done")

    def error(self) -> None:
        self._fire("error")
