"""Decide que parte del audio ya se puede escribir sin miedo a rectificar.

Whisper no transcribe en streaming: procesa bloques, y revisa lo que ya dijo
cuando le llega mas contexto ("vamos a ver" puede volverse "vamos a verlo
manana"). Como el texto se escribe directamente en la aplicacion del usuario y
alli no se puede desescribir sin mandar borrados, nunca se emite texto que aun
pueda cambiar.

Hay dos estrategias, ambas con esa misma garantia:

- `PalabraStreamer` (por defecto): emite palabra a palabra en cuanto una palabra
  se repite igual en dos transcripciones consecutivas. Es la politica
  LocalAgreement-2. Da la sensacion de escritura continua sin esperar pausas.
- `FraseStreamer`: espera a una pausa detectada por el VAD y emite la frase
  entera. Menos vivo, pero mas barato porque solo transcribe una vez por frase.
"""

from __future__ import annotations

import numpy as np
from faster_whisper.vad import VadOptions, get_speech_timestamps

# Ruido de fondo por debajo de esto se considera silencio: transcribirlo solo
# produce alucinaciones ("Gracias por ver el video" y demas muletillas del corpus).
_RMS_MINIMO = 0.004


def hay_voz(audio: np.ndarray, sample_rate: int = 16000) -> bool:
    """True si en ALGUN tramo hay senal, no solo si la media global la tiene.

    Mirar el RMS de todo el audio descartaba colas legitimas: una ultima palabra
    de medio segundo seguida de dos de silencio da una media por debajo del
    umbral, y se perdia justo el final de lo dictado.
    """
    if len(audio) == 0:
        return False
    ventana = max(1, int(0.2 * sample_rate))
    if len(audio) <= ventana:
        return float(np.sqrt(np.mean(audio**2))) >= _RMS_MINIMO
    n = len(audio) // ventana
    tramos = audio[: n * ventana].reshape(n, ventana)
    return bool((np.sqrt((tramos**2).mean(axis=1)) >= _RMS_MINIMO).any())


def _normalizar(palabra: str) -> str:
    """Para comparar hipotesis: sin espacios, sin mayusculas y sin puntuacion.

    Whisper cambia la puntuacion de una pasada a otra ("hola" -> "hola,") sin que
    la palabra en si haya cambiado; compararla en crudo bloquearia el avance.
    """
    return palabra.strip().lower().strip(".,;:!?¿¡\"'()-")


class PalabraStreamer:
    """Emite palabras confirmadas por acuerdo entre dos transcripciones (LocalAgreement-2).

    Cada pasada transcribe el audio aun no confirmado. Una palabra se da por
    buena solo cuando aparece igual y en la misma posicion que en la pasada
    anterior; el resto se considera provisional y se vuelve a calcular. Asi el
    texto sale palabra a palabra y nunca hace falta borrar lo ya escrito.
    """

    #: Palabras ya emitidas que se guardan para detectar solapes en el borde.
    _MEMORIA_SOLAPE = 4

    #: Las pasadas en vivo son provisionales y se repiten muchas veces: interesa
    #: que sean rapidas. La transcripcion final de la cola si usa el beam_size de
    #: la configuracion, porque es una sola y ahi la precision manda.
    #: Medido sobre voz real: bajar el beam de 5 a 1 no cambio ni una palabra del
    #: resultado, y cada pasada sale ~12% mas rapida.
    BEAM_EN_VIVO = 1

    #: NO bajar de 0.8 s. Es el audio minimo que ve Whisper en cada pasada, y
    #: recortarlo le quita contexto: medido, empieza a confundir palabras
    #: ("por voz" -> "por los"). Acortar el ciclo de sondeo (interval_ms) si es
    #: seguro, porque eso no le quita audio, solo hace que se mire mas a menudo.

    def __init__(self, sample_rate: int, min_audio_s: float = 0.8, max_pendiente_s: float = 25.0):
        self.sr = sample_rate
        self.committed = 0
        self._min = int(min_audio_s * sample_rate)
        self._max = int(max_pendiente_s * sample_rate)
        self._previa: list[tuple[str, float]] = []
        self._ultimas: list[str] = []
        self.contexto = ""  # lo ya confirmado, para orientar a Whisper

    def _sin_solape(self, estables: list[tuple[str, float]]) -> list[tuple[str, float]]:
        """Quita del principio lo que ya se escribio.

        La marca de tiempo del final de una palabra es aproximada: si se queda
        corta, parte de esa palabra sigue en el audio pendiente y vuelve a
        transcribirse. Sin esta comprobacion se escribiria dos veces.
        """
        maximo = min(len(self._ultimas), len(estables))
        for k in range(maximo, 0, -1):
            if [_normalizar(p) for p, _ in estables[:k]] == self._ultimas[-k:]:
                return estables[k:]
        return estables

    def nuevo_texto(self, audio: np.ndarray, transcriber) -> str:
        pendiente = audio[self.committed :]
        if len(pendiente) < self._min or not hay_voz(pendiente, self.sr):
            return ""

        actual = transcriber.transcribe_palabras(
            pendiente, contexto=self.contexto, beam_size=self.BEAM_EN_VIVO
        )
        if not actual:
            # Sin palabras y con el buffer creciendo sin control: se descarta para
            # que cada pasada no se vuelva mas cara.
            if len(pendiente) > self._max:
                self.committed += len(pendiente)
                self._previa = []
            return ""

        # Prefijo comun entre la hipotesis anterior y la actual: eso es lo estable.
        # La ULTIMA palabra de la hipotesis actual queda siempre fuera: es la menos
        # fiable, porque Whisper aun no ha oido lo que viene detras y su marca de
        # tiempo final es la peor alineada de todas. Confirmarla hace avanzar mal
        # el puntero y acaba perdiendo o repitiendo palabras.
        estables: list[tuple[str, float]] = []
        for (previa, _), (nueva, fin) in zip(self._previa, actual[:-1]):
            if _normalizar(previa) != _normalizar(nueva):
                break
            estables.append((nueva, fin))

        estables = self._sin_solape(estables)
        if not estables:
            self._previa = actual
            return ""

        avance = int(estables[-1][1] * self.sr)
        avance = max(0, min(avance, len(pendiente)))
        self.committed += avance
        self._ultimas = (self._ultimas + [_normalizar(p) for p, _ in estables])[
            -self._MEMORIA_SOLAPE :
        ]
        # Lo provisional se conserva, pero sus tiempos pasan a contarse desde el
        # nuevo origen; asi no se pierde el acuerdo ya ganado en la cola.
        desplazamiento = avance / self.sr
        self._previa = [
            (p, fin - desplazamiento) for p, fin in actual[len(estables) :] if fin > desplazamiento
        ]
        texto = "".join(p for p, _ in estables)
        # Solo la cola reciente: initial_prompt tiene limite y lo antiguo no ayuda.
        self.contexto = (self.contexto + texto)[-220:]
        return texto

    def cola(self, audio: np.ndarray) -> np.ndarray:
        """Lo que queda sin confirmar al terminar el dictado."""
        return audio[self.committed :]


