"""Cuanto tarda cada palabra en aparecer, y si el texto sigue siendo correcto."""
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
REF = ("hola esto es una prueba de dictado por voz el sistema debe transcribir "
       "tildes eñes y signos de puntuación correctamente")
audio = np.asarray(decode_audio(str(voz("prueba_es.wav")), sampling_rate=SR), dtype=np.float32)

def palabras(t):
    import re
    return re.sub(r"[^\wáéíóúüñ ]", "", t.lower()).split()

def wer(hip, ref):
    h, r = palabras(hip), palabras(ref)
    d = np.zeros((len(r)+1, len(h)+1), dtype=int)
    d[:,0] = np.arange(len(r)+1); d[0,:] = np.arange(len(h)+1)
    for i in range(1, len(r)+1):
        for j in range(1, len(h)+1):
            d[i,j] = min(d[i-1,j]+1, d[i,j-1]+1, d[i-1,j-1] + (r[i-1] != h[j-1]))
    return d[len(r), len(h)] / len(r)

cfg = load_config()
tr = Transcriber(cfg.transcription, verbose=False)

def correr(intervalo_s, min_audio, beam):
    st = PalabraStreamer(SR, min_audio_s=min_audio)
    st.BEAM_EN_VIVO = beam
    paso = int(intervalo_s * SR)
    emitido, primer_t, retrasos = [], None, []
    for fin in range(paso, len(audio) + paso, paso):
        ahora = min(fin, len(audio))
        antes = st.committed
        t = st.nuevo_texto(audio[:ahora], tr)
        if t:
            if primer_t is None: primer_t = ahora / SR
            # retraso = cuanto despues del audio confirmado se emite
            retrasos.append(ahora / SR - st.committed / SR)
            emitido.append(t)
    cola = st.cola(audio)
    if len(cola) >= int(0.2*SR):
        x = tr.transcribe(cola, contexto=st.contexto)
        if x: emitido.append(" " + x)
    texto = "".join(emitido).strip()
    return primer_t, (sum(retrasos)/len(retrasos) if retrasos else 0), len(emitido), texto

print("config                                1a palabra  retraso medio  trozos   WER")
print("-" * 78)
for etiqueta, iv, ma, beam in [
    ("ANTES (int 0.5, min 0.8, beam 5)", 0.5, 0.8, 5),
    ("AHORA (int 0.3, min 0.8, beam 1)", 0.3, 0.8, 1),
]:
    p, r, n, texto = correr(iv, ma, beam)
    print(f"{etiqueta:37s} {p:5.1f}s      {r:5.2f}s      {n:3d}   {wer(texto, REF)*100:5.1f}%")
    print(f"    -> {texto}")
