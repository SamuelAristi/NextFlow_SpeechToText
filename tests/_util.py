"""Utilidades compartidas por las pruebas.

Las pruebas que necesitan voz no llevan archivos de audio en el repositorio: los
generan con el sintetizador de voz que ya trae Windows y los dejan en
`tests/audio/`, que esta ignorado por git. Asi el repositorio no carga con
binarios y cualquiera puede reproducir las pruebas sin descargar nada.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
AUDIO = RAIZ / "audio"
TMP = RAIZ / "tmp"

FRASES = {
    "frase1.wav": "Hola, esto es la primera frase del dictado.",
    "frase2.wav": "Ahora viene la segunda frase, con tildes y eñes.",
    "frase3.wav": "Y esta es la tercera y ultima frase.",
    "prueba_es.wav": (
        "Hola, esto es una prueba de dictado por voz. El sistema debe "
        "transcribir tildes, eñes y signos de puntuación correctamente."
    ),
}


def preparar_directorios() -> None:
    AUDIO.mkdir(exist_ok=True)
    TMP.mkdir(exist_ok=True)


def voz(nombre: str) -> Path:
    """Ruta a un WAV de prueba, generandolo con SAPI la primera vez."""
    preparar_directorios()
    destino = AUDIO / nombre
    if destino.exists():
        return destino
    if sys.platform != "win32":
        raise RuntimeError("La generacion de voz de prueba requiere Windows (SAPI).")

    texto = FRASES[nombre]
    ps = f"""
Add-Type -AssemblyName System.Speech
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voz = $synth.GetInstalledVoices() | Where-Object {{ $_.VoiceInfo.Culture.Name -like "es*" }} | Select-Object -First 1
if ($voz) {{ $synth.SelectVoice($voz.VoiceInfo.Name) }}
$synth.SetOutputToWaveFile("{destino}")
$synth.Speak("{texto}")
$synth.Dispose()
"""
    subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
        check=True, capture_output=True,
    )
    if not destino.exists():
        raise RuntimeError(f"No se pudo generar {nombre}")
    return destino


def tmp(nombre: str) -> Path:
    preparar_directorios()
    return TMP / nombre
