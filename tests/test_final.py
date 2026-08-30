"""No perder el final del dictado."""
import time, numpy as np
import vozflow.injector as I
from vozflow.streaming import hay_voz
from vozflow.config import load_config
import sys
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent))
from _util import voz, tmp

SR = 16000
cfg = load_config()

# --- 1. El portapapeles no se restaura antes de que la app lea lo pegado ---
portapapeles = ["PREVIO"]
I.pyperclip.copy = lambda t: portapapeles.__setitem__(0, t)
I.pyperclip.paste = lambda: portapapeles[0]
I.ventana_activa = lambda: 100

inj = I.Injector(cfg.injection)
inj._kb = type("K", (), {"release": lambda s, k: None, "press": lambda s, k: None,
                         "pressed": lambda s, k: __import__("contextlib").nullcontext()})()
inj.begin_session()
inj.append("lo ultimo que dije")
assert portapapeles[0] == "lo ultimo que dije"

t0 = time.perf_counter()
inj.end_session(restaurar=True)
espera_ms = (time.perf_counter() - t0) * 1000
assert espera_ms >= cfg.injection.restore_delay_ms * 0.9, f"solo espero {espera_ms:.0f} ms"
assert portapapeles[0] == "PREVIO"
print(f"1. espera {espera_ms:.0f} ms antes de restaurar el portapapeles  OK")
print(f"   (antes solo {cfg.injection.paste_delay_ms} ms: por eso se perdia el final)")

# --- 2. Si quedo texto sin escribir, NO se restaura ---
portapapeles[0] = "PREVIO"
inj.begin_session()
inj.append("texto del usuario")
inj.end_session(restaurar=False)
assert portapapeles[0] == "texto del usuario", portapapeles[0]
print("2. con texto pendiente no restaura: lo conserva          OK")

# --- 3. Una cola con voz baja y mucho silencio ya no se descarta ---
cola = np.concatenate([
    (np.random.default_rng(0).standard_normal(int(0.3*SR)) * 0.010).astype(np.float32),
    np.zeros(int(3.0*SR), dtype=np.float32),
])
rms_global = float(np.sqrt(np.mean(cola**2)))
assert rms_global < 0.004, f"el RMS global deberia quedar bajo el umbral: {rms_global:.5f}"
assert hay_voz(cola, SR) is True, "por tramos si debe detectar la ultima palabra"
print(f"3. cola con voz baja + silencio (RMS global {rms_global:.4f})     OK")
print("   detectada por tramos; antes se descartaba entera")

# --- 4. Silencio de verdad se sigue descartando ---
assert hay_voz(np.zeros(int(3.0*SR), dtype=np.float32), SR) is False
print("4. el silencio real se sigue descartando                 OK")

# --- 5. Se sigue grabando un momento tras soltar ---
assert cfg.audio.cola_ms >= 150, cfg.audio.cola_ms
print(f"5. cola de grabacion de {cfg.audio.cola_ms} ms tras soltar la tecla   OK")

print("\nTODOS LOS CASOS PASAN")
