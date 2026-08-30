"""Integracion del clic del indicador, sin GPU ni microfono ni pegado real."""
import time
import numpy as np
import vozflow.app as A
from vozflow.config import load_config

pegado = []

class FakeTranscriber:
    device, compute_type, load_seconds = "cuda", "int8_float16", 0.0
    def __init__(self, *a, **k): pass
    def transcribe(self, audio, **k): return "texto de prueba"

class FakeRecorder:
    def __init__(self, *a, **k):
        import threading; self.limit_reached = threading.Event()
    def start(self): pass
    def stop(self): return np.zeros(16000 * 2, dtype=np.float32)  # 2 s

import vozflow.injector as I
class FakeInjector(I.Injector):
    def _pegar(self, text): pegado.append(text)

A.Transcriber, A.Recorder, A.Injector = FakeTranscriber, FakeRecorder, FakeInjector

cfg = load_config()
cfg.feedback.sounds = False
cfg.streaming.enabled = False  # esta suite cubre el modo de pegado unico
app = A.App(cfg); app._cargar_modelo()

assert type(app.overlay).__name__ == "Overlay", "el indicador deberia estar activo"
print("1. indicador creado segun config.toml              OK")

assert app.state is A.State.IDLE and app.overlay._state == "idle"

app.toggle()   # primer clic
assert app.state is A.State.RECORDING, app.state
assert app.overlay._state == "recording", app.overlay._state
print("2. primer clic -> RECORDING + indicador rojo       OK")

app.toggle()   # segundo clic
for _ in range(100):
    if app.state is A.State.IDLE and pegado: break
    time.sleep(0.02)
assert pegado == ["texto de prueba"], pegado
assert app.state is A.State.IDLE, app.state
assert app.overlay._state == "idle", app.overlay._state
print("3. segundo clic -> transcribe, pega y vuelve a IDLE OK")

# Un clic durante TRANSCRIBING no debe encolar nada
app.state = A.State.TRANSCRIBING
app.toggle()
assert app.state is A.State.TRANSCRIBING, "un clic mientras procesa se ignora"
print("4. clic durante el proceso se ignora               OK")

# La hotkey y el clic comparten camino: soltar sin grabar no rompe
app.state = A.State.IDLE
app._on_release()
assert app.state is A.State.IDLE
print("5. soltar sin estar grabando no hace nada          OK")

print("\nTODOS LOS CASOS PASAN")
