"""El filtro debe matar muletillas inventadas SIN comerse texto legitimo."""
import sys, types
import numpy as np
from vozflow.transcriber import Transcriber, _es_muletilla, NO_SPEECH_MAX
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

def seg(texto, prob=0.1):
    return types.SimpleNamespace(text=texto, no_speech_prob=prob, words=[])

# --- 1. Las muletillas conocidas se reconocen ---
inventadas = [
    "Gracias por ver el video.",
    "¡Gracias por ver el vídeo!",
    "Subtítulos realizados por la comunidad de Amara.org",
    "Suscríbete al canal",
    "Hasta la próxima",
]
for t in inventadas:
    assert _es_muletilla(t), f"deberia detectarse como muletilla: {t}"
print(f"1. reconoce las {len(inventadas)} muletillas conocidas          OK")

# --- 2. Y lo que NO es muletilla se respeta (el riesgo real del filtro) ---
legitimas = [
    "gracias, nos vemos manana",
    "el video que grabamos ayer quedo bien",
    "hay que subir el video al canal antes del viernes",
    "gracias por la ayuda con el informe",
    "suscribete a la newsletter que te mande",
    "hola, esto es una prueba de dictado",
]
for t in legitimas:
    assert not _es_muletilla(t), f"NO deberia filtrarse texto legitimo: {t}"
print(f"2. no toca ninguna de las {len(legitimas)} frases legitimas       OK")
print("   (incluyendo frases que contienen 'video', 'gracias' o 'suscribete')")

# --- 3. no_speech_prob alto se descarta, bajo se conserva ---
assert Transcriber._descartar("texto cualquiera", seg("x", prob=0.9)) is True
assert Transcriber._descartar("texto cualquiera", seg("x", prob=0.1)) is False
assert Transcriber._descartar("texto", seg("x", prob=NO_SPEECH_MAX - 0.01)) is False
print(f"3. descarta por no_speech_prob > {NO_SPEECH_MAX}                    OK")

# --- 4. Un segmento sin el atributo no revienta ---
assert Transcriber._descartar("hola", types.SimpleNamespace(text="hola")) is False
print("4. tolera segmentos sin no_speech_prob                 OK")

print("\nTODOS LOS CASOS PASAN")
