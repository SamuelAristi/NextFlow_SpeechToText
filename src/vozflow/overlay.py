"""Indicador flotante anclado al borde, al estilo de Wispr Flow.

Tres formas segun el momento:

  reposo        un boton redondo con el microfono, discreto en el borde
                (al pasar el raton se despliega y recuerda el atajo)
  dictando      capsula vertical con [X] cancelar, la onda de tu voz, y
                [check] aceptar
  aviso         pastilla horizontal con un mensaje breve

Dos restricciones de tkinter marcan el diseno:

1. El mainloop tiene que vivir en el hilo principal. Por eso `app.run()` manda el
   listener de teclado a un hilo aparte y le cede el principal a esta ventana.
2. Los widgets no se pueden tocar desde otros hilos. Por eso `set_state()` solo
   escribe una variable (asignacion atomica en CPython) y es `_tick`, ya dentro
   del hilo de la UI, quien redibuja.

Las esquinas redondeadas son reales: en Windows se pinta el fondo con un color
que se declara transparente (`-transparentcolor`), asi que todo lo que quede
fuera de la capsula desaparece en vez de verse como un rectangulo negro.
"""

from __future__ import annotations

import json
import sys
import time
import tkinter as tk
import traceback
from collections import deque
from pathlib import Path
from typing import Callable

#: Color que Windows convierte en transparente. Un magenta que nunca se usa en
#: el dibujo, para no agujerear nada por accidente.
CLAVE_TRANSPARENTE = "#ff00ff"

CAPSULA = "#1c1c1e"
BORDE = "#2f3033"
TEXTO = "#f2f2f7"
TENUE = "#8e8e93"
ONDA = "#f2f2f7"
ACENTO_REC = "#ff453a"
ACENTO_OK = "#30d158"
ACENTO_PROC = "#ffd60a"

#: RMS del microfono que se considera voz a volumen normal.
NIVEL_REFERENCIA = 0.08
UMBRAL_ARRASTRE_PX = 4
BARRAS_ONDA = 15
AVISO_S = 2.2


