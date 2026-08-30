from pynput.keyboard import Key
from vozflow.hotkey import HotkeyListener, parse_combo

eventos = []
def hl(spec):
    eventos.clear()
    return HotkeyListener(spec, lambda: eventos.append("START"), lambda: eventos.append("STOP"))

# 1. ctrl+win con las teclas izquierdas
h = hl("ctrl+win")
h._handle_press(Key.ctrl_l);            assert eventos == [], "ctrl solo no debe disparar"
h._handle_press(Key.cmd);               assert eventos == ["START"], eventos
h._handle_press(Key.cmd)  # repeticion de Windows
assert eventos == ["START"], f"la repeticion no debe redisparar: {eventos}"
h._handle_release(Key.cmd);             assert eventos == ["START","STOP"], eventos
h._handle_release(Key.ctrl_l);          assert eventos == ["START","STOP"], "no debe disparar dos veces"
print("1. ctrl+win (izquierdas, con repeticion)      OK")

# 2. Mismo combo con las teclas derechas
h = hl("ctrl+win")
h._handle_press(Key.ctrl_r); h._handle_press(Key.cmd_r)
assert eventos == ["START"], eventos
h._handle_release(Key.ctrl_r)   # soltar la OTRA tecla tambien corta
assert eventos == ["START","STOP"], eventos
print("2. ctrl+win (derechas, suelta ctrl primero)   OK")

# 3. Orden inverso de pulsacion
h = hl("ctrl+win")
h._handle_press(Key.cmd); h._handle_press(Key.ctrl_r)
assert eventos == ["START"], eventos
print("3. ctrl+win pulsado en orden inverso          OK")

# 4. Una tecla que no es del combo no interfiere
h = hl("ctrl+win")
h._handle_press(Key.shift); h._handle_press(Key.ctrl_l)
assert eventos == [], "shift+ctrl no es el combo"
h._handle_press(Key.cmd);   assert eventos == ["START"], eventos
h._handle_release(Key.shift); assert eventos == ["START"], "soltar shift no debe cortar"
print("4. teclas ajenas no interfieren               OK")

# 5. Compatibilidad con el formato antiguo de tecla suelta
h = hl("ctrl_r")
h._handle_press(Key.ctrl_l); assert eventos == [], "ctrl_r no debe activarse con ctrl_l"
h._handle_press(Key.ctrl_r); assert eventos == ["START"], eventos
h._handle_release(Key.ctrl_r); assert eventos == ["START","STOP"], eventos
print("5. tecla suelta 'ctrl_r' sigue funcionando    OK")

# 6. Errores claros
try:
    parse_combo("ctrl+banana"); raise AssertionError("deberia fallar")
except ValueError as e:
    assert "banana" in str(e)
print("6. combo invalido da error legible            OK")

print("\nTODOS LOS CASOS PASAN")

# --- Los valores por defecto del codigo y config.example.toml no pueden divergir ---
from pathlib import Path
from vozflow.config import load_config, Config
_raiz = Path(__file__).resolve().parent.parent
_ej, _def = load_config(_raiz / "config.example.toml"), Config()
_difs = [
    (sec, campo)
    for sec in ("hotkey", "audio", "transcription", "injection", "feedback", "overlay", "streaming")
    for campo in vars(getattr(_ej, sec))
    if getattr(getattr(_ej, sec), campo) != getattr(getattr(_def, sec), campo)
]
assert not _difs, f"config.example.toml difiere de los valores por defecto: {_difs}"
print("7. config.example.toml coincide con los defectos del codigo  OK")
