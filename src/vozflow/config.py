"""Carga de config.toml.

Toda seccion ausente cae a los valores por defecto de su dataclass, de modo que
un config.toml parcial (o inexistente) nunca rompe el arranque.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field, fields
from pathlib import Path

# src/vozflow/config.py -> raiz del proyecto
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config.toml"


@dataclass
class HotkeyConfig:
    # Sin modificadores a proposito: mientras se dicta se envia un Ctrl+V, y una
    # hotkey con Ctrl/Alt/Win lo convertiria en otro atajo. Debe coincidir con
    # config.example.toml, o quien ejecute sin config propia tendra otra tecla.
    key: str = "f9"
    mode: str = "push_to_talk"
    # Impide que Windows vea la tecla Win mientras dictas. Sin esto, el Ctrl+V
    # del dictado en vivo se convierte en Ctrl+Win+V (historial del portapapeles).
    bloquear_win: bool = True


@dataclass
class AudioConfig:
    device: str = ""
    sample_rate: int = 16000
    max_seconds: float = 120.0
    min_seconds: float = 0.3
    # Se sigue grabando un momento tras soltar la tecla: el buffer del micro va
    # por detras y sin esto se corta el final de la ultima palabra.
    cola_ms: int = 250


@dataclass
class TranscriptionConfig:
    model: str = "large-v3-turbo"
    # "auto" elige tarjeta NVIDIA si la hay, y procesador si no. Es lo que
    # permite instalar sin los 2 GB de CUDA en equipos sin tarjeta.
    device: str = "auto"
    compute_type: str = "auto"
    language: str = "es"
    vad_filter: bool = True
    beam_size: int = 5


@dataclass
class InjectionConfig:
    restore_clipboard: bool = True
    paste_delay_ms: int = 80
    # Espera antes de devolver el portapapeles a su contenido previo. Protege al
    # ultimo trozo del dictado, que es el unico sin un ciclo siguiente de margen.
    restore_delay_ms: int = 400


@dataclass
class FeedbackConfig:
    sounds: bool = True


@dataclass
class OverlayConfig:
    enabled: bool = True
    # "auto" se encoge a un punto en reposo; "siempre" mantiene el orbe completo.
    modo: str = "auto"


@dataclass
class StreamingConfig:
    """Escritura en vivo: el texto va entrando en la app segun hablas."""

    enabled: bool = True
    mode: str = "palabra"  # "palabra" (fluido) o "frase" (espera a las pausas)
    interval_ms: int = 300  # cada cuanto se revisa si hay texto nuevo confirmado
    silence_ms: int = 600  # solo en modo "frase": pausa que la da por cerrada
    max_chunk_s: float = 12.0  # solo en modo "frase": corte forzado sin pausas


@dataclass
class Config:
    hotkey: HotkeyConfig = field(default_factory=HotkeyConfig)
    audio: AudioConfig = field(default_factory=AudioConfig)
    transcription: TranscriptionConfig = field(default_factory=TranscriptionConfig)
    injection: InjectionConfig = field(default_factory=InjectionConfig)
    feedback: FeedbackConfig = field(default_factory=FeedbackConfig)
    overlay: OverlayConfig = field(default_factory=OverlayConfig)
    streaming: StreamingConfig = field(default_factory=StreamingConfig)
    source_path: Path | None = None


def _section(data: dict, name: str, cls):
    """Instancia `cls` desde data[name], ignorando claves desconocidas."""
    raw = data.get(name) or {}
    known = {f.name for f in fields(cls)}
    unknown = set(raw) - known
    if unknown:
        print(f"[config] Aviso: claves ignoradas en [{name}]: {', '.join(sorted(unknown))}")
    return cls(**{k: v for k, v in raw.items() if k in known})


def load_config(path: str | Path | None = None) -> Config:
    path = Path(path) if path else DEFAULT_CONFIG_PATH
    if not path.exists():
        print(f"[config] No existe {path}, usando valores por defecto.")
        return Config()

    with path.open("rb") as fh:
        data = tomllib.load(fh)

    return Config(
        hotkey=_section(data, "hotkey", HotkeyConfig),
        audio=_section(data, "audio", AudioConfig),
        transcription=_section(data, "transcription", TranscriptionConfig),
        injection=_section(data, "injection", InjectionConfig),
        feedback=_section(data, "feedback", FeedbackConfig),
        overlay=_section(data, "overlay", OverlayConfig),
        streaming=_section(data, "streaming", StreamingConfig),
        source_path=path,
    )
