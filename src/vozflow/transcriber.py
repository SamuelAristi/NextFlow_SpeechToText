"""ASR local con faster-whisper.

REGLA CRITICA DEL PROYECTO: el modelo se carga UNA SOLA VEZ en el constructor y
permanece caliente en VRAM toda la sesion. Instanciar WhisperModel dentro del
bucle de dictado convierte ~0.8 s de latencia en 5-8 s.
"""

from __future__ import annotations

import time

import numpy as np

from .config import TranscriptionConfig
from .console import Spinner
from .cuda_setup import register_cuda_dlls

#: Por encima de esta probabilidad de "aqui no hay voz", el segmento se tira.
#: Es la senal que da el propio modelo, y la que mata las alucinaciones que se
#: colaban aunque el audio tuviera voz de verdad en alguna parte.
NO_SPEECH_MAX = 0.6

#: Muletillas del corpus de YouTube con el que se entreno Whisper. Las suelta
#: cuando no entiende algo, y en un dictado no tienen ningun sentido. Red de
#: seguridad para las que se escapan del filtro de no_speech_prob.
_MULETILLAS = (
    "gracias por ver el video",
    "gracias por ver el vídeo",
    "gracias por su atencion",
    "gracias por su atención",
    "suscribete al canal",
    "suscríbete al canal",
    "subtitulos realizados por la comunidad de amara.org",
    "subtítulos realizados por la comunidad de amara.org",
    "subtitulado por la comunidad de amara.org",
    "mas informacion en www",
    "más información en www",
    "hasta la proxima",
    "hasta la próxima",
)


def _es_muletilla(texto: str) -> bool:
    """True si el texto es solo una muletilla inventada por el modelo."""
    limpio = texto.strip().strip(".,;:!?¡¿-—\"' ").lower()
    if not limpio:
        return False
    return any(m in limpio for m in _MULETILLAS)