class FraseStreamer:
    """Emite frases enteras, cortando por las pausas que detecta el VAD."""

    def __init__(
        self,
        sample_rate: int,
        min_chunk_s: float = 1.2,
        silence_ms: int = 600,
        max_chunk_s: float = 12.0,
    ):
        self.sr = sample_rate
        self.committed = 0
        self._min = int(min_chunk_s * sample_rate)
        self._sil = int(silence_ms / 1000 * sample_rate)
        self._max = int(max_chunk_s * sample_rate)
        # speech_pad_ms pequeno: alarga un pelo el corte para no comerse el final
        # de la ultima palabra, sin arrastrar silencio de mas.
        self._opts = VadOptions(min_silence_duration_ms=silence_ms, speech_pad_ms=100)
        self.contexto = ""

    def siguiente_corte(self, audio: np.ndarray) -> int | None:
        """Indice absoluto hasta donde ya se puede transcribir, o None si aun no."""
        pendiente = audio[self.committed :]
        if len(pendiente) < self._min:
            return None

        segmentos = get_speech_timestamps(pendiente, self._opts, self.sr)
        if not segmentos:
            if len(pendiente) > self._max:
                self.committed += len(pendiente)
            return None

        fin_habla = int(segmentos[-1]["end"])
        hay_pausa = len(pendiente) - fin_habla >= self._sil
        # Si alguien habla sin pausar, se corta igualmente al final de lo detectado
        # como habla, que sigue siendo mejor sitio que un corte a ciegas.
        if hay_pausa or len(pendiente) >= self._max:
            return self.committed + fin_habla
        return None

    def nuevo_texto(self, audio: np.ndarray, transcriber) -> str:
        corte = self.siguiente_corte(audio)
        if corte is None:
            return ""
        trozo = audio[self.committed : corte]
        self.committed = corte
        if not hay_voz(trozo, self.sr):
            return ""
        texto = transcriber.transcribe(
            trozo, contexto=self.contexto, beam_size=PalabraStreamer.BEAM_EN_VIVO
        )
        if not texto:
            return ""
        self.contexto = (self.contexto + " " + texto)[-220:]
        return " " + texto

    def cola(self, audio: np.ndarray) -> np.ndarray:
        return audio[self.committed :]


def crear_streamer(cfg_streaming, sample_rate: int):
    """Devuelve el streamer que pida config.toml -> [streaming] mode."""
    modo = (cfg_streaming.mode or "palabra").strip().lower()
    if modo == "frase":
        return FraseStreamer(
            sample_rate,
            silence_ms=cfg_streaming.silence_ms,
            max_chunk_s=cfg_streaming.max_chunk_s,
        )
    if modo != "palabra":
        print(f"[stream] Modo '{modo}' desconocido, se usa 'palabra'.")
    return PalabraStreamer(sample_rate)
