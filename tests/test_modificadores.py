"""Nunca envenenar el estado del teclado del usuario."""
from pynput.keyboard import Key
import vozflow.injector as I
from vozflow.config import load_config

teclas = [k for k, _ in I._MODIFIERS]

# 1. La tecla Windows jamas se suelta
assert Key.cmd not in teclas and Key.cmd_l not in teclas and Key.cmd_r not in teclas, teclas
print("1. la tecla Windows nunca se suelta                  OK")
print("   (un keyup de Win suelto es lo que abre el menu Inicio)")

# 2. Siguen cubiertos los modificadores que si conviene limpiar
for k in (Key.ctrl_l, Key.ctrl_r, Key.alt_l, Key.alt_r, Key.shift_l, Key.shift_r):
    assert k in teclas, f"falta {k}"
print("2. Ctrl, Alt y Shift si se limpian                   OK")

# 3. No se suelta una tecla que el usuario mantiene pulsada de verdad
hundidas = {0xA2}                      # el usuario tiene Ctrl izquierdo abajo
I._pulsada_fisicamente = lambda vk: vk in hundidas
soltadas = []
inj = I.Injector(load_config().injection)
inj._kb = type("K", (), {"release": lambda self, k: soltadas.append(k)})()
inj._release_modifiers()

assert Key.ctrl_l not in soltadas, "no debe soltar una tecla fisicamente pulsada"
assert Key.alt_l in soltadas and Key.shift_l in soltadas, soltadas
print("3. no suelta lo que el usuario tiene hundido         OK")
print("   (soltarlo es lo que dejaba Ctrl trabado y abria procesos)")

# 4. Sin nada hundido, se limpian todos
hundidas.clear(); soltadas.clear()
inj._release_modifiers()
assert len(soltadas) == len(teclas), soltadas
print("4. sin nada hundido, limpia todos los modificadores  OK")

print("\nTODOS LOS CASOS PASAN")
