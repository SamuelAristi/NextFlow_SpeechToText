"""El indicador anclado al borde: formas, zonas de los botones y onda."""
import json, time, types
from pathlib import Path
from vozflow.overlay import Overlay, CLAVE_TRANSPARENTE
import sys
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent))
from _util import voz, tmp

POS = tmp("orbe_pos.json"); POS.unlink(missing_ok=True)

nivel, acciones = [0.0], []
ov = Overlay(lambda: acciones.append("toggle"), lambda: acciones.append("quit"),
             POS, modo="auto", nivel_voz=lambda: nivel[0],
             on_cancel=lambda: acciones.append("cancel"), hotkey="F9")
ov.build(); ov.root.update()
ev = lambda x=0, y=0, xr=0, yr=0: types.SimpleNamespace(x=x, y=y, x_root=xr, y_root=yr)

# 1. En reposo, boton redondo pequeno
assert ov._forma == ("boton", Overlay.BOTON, Overlay.BOTON), ov._forma
print(f"1. en reposo: boton redondo de {Overlay.BOTON} px               OK")

# 2. Con el raton encima se despliega la pastilla con el atajo
ov._al_entrar(); ov._tick(); ov.root.update()
assert ov._forma[0] == "pastilla" and ov._forma[1] == Overlay.PILL_W, ov._forma
print(f"2. al pasar el raton: pastilla 'Dictar F9' de {Overlay.PILL_W} px  OK")
ov._al_salir_raton()

# 3. Al dictar, capsula vertical
ov.set_state("recording"); ov._tick(); ov.root.update()
assert ov._forma == ("capsula", Overlay.CAP_W, Overlay.CAP_H), ov._forma
print(f"3. dictando: capsula vertical {Overlay.CAP_W}x{Overlay.CAP_H}            OK")

# 4. Queda anclada al borde derecho pase lo que pase
derecha = ov.root.winfo_x() + ov._forma[1]
ov._al_entrar(); ov.set_state("idle"); ov._tick(); ov.root.update()
assert abs((ov.root.winfo_x() + ov._forma[1]) - derecha) <= 1, "el borde derecho debe quedarse fijo"
print("4. el borde derecho no se mueve al cambiar de forma     OK")
ov._al_salir_raton(); ov.set_state("recording"); ov._tick(); ov.root.update()

# 5. Zonas: arriba cancela, abajo acepta, en medio alterna
h = Overlay.CAP_H
assert ov._zona(ev(y=20)) == "cancelar", ov._zona(ev(y=20))
assert ov._zona(ev(y=h - 20)) == "aceptar"
assert ov._zona(ev(y=h // 2)) == "cuerpo"
print("5. zonas: X arriba, check abajo, cuerpo en medio        OK")

# 6. Pulsar la X llama a cancelar, no a grabar
acciones.clear()
ov._al_pulsar(ev(y=20)); ov._al_soltar(ev(y=20))
assert acciones == ["cancel"], acciones
ov._al_pulsar(ev(y=h - 20)); ov._al_soltar(ev(y=h - 20))
assert acciones == ["cancel", "toggle"], acciones
print("6. la X cancela y el check acepta                       OK")

# 7. La onda sigue al microfono
nivel[0] = 0.12
for _ in range(20): ov._tick()
assert max(ov._onda) > 0.5, f"la onda deberia llenarse: {max(ov._onda):.2f}"
nivel[0] = 0.0
for _ in range(60): ov._tick()
assert max(ov._onda) < 0.15, f"y vaciarse al callar: {max(ov._onda):.2f}"
print("7. la onda sube con la voz y se vacia al callar          OK")

# 8. El aviso se muestra y caduca solo
ov.set_state("idle"); ov.avisar("Dictado cancelado"); ov._tick(); ov.root.update()
assert ov._forma[0] == "aviso", ov._forma
ov._aviso_hasta = time.monotonic() - 1; ov._tick(); ov.root.update()
assert ov._forma[0] != "aviso", "el aviso debe caducar solo"
print("8. el aviso 'Dictado cancelado' aparece y caduca         OK")

# 9. Arrastrar mueve el ancla y la guarda
acciones.clear()
ov._al_pulsar(ev(y=h//2, xr=500, yr=500))
ov._al_arrastrar(ev(xr=460, yr=430)); ov._al_soltar(ev(xr=460, yr=430))
assert acciones == [], "arrastrar no debe disparar acciones"
assert json.loads(POS.read_text())["y"] < 500
print("9. arrastrar mueve y guarda, sin disparar acciones       OK")

# 10. El fondo usa la clave de transparencia (esquinas reales)
assert ov.lienzo["bg"] == CLAVE_TRANSPARENTE
print("10. el fondo es la clave transparente (esquinas reales)  OK")

ov._salir = True; ov._tick()
POS.unlink(missing_ok=True)
print("\nTODOS LOS CASOS PASAN")
