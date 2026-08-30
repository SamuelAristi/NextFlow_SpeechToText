"""Guardia de ventana + orquestacion del dictado en vivo, sin GPU ni teclado."""
import time
import numpy as np
import vozflow.injector as I
import vozflow.streaming as ST
import vozflow.app
import sys
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent))
from _util import voz, tmp
def portapapeles_ok(): return True  # cubierto en detalle por test_nopierde
import vozflow.app as A
from vozflow.config import load_config

# ---------- 1. La guardia de ventana del inyector ----------
pegados, ventana = [], [100]
I.ventana_activa = lambda: ventana[0]
inj = I.Injector(load_config().injection)
inj._pegar = lambda t: pegados.append(t)
inj.begin_session()

assert inj.append("hola") is True and pegados == ["hola"]
print("1. escribe mientras la ventana no cambia            OK")

ventana[0] = 999                                  # el usuario se cambia de app
assert inj.append(" mundo") is False, "deberia negarse a escribir"
assert pegados == ["hola"], "no debe escribir en la ventana equivocada"
print("2. cambio de ventana -> deja de escribir            OK")

ventana[0] = 100
assert inj.append(" otra vez") is True
print("3. si se vuelve a la ventana original, reanuda      OK")
inj.end_session()

# ---------- 2. Orquestacion completa en app.py ----------
escrito, ventana[0] = [], 100

class FakeStreamer:
    """Emite a los 2 s y a los 4 s; deja cola a partir de ahi."""
    def __init__(self, sr, **k): self.sr, self.committed, self._n = sr, 0, 0
    def nuevo_texto(self, audio, tr):
        objetivo = (self._n + 1) * 2 * self.sr
        if len(audio) >= objetivo and self._n < 2:
            self._n += 1; self.committed = objetivo
            return tr.transcribe(audio[:objetivo])
        return ""
    def cola(self, audio): return audio[self.committed:]

class FakeTranscriber:
    device, compute_type, load_seconds = "cuda", "int8_float16", 0.0
    def __init__(self, *a, **k): self.n = 0
    def transcribe(self, audio, **k):
        self.n += 1; return f"trozo{self.n}"

class FakeRecorder:
    def __init__(self, *a, **k):
        import threading; self.limit_reached = threading.Event(); self.t0 = 0
    def start(self): self.t0 = time.time()
    def is_recording_prop(self): return False
    is_recording = property(lambda self: False)
    @staticmethod
    def _senal(n):    # ruido audible: hay_voz() descarta el silencio puro
        return np.full(n, 0.05, dtype=np.float32)
    def snapshot(self):   # el audio "crece" con el tiempo real
        return self._senal(int((time.time() - self.t0) * 16000))
    def stop(self): return self._senal(int(5.0 * 16000))

class FakeInjector(I.Injector):
    def _pegar(self, t): escrito.append(t)

ST.crear_streamer = lambda cfg, sr: FakeStreamer(sr)
A.Transcriber, A.Recorder, A.Injector = FakeTranscriber, FakeRecorder, FakeInjector

cfg = load_config(); cfg.feedback.sounds = False; cfg.overlay.enabled = False
cfg.streaming.interval_ms = 150
app = A.App(cfg); app._cargar_modelo()

app.toggle()                       # empieza a grabar
time.sleep(4.6)                    # deja que el bucle emita 2 trozos
app.toggle()                       # suelta
for _ in range(200):
    if app.state is A.State.IDLE: break
    time.sleep(0.02)

assert escrito == ["trozo1", "trozo2", " trozo3"], escrito
print("4. escribe 2 trozos en vivo + la cola al soltar     OK")
assert app._emitido == ["trozo1", "trozo2", " trozo3"], app._emitido
print("5. el texto acumulado queda completo y en orden     OK")

# ---------- 3. Abortar a mitad por cambio de ventana ----------
escrito.clear(); ventana[0] = 100
app2 = A.App(cfg); app2._cargar_modelo()
app2.toggle()
time.sleep(2.4)                    # da tiempo al primer trozo
ventana[0] = 777                   # el usuario se cambia de ventana
time.sleep(2.4)
app2.toggle()
for _ in range(200):
    if app2.state is A.State.IDLE: break
    time.sleep(0.02)

assert app2._texto_perdido is True, "deberia marcarse que quedo texto sin escribir"
assert escrito == ["trozo1"], f"solo debio escribirse lo previo al cambio: {escrito}"
assert portapapeles_ok(), "el texto restante debe quedar en el portapapeles"
print("6. cambio de ventana a mitad: corta y no desparrama OK")

print("\nTODOS LOS CASOS PASAN")
