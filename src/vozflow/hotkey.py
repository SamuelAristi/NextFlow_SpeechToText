"""Listener de hotkey global en modo push-to-talk.

Acepta teclas sueltas ("ctrl_r", "f9") y combinaciones ("ctrl+win", "ctrl+alt").
En una combinacion la grabacion empieza cuando TODAS las teclas estan pulsadas, y
termina en cuanto se suelta CUALQUIERA de ellas.

Bloqueo de la tecla Windows
---------------------------
Con la escritura en vivo, el Ctrl+V se envia MIENTRAS el usuario sigue con la
combinacion hundida. Si la combinacion incluye la tecla Windows, ese Ctrl+V se
convierte en Ctrl+Win+V, que abre el historial del portapapeles de Windows y
arruina el dictado. Soltar el modificador por software no sirve: la tecla fisica
lo vuelve a poner en cuanto se repite.

La solucion es no dejar que Windows llegue a ver esa tecla: se suprime a nivel de
hook mientras la combinacion esta activa. Dos cuidados imprescindibles:

- Los eventos que inyectamos nosotros (nuestro propio Ctrl+V) llevan la marca
  LLKHF_INJECTED y no se tocan jamas, o nos bloqueariamos a nosotros mismos.
- La supresion es simetrica: si se suprime el keydown hay que suprimir tambien su
  keyup, o Windows se queda creyendo que la tecla sigue hundida para siempre.

Los callbacks se ejecutan en el hilo del listener de pynput y deben retornar de
inmediato: cualquier trabajo pesado (ASR) va en un hilo aparte, o se pierden
pulsaciones.
"""

from __future__ import annotations

import threading
from typing import Callable

from pynput import keyboard
from pynput.keyboard import Key

# Un token de config.toml puede corresponder a varias teclas fisicas: "ctrl" vale
# tanto para el izquierdo como para el derecho. Windows reporta siempre la
# variante concreta (ctrl_l / ctrl_r), nunca la generica.
_GROUPS: dict[str, frozenset] = {
    "ctrl": frozenset({Key.ctrl, Key.ctrl_l, Key.ctrl_r}),
    "ctrl_l": frozenset({Key.ctrl_l}),
    "ctrl_r": frozenset({Key.ctrl_r}),
    "alt": frozenset({Key.alt, Key.alt_l, Key.alt_r, Key.alt_gr}),
    "alt_l": frozenset({Key.alt_l}),
    "alt_r": frozenset({Key.alt_r, Key.alt_gr}),
    "alt_gr": frozenset({Key.alt_gr}),
    "shift": frozenset({Key.shift, Key.shift_l, Key.shift_r}),
    "shift_l": frozenset({Key.shift_l}),
    "shift_r": frozenset({Key.shift_r}),
    "win": frozenset({Key.cmd, Key.cmd_l, Key.cmd_r}),
    "cmd": frozenset({Key.cmd, Key.cmd_l, Key.cmd_r}),
    "scroll_lock": frozenset({Key.scroll_lock}),
    "pause": frozenset({Key.pause}),
    "caps_lock": frozenset({Key.caps_lock}),
    "insert": frozenset({Key.insert}),
    "menu": frozenset({Key.menu}),
}
for _n in range(1, 13):
    _GROUPS[f"f{_n}"] = frozenset({getattr(Key, f"f{_n}")})

_TOKENS_WIN = {"win", "cmd"}

# Codigos virtuales de las teclas Windows y mensajes del hook de bajo nivel.
_VK_A_KEY = {0x5B: Key.cmd_l, 0x5C: Key.cmd_r}
_WM_KEYDOWN, _WM_SYSKEYDOWN = 0x0100, 0x0104
_LLKHF_INJECTED = 0x10


def parse_combo(spec: str) -> list[frozenset]:
    """'ctrl+win' -> [grupo_ctrl, grupo_win]. Una sola tecla da una lista de uno."""
    tokens = tokens_de(spec)
    combo = []
    for token in tokens:
        grupo = _GROUPS.get(token)
        if grupo is None:
            opciones = ", ".join(sorted(_GROUPS))
            raise ValueError(f"Tecla '{token}' no soportada. Opciones: {opciones}")
        combo.append(grupo)
    return combo


