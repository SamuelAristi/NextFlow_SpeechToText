"""Simula el mecanismo real: Ctrl+C cae dentro de un callback de tkinter."""
import sys
from pathlib import Path
from vozflow.overlay import Overlay

modo = sys.argv[1]
ov = Overlay(lambda: None, lambda: None, Path(sys.argv[2]))
ov.build()

if modo == "sin-arreglo":
    del ov.root.report_callback_exception   # vuelve al comportamiento por defecto

ov.root.after(600, lambda: (_ for _ in ()).throw(KeyboardInterrupt("ctrl+c")))
ov.root.after(80, ov._tick)
ov.root.mainloop()
print("MAINLOOP-TERMINADO", flush=True)
