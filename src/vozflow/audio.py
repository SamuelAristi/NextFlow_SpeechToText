"""Captura de microfono en memoria.

El audio nunca toca el disco: los bloques del callback de sounddevice se
acumulan en RAM y se concatenan al soltar la tecla.
"""

from __future__ import annotations

import threading

import numpy as np
import sounddevice as sd

from .config import AudioConfig


def list_input_devices() -> list[tuple[int, str, float]]:
    """(indice, nombre, samplerate por defecto) de cada dispositivo de entrada."""
    devices = []
    for idx, dev in enumerate(sd.query_devices()):
        if dev["max_input_channels"] > 0:
            devices.append((idx, dev["name"], dev["default_samplerate"]))
    return devices


def resolve_device(name: str) -> int | None:
    """Traduce un nombre parcial a indice. Cadena vacia = dispositivo por defecto."""
    if not name:
        return None
    needle = name.strip().lower()
    for idx, dev_name, _ in list_input_devices():
        if needle in dev_name.lower():
            return idx
    print(f"[audio] Aviso: no se encontro el dispositivo '{name}', usando el de por defecto.")
    return None


class Recorder:
    """Grabador push-to-talk. start() abre el stream, stop() devuelve el audio."""

    def __init__(self, cfg: AudioConfig):
        self.cfg = cfg
        self.device = resolve_device(cfg.device)
        self.limit_reached = threading.Event()
        self._blocks: list[np.ndarray] = []
        self._frames = 0
        self._max_frames = int(cfg.max_seconds * cfg.sample_rate)
        self._lock = threading.Lock()
        self._stream: sd.InputStream | None = None
        self._overflows = 0
        self.nivel = 0.0  # RMS del ultimo bloque, para el indicador

    def _callback(self, indata, frames, time_info, status) -> None:
        if status and status.input_overflow:
            self._overflows += 1
        # Nivel instantaneo para el indicador. Se calcula aqui porque es el unico
        # sitio que ya tiene el audio recien llegado en la mano; cuesta un RMS
        # sobre unos pocos milisegundos y no necesita el lock (asignar un float
        # es atomico en CPython, y al indicador le vale el ultimo valor visto).
        self.nivel = float(np.sqrt(np.mean(indata**2)))
        with self._lock:
            if self._frames >= self._max_frames:
                self.limit_reached.set()
                return
            self._blocks.append(indata.copy())
            self._frames += frames

    def start(self) -> None:
        with self._lock:
            self._blocks = []
            self._frames = 0
        self._overflows = 0
        self.nivel = 0.0
        self.limit_reached.clear()
        self._stream = sd.InputStream(
            samplerate=self.cfg.sample_rate,
            channels=1,
            dtype="float32",
            device=self.device,
            callback=self._callback,
        )
        self._stream.start()

    def snapshot(self) -> np.ndarray:
        """Copia de lo grabado hasta ahora, sin cerrar el stream.

        Lo usa la transcripcion en vivo para ir mirando el audio mientras el
        usuario sigue hablando.
        """
        with self._lock:
            if not self._blocks:
                return np.zeros(0, dtype=np.float32)
            bloques = list(self._blocks)
        return np.concatenate(bloques, axis=0).reshape(-1).astype(np.float32)

    def stop(self) -> np.ndarray:
        """Cierra el stream y devuelve el audio mono float32 capturado."""
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None
        self.nivel = 0.0
        with self._lock:
            blocks, self._blocks = self._blocks, []
        if self._overflows:
            print(f"[audio] Aviso: {self._overflows} overflow(s) de entrada.")
        if not blocks:
            return np.zeros(0, dtype=np.float32)
        return np.concatenate(blocks, axis=0).reshape(-1).astype(np.float32)

    @property
    def is_recording(self) -> bool:
        return self._stream is not None