class Overlay:
    BOTON = 44          # reposo: boton redondo
    PILL_W, PILL_H = 208, 44   # reposo con el raton encima, y avisos
    CAP_W, CAP_H = 48, 158     # dictando: capsula vertical

    def __init__(
        self,
        on_toggle: Callable[[], None],
        on_quit: Callable[[], None],
        state_path: Path,
        modo: str = "auto",
        nivel_voz: Callable[[], float] | None = None,
        on_cancel: Callable[[], None] | None = None,
        hotkey: str = "F9",
    ):
        self.on_toggle = on_toggle
        self.on_quit = on_quit
        self.on_cancel = on_cancel or (lambda: None)
        self.state_path = Path(state_path)
        self.modo = (modo or "auto").strip().lower()
        self.nivel_voz = nivel_voz or (lambda: 0.0)
        self.hotkey = hotkey.upper()

        self._state = "idle"
        self._salir = False
        self._hover = False
        self._nivel_suave = 0.0
        self._onda: deque[float] = deque([0.0] * BARRAS_ONDA, maxlen=BARRAS_ONDA)
        self._aviso = ""
        self._aviso_hasta = 0.0

        self.root: tk.Tk | None = None
        #: Ancla = (borde derecho, centro vertical). Al crecer, la ventana se
        #: extiende hacia la izquierda y queda pegada al mismo borde.
        self._ancla = (0, 0)
        self._desde = (0, 0)
        self._origen_ancla = (0, 0)
        self._movido = False
        self._forma = ("", 0, 0)

    # --- API para el resto de la app (se llama desde otros hilos) ---

    def set_state(self, name: str) -> None:
        self._state = name

    def avisar(self, texto: str) -> None:
        """Muestra un mensaje breve, como el 'Transcript cancelled' de Wispr."""
        self._aviso = texto
        self._aviso_hasta = time.monotonic() + AVISO_S

    def stop(self) -> None:
        self._salir = True

    # --- que forma toca ahora ---

    def _forma_actual(self) -> tuple[str, int, int]:
        if time.monotonic() < self._aviso_hasta:
            return ("aviso", self.PILL_W, self.PILL_H)
        if self._state in ("recording", "transcribing"):
            return ("capsula", self.CAP_W, self.CAP_H)
        if self.modo == "siempre" or self._hover:
            return ("pastilla", self.PILL_W, self.PILL_H)
        return ("boton", self.BOTON, self.BOTON)

    # --- geometria ---

    def _clamp_ancla(self, x: int, y: int) -> tuple[int, int]:
        """El ancla se acota con la forma MAS GRANDE, para que nada se salga."""
        alto = max(self.CAP_H, self.PILL_H)
        x = max(self.PILL_W, min(x, self.root.winfo_screenwidth()))
        y = max(alto // 2, min(y, self.root.winfo_screenheight() - alto // 2))
        return x, y

    def _aplicar_geometria(self, ancho: int, alto: int) -> None:
        x = self._ancla[0] - ancho
        y = self._ancla[1] - alto // 2
        self.root.geometry(f"{ancho}x{alto}+{x}+{y}")

    def _ancla_por_defecto(self) -> tuple[int, int]:
        return self.root.winfo_screenwidth() - 12, self.root.winfo_screenheight() // 2

    def _cargar_ancla(self) -> tuple[int, int]:
        try:
            datos = json.loads(self.state_path.read_text(encoding="utf-8"))
            x, y = int(datos["x"]), int(datos["y"])
        except Exception:
            return self._ancla_por_defecto()
        if not (0 <= x <= self.root.winfo_screenwidth() and 0 <= y <= self.root.winfo_screenheight()):
            return self._ancla_por_defecto()
        return self._clamp_ancla(x, y)

    def _guardar_ancla(self) -> None:
        try:
            self.state_path.write_text(
                json.dumps({"x": self._ancla[0], "y": self._ancla[1]}), encoding="utf-8"
            )
        except Exception:
            pass  # que no se pueda guardar la posicion no es motivo para romper

    # --- primitivas de dibujo ---

    def _capsula_redondeada(self, x1, y1, x2, y2, r, **kw) -> None:
        """Rectangulo de esquinas redondeadas: cuatro cuartos de circulo y dos rectangulos."""
        c = self.lienzo
        for cx, cy, ini in ((x1, y1, 90), (x2 - 2 * r, y1, 0), (x1, y2 - 2 * r, 180), (x2 - 2 * r, y2 - 2 * r, 270)):
            c.create_arc(cx, cy, cx + 2 * r, cy + 2 * r, start=ini, extent=90, style="pieslice", **kw)
        c.create_rectangle(x1 + r, y1, x2 - r, y2, **kw)
        c.create_rectangle(x1, y1 + r, x2, y2 - r, **kw)

    def _icono_micro(self, cx, cy, escala=1.0, color=TEXTO) -> None:
        c = self.lienzo
        w, h = 3.2 * escala, 6.0 * escala
        self._capsula_redondeada(cx - w, cy - h, cx + w, cy + h * 0.15, w, fill=color, outline="")
        r = 5.6 * escala
        c.create_arc(cx - r, cy - r * 0.75, cx + r, cy + r * 1.05,
                     start=200, extent=140, style="arc", outline=color, width=max(1, int(1.6 * escala)))
        c.create_line(cx, cy + r * 1.0, cx, cy + r * 1.45, fill=color, width=max(1, int(1.6 * escala)))

    def _icono_x(self, cx, cy, r, color) -> None:
        c = self.lienzo
        c.create_line(cx - r, cy - r, cx + r, cy + r, fill=color, width=2, capstyle="round")
        c.create_line(cx - r, cy + r, cx + r, cy - r, fill=color, width=2, capstyle="round")

    def _icono_check(self, cx, cy, r, color) -> None:
        self.lienzo.create_line(
            cx - r, cy, cx - r * 0.2, cy + r * 0.8, cx + r, cy - r * 0.8,
            fill=color, width=2, capstyle="round", joinstyle="round",
        )

    # --- nivel de voz ---

    def _nivel_normalizado(self) -> float:
        crudo = min(self.nivel_voz() / NIVEL_REFERENCIA, 1.0)
        # Sube rapido para que responda, baja despacio para que no parpadee
        # entre silabas.
        factor = 0.5 if crudo > self._nivel_suave else 0.12
        self._nivel_suave += (crudo - self._nivel_suave) * factor
        return self._nivel_suave

    # --- pintado de cada forma ---

    def _pintar(self, forma: str, ancho: int, alto: int) -> None:
        c = self.lienzo
        c.delete("all")
        if forma == "boton":
            self._pintar_boton(ancho, alto)
        elif forma == "pastilla":
            self._pintar_pastilla(ancho, alto)
        elif forma == "aviso":
            self._pintar_aviso(ancho, alto)
        else:
            self._pintar_capsula(ancho, alto)

    def _pintar_boton(self, w, h) -> None:
        m = 4
        self.lienzo.create_oval(m, m, w - m, h - m, fill=CAPSULA, outline=BORDE)
        self._icono_micro(w / 2, h / 2)

    def _pintar_pastilla(self, w, h) -> None:
        c = self.lienzo
        r = h // 2 - 3
        # Texto a la izquierda, boton del microfono pegado al borde derecho.
        self._capsula_redondeada(3, 3, w - h + 3, h - 3, r, fill=CAPSULA, outline="")
        c.create_text(20, h / 2, text="Dictar", anchor="w", fill=TENUE, font=("Segoe UI", 10))
        c.create_text(66, h / 2, text=self.hotkey, anchor="w", fill=TEXTO, font=("Segoe UI", 10, "bold"))
        cx = w - h / 2
        c.create_oval(cx - r, h / 2 - r, cx + r, h / 2 + r, fill=CAPSULA, outline=BORDE)
        self._icono_micro(cx, h / 2)

    def _pintar_aviso(self, w, h) -> None:
        c = self.lienzo
        self._capsula_redondeada(3, 3, w - 3, h - 3, h // 2 - 3, fill=CAPSULA, outline="")
        c.create_text(w / 2, h / 2, text=self._aviso, fill=TEXTO, font=("Segoe UI", 10))
        # Barra que se consume: indica cuanto queda del aviso.
        restante = max(0.0, (self._aviso_hasta - time.monotonic()) / AVISO_S)
        if restante:
            c.create_line(14, h - 7, 14 + (w - 28) * restante, h - 7, fill=TENUE, width=2)

    def _pintar_capsula(self, w, h) -> None:
        c = self.lienzo
        grabando = self._state == "recording"
        acento = ACENTO_REC if grabando else ACENTO_PROC
        self._capsula_redondeada(3, 3, w - 3, h - 3, (w - 6) // 2, fill=CAPSULA, outline="")

        cx = w / 2
        # Cancelar arriba
        c.create_oval(cx - 11, 12, cx + 11, 34, fill=BORDE, outline="")
        self._icono_x(cx, 23, 5, TEXTO)
        # Aceptar abajo
        c.create_oval(cx - 11, h - 34, cx + 11, h - 12, fill=ACENTO_OK, outline="")
        self._icono_check(cx, h - 23, 5, "#0b3d1a")

        # Onda: una barra por muestra reciente, la mas nueva arriba. Al desplazarse
        # hacia abajo da la sensacion de que la voz "cae" por la capsula.
        y0, y1 = 44.0, h - 44.0
        paso = (y1 - y0) / BARRAS_ONDA
        for i, nivel in enumerate(self._onda):
            y = y0 + paso * (i + 0.5)
            # Minimo visible para que nunca se vea vacia del todo.
            ancho_barra = (w * 0.30) * (0.12 + 0.88 * nivel)
            c.create_line(cx - ancho_barra, y, cx + ancho_barra, y,
                          fill=ONDA if grabando else acento, width=2, capstyle="round")

    # --- raton ---

    def _zona(self, ev) -> str:
        """Que se ha pulsado, segun la forma y el punto."""
        forma, w, h = self._forma
        if forma != "capsula":
            return "cuerpo"
        if ev.y <= 40:
            return "cancelar"
        if ev.y >= h - 40:
            return "aceptar"
        return "cuerpo"

    def _al_entrar(self, _ev=None) -> None:
        self._hover = True

    def _al_salir_raton(self, _ev=None) -> None:
        self._hover = False

    def _al_pulsar(self, ev) -> None:
        self._desde = (ev.x_root, ev.y_root)
        self._origen_ancla = self._ancla
        self._movido = False
        self._zona_pulsada = self._zona(ev)

    def _al_arrastrar(self, ev) -> None:
        dx = ev.x_root - self._desde[0]
        dy = ev.y_root - self._desde[1]
        if abs(dx) > UMBRAL_ARRASTRE_PX or abs(dy) > UMBRAL_ARRASTRE_PX:
            self._movido = True
        self._ancla = self._clamp_ancla(self._origen_ancla[0] + dx, self._origen_ancla[1] + dy)
        self._aplicar_geometria(self._forma[1], self._forma[2])

    def _al_soltar(self, ev) -> None:
        if self._movido:
            self._guardar_ancla()
            return
        zona = self._zona_pulsada
        if zona == "cancelar":
            self.on_cancel()
        else:  # aceptar y cuerpo hacen lo mismo: alternar grabacion
            self.on_toggle()

    def _al_cerrar(self, _ev=None) -> None:
        self._guardar_ancla()
        self.on_quit()
        self._salir = True

    # --- ciclo de la UI ---

    def _tick(self) -> None:
        if self._salir:
            self.root.destroy()
            return

        forma = self._forma_actual()
        if forma != self._forma:
            self._forma = forma
            self._aplicar_geometria(forma[1], forma[2])

        if self._state == "recording":
            self._onda.appendleft(self._nivel_normalizado())
        elif self._onda and any(self._onda):
            self._onda.appendleft(0.0)  # se vacia sola al terminar

        self._pintar(*self._forma)

        # 60 ms mantiene fluida la onda y es tambien lo que permite que un Ctrl+C
        # se procese: el interprete solo atiende senales entre callbacks.
        self.root.after(60, self._tick)

    def _excepcion_en_callback(self, exc, val, tb) -> None:
        """Reemplaza el manejador de errores de tkinter.

        Por defecto, tkinter atrapa CUALQUIER excepcion lanzada dentro de un
        callback y se limita a imprimirla (Tkinter.CallWrapper.__call__). Con un
        Ctrl+C de consola la KeyboardInterrupt cae justo ahi, se traga, y la
        aplicacion sigue viva: es lo que dejaba procesos huerfanos que ni cerrando
        la terminal morian. Aqui se reconoce y se convierte en un cierre ordenado.
        """
        if issubclass(exc, (KeyboardInterrupt, SystemExit)):
            print("\n[exit] Interrupcion recibida, cerrando...")
            self._salir = True
            return
        traceback.print_exception(exc, val, tb)

    def _no_robar_foco(self) -> None:
        """Marca la ventana como WS_EX_NOACTIVATE.

        Sin esto, pulsar el indicador lo pondria en primer plano y el dictado se
        escribiria dentro de nuestra propia ventana en vez de en la aplicacion
        del usuario. Con el estilo puesto, el clic llega igual pero el foco no se
        mueve de donde estaba.
        """
        if sys.platform != "win32":
            return
        try:
            import ctypes

            GWL_EXSTYLE, WS_EX_NOACTIVATE = -20, 0x08000000
            user32 = ctypes.windll.user32
            hwnd = user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
            get_long = getattr(user32, "GetWindowLongPtrW", user32.GetWindowLongW)
            set_long = getattr(user32, "SetWindowLongPtrW", user32.SetWindowLongW)
            set_long(hwnd, GWL_EXSTYLE, get_long(hwnd, GWL_EXSTYLE) | WS_EX_NOACTIVATE)
        except Exception as exc:
            print(f"[ui] Aviso: el indicador podria robar el foco al pulsarlo ({exc}).")

    def build(self) -> None:
        """Construye la ventana sin arrancar el mainloop (separado para poder probarlo)."""
        self.root = tk.Tk()
        self.root.report_callback_exception = self._excepcion_en_callback
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        # Las esquinas de fuera de la capsula se pintan con la clave y Windows
        # las borra: asi la forma redondeada es real y no un rectangulo negro.
        try:
            self.root.attributes("-transparentcolor", CLAVE_TRANSPARENTE)
        except tk.TclError:
            pass  # sin soporte: se vera el rectangulo, pero funciona igual

        self.lienzo = tk.Canvas(self.root, highlightthickness=0, bd=0, bg=CLAVE_TRANSPARENTE)
        self.lienzo.pack(fill="both", expand=True)

        self._ancla = self._cargar_ancla()
        self._forma = self._forma_actual()
        self._aplicar_geometria(self._forma[1], self._forma[2])

        for w in (self.root, self.lienzo):
            w.bind("<Button-1>", self._al_pulsar)
            w.bind("<B1-Motion>", self._al_arrastrar)
            w.bind("<ButtonRelease-1>", self._al_soltar)
            w.bind("<Button-3>", self._al_cerrar)
            w.bind("<Enter>", self._al_entrar)
            w.bind("<Leave>", self._al_salir_raton)

    def run(self) -> None:
        """Bloquea el hilo principal hasta que se cierre el indicador."""
        self.build()
        self.root.update_idletasks()  # la ventana debe existir antes de tocar su estilo
        self._no_robar_foco()

        self.root.after(60, self._tick)
        try:
            self.root.mainloop()
        except KeyboardInterrupt:
            self._guardar_ancla()
