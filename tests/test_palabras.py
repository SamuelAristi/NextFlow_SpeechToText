"""Dictado palabra a palabra sobre voz real, simulando el avance en tiempo real."""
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

partes = []
for i in (1, 2, 3):
    partes.append(np.asarray(decode_audio(str(voz(f"frase{i}.wav")), sampling_rate=SR), dtype=np.float32))
    partes.append(np.zeros(int(1.0 * SR), dtype=np.float32))
audio = np.concatenate(partes)
print(f"audio: {len(audio)/SR:.1f} s\n")

cfg = load_config()
tr = Transcriber(cfg.transcription, verbose=False)
st = PalabraStreamer(SR)

emitido, paso = [], int(0.5 * SR)
for fin in range(paso, len(audio) + paso, paso):
    t = st.nuevo_texto(audio[:min(fin, len(audio))], tr)
    if t:
        emitido.append(t)
        print(f"  t={min(fin,len(audio))/SR:5.1f}s  +{t}")

cola = st.cola(audio)
if len(cola) >= int(0.2 * SR):
    t = tr.transcribe(cola)
    if t:
        emitido.append(" " + t)
        print(f"  al soltar +  {t}")

completo = "".join(emitido).strip()
print(f"\nemisiones: {len(emitido)}")
print(f"texto final: {completo}\n")

palabras = [w.strip(".,;:¿?¡!").lower() for w in completo.split()]
assert len(emitido) >= 6, f"deberia emitir en muchos trozos pequenos, no {len(emitido)}"
for clave in ("primera", "segunda", "tercera"):
    assert clave in palabras, f"falta '{clave}'"
    assert palabras.count(clave) == 1, f"'{clave}' se emitio {palabras.count(clave)} veces"
assert "  " not in completo, "espacios dobles en el texto emitido"
assert st.committed <= len(audio)
print("OK: emision incremental por palabras, sin duplicados ni espacios dobles")