def tokens_de(spec: str) -> list[str]:
    tokens = [t.strip().lower() for t in spec.split("+") if t.strip()]
    if not tokens:
        raise ValueError("La hotkey esta vacia en config.toml -> [hotkey] key")
    return tokens


class HotkeyListener:
    def __init__(
        self,
        spec: str,
        on_press: Callable[[], None],
        on_release: Callable[[], None],
        bloquear_win: bool = True,
    ):
        self.spec = spec
        self.tokens = tokens_de(spec)
        self.combo = parse_combo(spec)
        self._on_press = on_press
        self._on_release = on_release
        self._pressed: set = set()
        self._active = False
        self._listener: keyboard.Listener | None = None

        # Solo tiene sentido bloquear la tecla Windows si forma parte del atajo.
        self.bloquea_win = bool(bloquear_win and _TOKENS_WIN & set(self.tokens))
        self._vk_bloqueados = set(_VK_A_KEY) if self.bloquea_win else set()
        self._suprimidas: set[int] = set()
        # Grupos del atajo que NO son la tecla Windows, para saber si al pulsar
        # Windows el resto de la combinacion ya estaba abajo.
        self._grupos_resto = [
            g for tok, g in zip(self.tokens, self.combo) if tok not in _TOKENS_WIN
        ]

    def _satisfecha(self) -> bool:
        """True si hay al menos una tecla pulsada de cada grupo de la combinacion."""
        return all(self._pressed & grupo for grupo in self.combo)

    def _resto_pulsado(self) -> bool:
        return all(self._pressed & grupo for grupo in self._grupos_resto)

    def _handle_press(self, key, en_hook: bool = False) -> None:
        self._pressed.add(key)
        # Windows repite on_press mientras la tecla sigue abajo; _active lo filtra.
        if self._active or not self._satisfecha():
            return
        self._active = True
        self._lanzar(self._on_press)

    def _handle_release(self, key, en_hook: bool = False) -> None:
        self._pressed.discard(key)
        if self._active and not self._satisfecha():
            self._active = False
            self._lanzar(self._on_release)

    @staticmethod
    def _lanzar(callback: Callable[[], None]) -> None:
        """Ejecuta el callback SIEMPRE en un hilo aparte.

        Nunca en el hilo del teclado. Windows desengancha un hook de bajo nivel
        que tarde mas de ~300 ms, y abrir el microfono puede pasarse de largo;
        ejecutarlo en linea tambien atasca el procesamiento de pulsaciones de
        pynput, que es lo que se percibe como "el teclado deja de responder"
        justo al empezar a hablar.
        """
        threading.Thread(target=callback, daemon=True).start()

    def _filtro_win32(self, msg, data) -> bool:
        if not self._vk_bloqueados:
            return True
        # Nuestro propio Ctrl+V: nunca tocarlo, nos bloquearia a nosotros mismos.
        if data.flags & _LLKHF_INJECTED:
            return True
        vk = data.vkCode
        if vk not in self._vk_bloqueados:
            return True

        if msg in (_WM_KEYDOWN, _WM_SYSKEYDOWN):
            if self._active or self._resto_pulsado():
                self._suprimidas.add(vk)
                # El evento suprimido no llega a on_press, asi que la maquina de
                # estados hay que alimentarla desde aqui.
                self._handle_press(_VK_A_KEY[vk], en_hook=True)
                self._listener.suppress_event()
        elif vk in self._suprimidas:
            self._suprimidas.discard(vk)
            self._handle_release(_VK_A_KEY[vk], en_hook=True)
            self._listener.suppress_event()
        return True

    def run(self) -> None:
        """Bloquea el hilo actual hasta stop()."""
        listener = keyboard.Listener(
            on_press=self._handle_press,
            on_release=self._handle_release,
            win32_event_filter=self._filtro_win32,
        )
        # Antes del arranque: el hook puede disparar el filtro de inmediato.
        self._listener = listener
        with listener:
            listener.join()

    def stop(self) -> None:
        if self._listener is not None:
            self._listener.stop()
