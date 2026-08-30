"""Mide si el contexto (initial_prompt) reduce errores en el modo palabra."""
import os, sys, numpy as np
from faster_whisper.audio import decode_audio
from vozflow.config import load_config
from vozflow.streaming import PalabraStreamer
from vozflow.transcriber import Transcriber
import sys
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent))
from _util import voz, tmp

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
S = os.path.dirname(os.path.abspath(__file__)); SR = 16000

REFERENCIA = ("hola esto es una prueba de dictado por voz el sistema debe "
              "transcribir tildes eñes y signos de puntuación correctamente")
audio = np.asarray(decode_audio(str(voz("prueba_es.wav")), sampling_rate=SR), dtype=np.float32)

def normalizar(t):
    import unicodedata, re
    t = t.lower()
    return re.sub(r"[^\wáéíóúüñ ]", "", t).split()

def wer(hip, ref):
    """Distancia de edicion por palabras / palabras de referencia."""
    h, r = normalizar(hip), normalizar(ref)
    d = np.zeros((len(r)+1, len(h)+1), dtype=int)
    d[:,0] = np.arange(len(r)+1); d[0,:] = np.arange(len(h)+1)
    for i in range(1, len(r)+1):
        for j in range(1, len(h)+1):
            d[i,j] = min(d[i-1,j]+1, d[i,j-1]+1, d[i-1,j-1] + (r[i-1] != h[j-1]))
    return d[len(r), len(h)] / len(r)

cfg = load_config()
tr = Transcriber(cfg.transcription, verbose=False)

def correr(usar_contexto):
    st = PalabraStreamer(SR)
    if not usar_contexto:
        st.contexto = ""
        original = tr.transcribe_palabras
        tr.transcribe_palabras = lambda a, contexto="": original(a, contexto="")
    emitido, paso = [], int(0.5 * SR)
    for fin in range(paso, len(audio) + paso, paso):
        t = st.nuevo_texto(audio[:min(fin, len(audio))], tr)
        if t: emitido.append(t)
    cola = st.cola(audio)
    if len(cola) >= int(0.2*SR):
        t = tr.transcribe(cola, contexto=st.contexto if usar_contexto else "")
        if t: emitido.append(" " + t)
    if not usar_contexto:
        tr.transcribe_palabras = original
    return "".join(emitido).strip()

print(f"referencia    : {REFERENCIA}\n")
sin = correr(False)
print(f"SIN contexto  : {sin}")
print(f"                WER {wer(sin, REFERENCIA)*100:.1f}%\n")
con = correr(True)
print(f"CON contexto  : {con}")
print(f"                WER {wer(con, REFERENCIA)*100:.1f}%\n")

w_sin, w_con = wer(sin, REFERENCIA), wer(con, REFERENCIA)
print(f"=> el contexto {'MEJORA' if w_con < w_sin else 'NO mejora' if w_con == w_sin else 'EMPEORA'} "
      f"la precision ({w_sin*100:.1f}% -> {w_con*100:.1f}%)")
