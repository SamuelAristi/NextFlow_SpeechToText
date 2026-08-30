"""Simula un dictado en vivo: 3 frases con pausas, alimentadas poco a poco."""
import os, numpy as np
from faster_whisper.audio import decode_audio
from vozflow.config import load_config
from vozflow.streaming import FraseStreamer
from vozflow.transcriber import Transcriber
import sys
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent))
from _util import voz, tmp

S = os.path.dirname(os.path.abspath(__file__))
SR = 16000

partes, limites = [], []
for i in (1, 2, 3):
    a = decode_audio(str(voz(f"frase{i}.wav")), sampling_rate=SR)
    partes.append(np.asarray(a, dtype=np.float32))
    partes.append(np.zeros(int(1.2 * SR), dtype=np.float32))   # pausa entre frases
audio = np.concatenate(partes)
print(f"audio total: {len(audio)/SR:.1f} s (3 frases + pausas de 1,2 s)\n")

cfg = load_config()
tr = Transcriber(cfg.transcription, verbose=False)
cutter = FraseStreamer(SR, silence_ms=cfg.streaming.silence_ms, max_chunk_s=cfg.streaming.max_chunk_s)

emitido, cortes = [], []
paso = int(0.7 * SR)              # el bucle real mira cada 700 ms
for fin in range(paso, len(audio) + paso, paso):
    texto = cutter.nuevo_texto(audio[:min(fin, len(audio))], tr)
    if texto:
        cortes.append(round(cutter.committed / SR, 1))
        emitido.append(texto.strip())
        print(f"  t={min(fin,len(audio))/SR:5.1f}s  ->  {texto.strip()}")

cola = cutter.cola(audio)
if len(cola) >= int(0.2 * SR):
    t = tr.transcribe(cola)
    if t:
        emitido.append(t)
        print(f"  al soltar  ->  {t}")

print(f"\ncortes (s): {cortes}")
completo = " ".join(emitido)
print(f"texto final: {completo}\n")

assert len(emitido) >= 3, f"deberia emitir al menos 3 trozos, emitio {len(emitido)}"
for clave in ("primera", "segunda", "tercera"):
    assert clave in completo.lower(), f"falta '{clave}' en el resultado"
palabras = completo.lower().split()
assert palabras.count("primera") == 1, "la primera frase se emitio dos veces"
assert palabras.count("segunda") == 1, "la segunda frase se emitio dos veces"
assert cutter.committed <= len(audio), "el puntero se paso del final"
print("OK: 3 frases emitidas por separado, sin duplicados ni texto perdido")
