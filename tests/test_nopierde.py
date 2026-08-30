"""El texto dictado nunca se pierde, y un cambio de foco no cancela el dictado."""
import time, numpy as np
import vozflow.injector as I
import vozflow.streaming as ST
import vozflow.app as A
from vozflow.config import load_config

portapapeles = ["CONTENIDO PREVIO DEL USUARIO"]
escrito, ventana = [], [100]
I.ventana_activa = lambda: ventana[0]
I.pyperclip.copy = lambda t: portapapeles.__setitem__(0, t)
I.pyperclip.paste = lambda: portapapeles[0]

class FakeStreamer:
    def __init__(self, sr, **k): self.sr, self.committed, self._n = sr, 0, 0
    def nuevo_texto(self, audio, tr):
        objetivo = (self._n + 1) * 2 * self.sr
        if len(audio) >= objetivo and self._n < 2:
            self._n += 1; self.committed = objetivo
            return f" bloque{self._n}"
        return ""
    def cola(self, audio): return audio[self.committed:]

class FakeTranscriber:
    device, compute_type, load_seconds = "cuda", "int8", 0.0
    def __init__(self, *a, **k): pass
    def transcribe(self, audio, **k): return "final"

class FakeRecorder:
    def __init__(self, *a, **k):
        import threading; self.limit_reached = threading.Event(); self.t0 = 0
    def start(self): self.t0 = time.time()
    is_recording = property(lambda self: False)
    @staticmethod
    def _senal(n): return np.full(n, 0.05, dtype=np.float32)
    def snapshot(self): return self._senal(int((time.time() - self.t0) * 16000))
    def stop(self): return self._senal(int(5.0 * 16000))

class FakeInjector(I.Injector):
    def _pegar(self, t): escrito.append(t)

ST.crear_streamer = lambda cfg, sr: FakeStreamer(sr)
A.Transcriber, A.Recorder, A.Injector = FakeTranscriber, FakeRecorder, FakeInjector

cfg = load_config(); cfg.feedback.sounds = False; cfg.overlay.enabled = False
cfg.streaming.interval_ms = 150

def dictar(segundos, guion=None):
    """guion: lista de (segundo, ventana) para simular cambios de foco."""
    escrito.clear(); ventana[0] = 100
    portapapeles[0] = "CONTENIDO PREVIO DEL USUARIO"
    app = A.App(cfg); app._cargar_modelo(); app.toggle()
    t0 = time.time()
    for cuando, v in (guion or []):
        while time.time() - t0 < cuando: time.sleep(0.02)
        ventana[0] = v
    while time.time() - t0 < segundos: time.sleep(0.02)
    app.toggle()
    for _ in range(300):
        if app.state is A.State.IDLE: break
        time.sleep(0.02)
    return app

# --- 1. Camino feliz: se escribe todo y el portapapeles se restaura ---
app = dictar(4.6)
assert escrito == ["bloque1", " bloque2", " final"], escrito
assert portapapeles[0] == "CONTENIDO PREVIO DEL USUARIO", portapapeles[0]
assert app._texto_perdido is False
print("1. dictado normal: escribe todo y restaura el portapapeles   OK")

# --- 2. El foco se va y VUELVE: no se pierde nada, se reintenta ---
app = dictar(4.8, guion=[(1.5, 999), (3.2, 100)])
assert "".join(escrito) == "bloque1 bloque2 final", escrito
assert app._texto_perdido is False, "no deberia darse por perdido"
assert portapapeles[0] == "CONTENIDO PREVIO DEL USUARIO"
print("2. el foco se va y vuelve: reintenta y no pierde nada        OK")

# --- 3. El foco NUNCA vuelve: nada se escribe, pero el texto se salva ---
app = dictar(5.0, guion=[(0.4, 999)])
assert escrito == [], f"no debe escribir en la ventana ajena: {escrito}"
assert app._texto_perdido is True
assert portapapeles[0] == "bloque1 bloque2 final", portapapeles[0]
print("3. el foco no vuelve: texto COMPLETO en el portapapeles      OK")
print("   -> portapapeles previo NO restaurado, a proposito")

print("\nTODOS LOS CASOS PASAN")
