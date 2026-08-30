"""Supresion de la tecla Windows en el hook de bajo nivel."""
import types
from pynput.keyboard import Key
from vozflow.hotkey import HotkeyListener

VK_LWIN, VK_CTRL, VK_A = 0x5B, 0xA2, 0x41
DOWN, UP, INJECTED = 0x0100, 0x0101, 0x10

class Suprimido(Exception): pass

def nuevo(spec="ctrl+win", bloquear=True):
    ev = []
    h = HotkeyListener(spec, lambda: ev.append("START"), lambda: ev.append("STOP"), bloquear)
    fake = types.SimpleNamespace()
    def suppress(): raise Suprimido
    fake.suppress_event = suppress
    h._listener = fake
    return h, ev

def evento(vk, flags=0):
    return types.SimpleNamespace(vkCode=vk, flags=flags)

def filtra(h, msg, vk, flags=0):
    """True si el evento fue suprimido (Windows no lo ve)."""
    try:
        h._filtro_win32(msg, evento(vk, flags))
        return False
    except Suprimido:
        return True

import time
def esperar(ev, n, t=1.0):
    fin = time.time() + t
    while time.time() < fin and len(ev) < n: time.sleep(0.01)

# 1. Nuestro propio Ctrl+V nunca se toca
h, ev = nuevo()
h._handle_press(Key.ctrl_l)
assert filtra(h, DOWN, VK_LWIN, INJECTED) is False, "un evento inyectado no debe suprimirse"
print("1. los eventos que inyectamos pasan siempre        OK")

# 2. Teclas ajenas al bloqueo no se tocan
assert filtra(h, DOWN, VK_A) is False and filtra(h, DOWN, VK_CTRL) is False
print("2. otras teclas no se ven afectadas                OK")

# 3. Win con Ctrl ya pulsado: se suprime Y activa la combinacion
h, ev = nuevo(); h._handle_press(Key.ctrl_l)
assert filtra(h, DOWN, VK_LWIN) is True, "Windows no debe ver esta tecla"
esperar(ev, 1)
assert ev == ["START"], f"la combinacion debe activarse igualmente: {ev}"
print("3. Win se bloquea y aun asi arranca la grabacion   OK")

# 4. Autorrepeticion: se sigue suprimiendo, sin redisparar
assert filtra(h, DOWN, VK_LWIN) is True
esperar(ev, 2, 0.3); assert ev == ["START"], f"no debe redisparar: {ev}"
print("4. la autorrepeticion se bloquea sin redisparar    OK")

# 5. El keyup tambien se suprime, o Windows creeria la tecla hundida para siempre
assert filtra(h, UP, VK_LWIN) is True
esperar(ev, 2)
assert ev == ["START", "STOP"], f"debe parar la grabacion: {ev}"
print("5. el keyup se bloquea y para la grabacion         OK")

# 6. Simetria: si el keydown NO se suprimio, el keyup tampoco
h, ev = nuevo()
assert filtra(h, DOWN, VK_LWIN) is False, "sin Ctrl pulsado, Win es del usuario"
assert filtra(h, UP, VK_LWIN) is False, "y su keyup debe pasar tambien"
print("6. simetria keydown/keyup: nunca deja Win colgada  OK")

# 7. Con bloquear_win = false no se toca nada
h, ev = nuevo(bloquear=False); h._handle_press(Key.ctrl_l)
assert filtra(h, DOWN, VK_LWIN) is False
print("7. bloquear_win=false desactiva la supresion       OK")

# 8. Con un atajo sin Windows no se activa el bloqueo
h, _ = nuevo("ctrl+alt")
assert h.bloquea_win is False and h._vk_bloqueados == set()
print("8. atajo sin Win: no se bloquea nada               OK")

print("\nTODOS LOS CASOS PASAN")
