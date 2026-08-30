"""Inyeccion de texto en la aplicacion activa: portapapeles + Ctrl+V.

Por que portapapeles y no SendInput caracter a caracter: SendInput es lento
(decenas de ms por caracter) y rompe tildes y enes, lo que lo hace inviable para
dictado en espanol. El portapapeles es instantaneo y respeta Unicode.

Escribir en vivo obliga a pegar varias veces por dictado, asi que el guardado y
restaurado del portapapeles se hace UNA vez por sesion (begin/end) en lugar de
en cada trozo.

Limitacion asumida en v0.1: el backup solo cubre texto plano, no imagenes ni
formato enriquecido.
"""

from __future__ import annotations

import ctypes
import os
import sys
import time

import pyperclip
from pynput.keyboard import Controller, Key

from .config import InjectionConfig

# La tecla Windows NO esta en la lista, a proposito. Soltarla no ayuda a pegar, y
# enviar un keyup suyo suelto es justo lo que el shell vigila para abrir el menu
# Inicio: hacerlo en cada pegado convertia el dictado en vivo en un caos.
# Cada modificador se empareja con su codigo virtual para poder consultar si el
# usuario lo tiene pulsado de verdad antes de soltarlo.
_MODIFIERS = (
    (Key.ctrl_l, 0xA2),
    (Key.ctrl_r, 0xA3),
    (Key.alt_l, 0xA4),
    (Key.alt_r, 0xA5),
    (Key.shift_l, 0xA0),
    (Key.shift_r, 0xA1),
)


#: Tope de seguridad para deshacer. Un dictado normal no llega ni de lejos, y
#: acota el dano si algun dia se calculara mal la longitud escrita.
MAX_BORRADO = 2000


def _pulsada_fisicamente(vk: int) -> bool:
    """True si el usuario tiene esa tecla hundida ahora mismo."""
    if sys.platform != "win32":
        return False
    try:
        # El bit alto de GetAsyncKeyState indica que la tecla esta abajo.
        return bool(ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000)
    except Exception:
        return False


def ventana_activa() -> int:
    """Handle de la ventana en primer plano, o 0 si es nuestra o no se sabe.

    Devolver 0 para nuestras propias ventanas es deliberado: el indicador
    flotante no sirve como referencia de "donde estaba escribiendo el usuario".
    """
    if sys.platform != "win32":
        return 0
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return 0
        pid = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return 0 if pid.value == os.getpid() else int(hwnd)
    except Exception:
        return 0


class Injector:
    def __init__(self, cfg: InjectionConfig):
        self.cfg = cfg
        self._kb = Controller()
        self._clip_previo: str | None = None
        self._hwnd = 0

    def _release_modifiers(self) -> None:
        """Suelta modificadores residuales antes de pegar.

        Si quedara un Alt o un Shift colgado, el Ctrl+V se convertiria en un atajo
        arbitrario de la aplicacion destino en vez de un pegado.

        Lo que NO se hace, y es la parte importante: no se suelta un modificador
        que el usuario tiene fisicamente hundido. Enviar un keyup por una tecla
        que sigue abajo desincroniza el estado que ve Windows del teclado real, y
        con la autorrepeticion del hardware acaba dejando la tecla trabada. A
        partir de ahi cada pulsacion del usuario se convierte en un atajo.
        """
        for key, vk in _MODIFIERS:
            if _pulsada_fisicamente(vk):
                continue
            try:
                self._kb.release(key)
            except Exception:
                pass

    def _pegar(self, text: str) -> None:
        pyperclip.copy(text)
        self._release_modifiers()
        time.sleep(0.02)  # margen para que el portapapeles quede consolidado
        with self._kb.pressed(Key.ctrl):
            self._kb.press("v")
            self._kb.release("v")
        # La app destino lee el portapapeles de forma asincrona: tocarlo
        # demasiado pronto haria que pegue el contenido antiguo.
        time.sleep(self.cfg.paste_delay_ms / 1000)

    # --- sesion de escritura (dictado en vivo) ---

    def begin_session(self) -> None:
        """Guarda el portapapeles y fija la ventana destino del dictado."""
        self._clip_previo = None
        if self.cfg.restore_clipboard:
            try:
                self._clip_previo = pyperclip.paste()
            except Exception:
                self._clip_previo = None
        self._hwnd = ventana_activa()

    def append(self, text: str) -> bool:
        """Escribe un trozo. Devuelve False si la ventana destino ha cambiado.

        Es la salvaguarda del modo en vivo: sin ella, cambiar de ventana a mitad
        del dictado desparramaria el resto del texto en la aplicacion equivocada.
        """
        if self._hwnd and ventana_activa() != self._hwnd:
            return False
        self._pegar(text)
        return True

    def dejar_en_portapapeles(self, texto: str) -> bool:
        """Deja el texto listo para pegar a mano. Ultimo recurso: nunca perderlo."""
        try:
            pyperclip.copy(texto)
            return True
        except Exception as exc:
            print(f"[error] Tampoco se pudo copiar al portapapeles: {exc}")
            return False

    def borrar(self, n: int) -> int:
        """Manda `n` retrocesos para deshacer lo escrito. Devuelve cuantos mando.

        Solo actua si la ventana destino sigue siendo la misma. Borrar a ciegas
        en otra aplicacion destruiria texto del usuario, y eso es mucho peor que
        dejar sin deshacer un dictado cancelado.
        """
        if n <= 0:
            return 0
        if self._hwnd and ventana_activa() != self._hwnd:
            print("[undo] La ventana ya no es la misma: no se borra nada por seguridad.")
            return 0

        n = min(n, MAX_BORRADO)
        self._release_modifiers()
        time.sleep(0.02)
        for _ in range(n):
            self._kb.press(Key.backspace)
            self._kb.release(Key.backspace)
        return n

    def end_session(self, restaurar: bool = True) -> None:
        """Cierra la sesion de escritura.

        `restaurar=False` cuando el dictado no se pudo escribir entero: en ese
        caso el portapapeles lleva el texto del usuario y devolverlo a su
        contenido previo seria borrar lo unico que queda de lo que dijo.

        Antes de restaurar se espera `restore_delay_ms`. Es lo que evita perder
        el final del dictado: los trozos intermedios tienen hasta el siguiente
        ciclo para que la aplicacion lea el portapapeles, pero al ultimo solo le
        quedaban los 80 ms de paste_delay_ms. Si la aplicacion tarda mas en
        leerlo (los terminales suelen tardar), se le restauraba el contenido
        antiguo antes de que llegara a pegar lo dictado.
        """
        if restaurar and self._clip_previo is not None:
            time.sleep(self.cfg.restore_delay_ms / 1000)
            try:
                pyperclip.copy(self._clip_previo)
            except Exception:
                pass
        self._clip_previo = None
        self._hwnd = 0

    # --- pegado de una sola vez (modo sin streaming) ---

    def inject(self, text: str) -> None:
        self.begin_session()
        try:
            self._pegar(text)
        finally:
            self.end_session()

    @property
    def ventana_destino(self) -> int:
        return self._hwnd
