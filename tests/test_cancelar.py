"""Cancelar deshace lo escrito, y NUNCA borra en la ventana equivocada."""
import time, numpy as np
import vozflow.injector as I
import vozflow.streaming as ST
import vozflow.app as A
from vozflow.config import load_config
from pynput.keyboard import Key

portapapeles, escrito, borrados, ventana = ["PREVIO"], [], [0], [100]
I.ventana_activa = lambda: ventana[0]
I.pyperclip.copy = lambda t: portapapeles.__setitem__(0, t)
I.pyperclip.paste = lambda: portapapeles[0]
I._pulsada_fisicamente = lambda vk: False

# --- 1. borrar() manda tantos retrocesos como caracteres ---
inj = I.Injector(load_config().injection)
class Teclado:
    def press(self, k):
        if k == Key.backspace: borrados[0] += 1
    def release(self, k): pass
inj._kb = Teclado()
inj.begin_session()
assert inj.borrar(12) == 12 and borrados[0] == 12
print("1. borrar(12) manda 12 retrocesos                       OK")

# --- 2. Si la ventana cambio, NO borra nada (lo critico) ---
borrados[0] = 0
ventana[0] = 999
assert inj.borrar(12) == 0 and borrados[0] == 0, "no debe borrar en otra ventana"
print("2. con otra ventana delante no borra NADA               OK")
print("   (borrar a ciegas destruiria texto del usuario)")
ventana[0] = 100

# --- 3. Tope de seguridad ---
borrados[0] = 0
assert inj.borrar(99999) == I.MAX_BORRADO
print(f"3. tope de seguridad en {I.MAX_BORRADO} retrocesos                OK")
inj.end_session()

# --- 4. Cancelar en mitad de un dictado deshace lo escrito ---
class FakeStreamer:
    def __init__(self, sr, **k): self.sr, self.committed, self._n = sr, 0, 0
    def nuevo_texto(self, audio, tr):
        objetivo = (self._n + 1) * 1 * self.sr
        if len(audio) >= objetivo and self._n < 3:
            self._n += 1; self.committed = objetivo
            return "hola "
        return ""
    def cola(self, audio): return audio[self.committed:]

class FakeTranscriber:
    device, compute_type, load_seconds = "cuda", "int8", 0.0
    def __init__(self, *a, **k): pass
    def transcribe(self, audio, **k): return "final"

class FakeRecorder:
    def __init__(self, *a, **k):
        import threading; self.limit_reached = threading.Event(); self.t0 = 0; self.nivel = 0.0
    def start(self): self.t0 = time.time()
    is_recording = property(lambda self: False)
    @staticmethod
    def _senal(n): return np.full(n, 0.05, dtype=np.float32)
    def snapshot(self): return self._senal(int((time.time() - self.t0) * 16000))
    def stop(self): return self._senal(int(3.0 * 16000))

class FakeInjector(I.Injector):
    def _pegar(self, t): escrito.append(t)
    def borrar(self, n):
        if self._hwnd and I.ventana_activa() != self._hwnd: return 0
        borrados[0] += min(n, I.MAX_BORRADO); return min(n, I.MAX_BORRADO)

ST.crear_streamer = lambda cfg, sr: FakeStreamer(sr)
A.Transcriber, A.Recorder, A.Injector = FakeTranscriber, FakeRecorder, FakeInjector
cfg = load_config(); cfg.feedback.sounds = False; cfg.overlay.enabled = False
cfg.streaming.interval_ms = 120

escrito.clear(); borrados[0] = 0; portapapeles[0] = "PREVIO"; ventana[0] = 100
app = A.App(cfg); app._cargar_modelo(); app.toggle()
time.sleep(2.4)                       # deja que escriba dos trozos
escrito_antes = "".join(escrito)
app.cancelar()
for _ in range(300):
    if app.state is A.State.IDLE: break
    time.sleep(0.02)

assert escrito_antes, "el test necesita que se hubiera escrito algo"
assert borrados[0] == len(escrito_antes), f"{borrados[0]} != {len(escrito_antes)}"
print(f"4. cancelar deshace los {borrados[0]} caracteres escritos          OK")
assert portapapeles[0] == "PREVIO", portapapeles[0]
print("5. y restaura tu portapapeles                           OK")

# --- 6. Tras cancelar no se escribe nada mas ---
n = len(escrito)
time.sleep(0.5)
assert len(escrito) == n, "no debe seguir escribiendo tras cancelar"
assert app.state is A.State.IDLE
print("6. tras cancelar no se escribe nada mas                 OK")

# --- 7. Cancelar sin estar grabando no hace nada ---
borrados[0] = 0
app.cancelar()
time.sleep(0.2)
assert borrados[0] == 0
print("7. cancelar en reposo no hace nada                      OK")

print("\nTODOS LOS CASOS PASAN")

# --- 8. El sustituto mudo implementa la interfaz completa del indicador ---
from vozflow.overlay import Overlay as _Ov
publicos = {m for m in dir(_Ov) if not m.startswith("_") and callable(getattr(_Ov, m))}
usados = {"set_state", "avisar", "stop"}
faltan = usados - set(dir(A._SinIndicador))
assert not faltan, f"a _SinIndicador le faltan metodos: {faltan}"
print("8. _SinIndicador implementa toda la interfaz usada       OK")
print("   (sin esto, overlay.enabled=false rompia cancelar)")