class Transcriber:
    @staticmethod
    def _elegir_motor(cfg: TranscriptionConfig, verbose: bool) -> tuple[str, str]:
        """Decide donde correr el modelo.

        Con `device = "auto"` se usa la GPU si de verdad hay una utilizable, y el
        procesador si no. Es lo que permite instalar VozFlow sin los 2 GB de
        librerias CUDA en equipos que no tienen tarjeta NVIDIA: sin esto habria
        que editar la configuracion a mano en cada uno.
        """
        device, compute_type = cfg.device.strip().lower(), cfg.compute_type

        if device == "auto":
            try:
                import ctranslate2

                device = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
            except Exception:
                device = "cpu"
            if verbose:
                donde = "tarjeta grafica NVIDIA" if device == "cuda" else "procesador"
                print(f"[asr] Motor elegido automaticamente: {donde}.")

        if compute_type.strip().lower() == "auto":
            compute_type = "int8_float16" if device == "cuda" else "int8"
        return device, compute_type

    def __init__(self, cfg: TranscriptionConfig, verbose: bool = True, warmup: bool = True):
        self.cfg = cfg

        # Debe ocurrir ANTES de importar faster_whisper.
        registered = register_cuda_dlls()
        if verbose and registered:
            print(f"[cuda] {len(registered)} directorio(s) de DLLs NVIDIA registrados.")

        from faster_whisper import WhisperModel

        device, compute_type = self._elegir_motor(cfg, verbose)
        if verbose:
            print(f"[asr] Cargando '{cfg.model}' en {device}/{compute_type}.")
            print("[asr] Arranque normal ~8 s. La primera vez descarga ~1,6 GB (1-3 min).")
            print("[asr] Es normal que parezca parado: la GPU esta trabajando. No lo cortes.")

        t0 = time.perf_counter()
        try:
            # KeyboardInterrupt hereda de BaseException, no de Exception: un Ctrl+C
            # aqui NO se confunde con un fallo de CUDA ni dispara el fallback a CPU.
            with Spinner("cargando modelo en la GPU", enabled=verbose):
                self.model = WhisperModel(cfg.model, device=device, compute_type=compute_type)
        except Exception as exc:
            if device != "cuda":
                raise
            print(f"[cuda] Fallo al inicializar CUDA -> {type(exc).__name__}: {exc}")
            print("[cuda] Degradando a CPU/int8. Funcionara, pero mas lento (~3-4 s).")
            device, compute_type = "cpu", "int8"
            with Spinner("cargando modelo en la CPU", enabled=verbose):
                self.model = WhisperModel(cfg.model, device=device, compute_type=compute_type)

        self.device = device
        self.compute_type = compute_type
        self.load_seconds = time.perf_counter() - t0
        if verbose:
            print(f"[asr] Modelo listo en {device}/{compute_type} ({self.load_seconds:.1f} s)")

        if warmup:
            self.warmup(verbose=verbose)

    def warmup(self, verbose: bool = True) -> None:
        """Fuerza la primera inferencia al arrancar, no en el primer dictado.

        La pasada inicial del decoder cuesta ~2,5 s en GPU (compilacion de kernels
        CUDA); las siguientes bajan a ~0,7 s. Sin este calentamiento, ese coste lo
        pagaria el primer dictado real del usuario.
        """
        t0 = time.perf_counter()
        try:
            with Spinner("calentando el decoder", enabled=verbose):
                self.transcribe(np.zeros(16000, dtype=np.float32), vad_filter=False)
        except Exception as exc:
            print(f"[asr] Aviso: fallo el calentamiento ({type(exc).__name__}: {exc})")
            return
        if verbose:
            print(f"[asr] Calentamiento hecho ({(time.perf_counter() - t0) * 1000:.0f} ms)")

    def transcribe(
        self,
        audio: np.ndarray | str,
        *,
        vad_filter: bool | None = None,
        contexto: str = "",
        beam_size: int | None = None,
    ) -> str:
        """Transcribe un array float32 a 16 kHz, o una ruta de archivo de audio.

        `vad_filter` permite forzar el VAD a off: lo usa --check para obligar una
        pasada real del decoder sobre audio sin voz.
        `contexto` es lo ya dictado: ver transcribe_palabras.
        """
        segments, _info = self.model.transcribe(
            audio,
            language=self.cfg.language or None,
            vad_filter=self.cfg.vad_filter if vad_filter is None else vad_filter,
            beam_size=self.cfg.beam_size if beam_size is None else beam_size,
            initial_prompt=contexto or None,
        )
        # segments es un generador perezoso: consumirlo aqui es lo que ejecuta el ASR.
        parts = []
        for seg in segments:
            texto = seg.text.strip()
            if not texto or self._descartar(texto, seg):
                continue
            parts.append(texto)
        return " ".join(parts).strip()

    @staticmethod
    def _descartar(texto: str, seg) -> bool:
        """True si el segmento es una alucinacion y no algo que se dijera."""
        prob = getattr(seg, "no_speech_prob", 0.0) or 0.0
        if prob > NO_SPEECH_MAX:
            print(f"[asr] Descartado (no_speech {prob:.2f}): {texto}")
            return True
        if _es_muletilla(texto):
            print(f"[asr] Descartada muletilla inventada: {texto}")
            return True
        return False

    def transcribe_palabras(
        self, audio: np.ndarray, *, contexto: str = "", beam_size: int | None = None
    ) -> list[tuple[str, float]]:
        """Como transcribe(), pero devuelve [(palabra, segundo_final), ...].

        Lo usa el dictado palabra a palabra: necesita saber donde acaba cada
        palabra en el audio para avanzar el puntero de lo ya confirmado.
        La palabra se devuelve tal cual la da Whisper, con su espacio inicial,
        para poder reconstruir el texto sin inventar separaciones.

        `contexto` es lo que el usuario ya lleva dictado. En vivo se transcriben
        trozos de uno o dos segundos, y sin contexto Whisper los trata como
        frases sueltas: capitaliza a mitad de oracion, pierde la concordancia y
        se inventa palabras cortas. Pasarselo como initial_prompt es la mejora
        de precision mas grande de este modo.
        """
        segments, _info = self.model.transcribe(
            audio,
            language=self.cfg.language or None,
            vad_filter=False,  # el troceo lo decide el streamer, no el VAD
            beam_size=self.cfg.beam_size if beam_size is None else beam_size,
            word_timestamps=True,
            initial_prompt=contexto or None,
            # Salta los tramos callados donde el modelo tiende a inventar. Necesita
            # word_timestamps, que aqui ya esta activo.
            hallucination_silence_threshold=2.0,
        )
        palabras: list[tuple[str, float]] = []
        for seg in segments:
            texto = seg.text.strip()
            if texto and self._descartar(texto, seg):
                continue
            for palabra in seg.words or []:
                palabras.append((palabra.word, float(palabra.end)))
        return palabras
