"""Maquina de estados que une hotkey, grabacion, ASR, inyeccion e indicador.

    IDLE --(tecla abajo / clic)--> RECORDING --(tecla arriba / clic)--> TRANSCRIBING --> IDLE
                                        |
                                        +--(> max_seconds)--> corte automatico

Una pulsacion durante TRANSCRIBING se ignora: no se encola, para no acumular
dictados si el ASR se retrasa.

Reparto de hilos cuando el indicador esta activo:
  - hilo principal : mainloop de tkinter (tkinter no admite otra cosa)
  - hilo 'hotkey'  : listener de pynput
  - hilo de audio  : callback de sounddevice
  - hilo por dictado: ASR + inyeccion
"""

from __future__ import annotations

import threading
import time
from enum import Enum, auto
from pathlib import Path

import numpy as np

from .audio import Recorder
from .config import Config
from .feedback import Feedback
from .hotkey import HotkeyListener
from .injector import Injector
from .transcriber import Transcriber


class State(Enum):
    IDLE = auto()
    RECORDING = auto()
    TRANSCRIBING = auto()


class _SinIndicador:
    """Sustituto mudo del overlay, para no sembrar el codigo de 'if self.overlay'.

    Tiene que implementar la interfaz COMPLETA de Overlay: si le falta un metodo,
    desactivar el indicador rompe funciones que no tienen nada que ver con la UI.
    """

    def set_state(self, name: str) -> None:
        pass

    def avisar(self, texto: str) -> None:
        pass

    def stop(self) -> None:
        pass


class App:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.state = State.IDLE
        self._lock = threading.Lock()
        self._record_started = 0.0

        # Estado del dictado en vivo, reiniciado en cada pulsacion.
        self._cutter = None
        self._emitido: list[str] = []
        self._pendiente: list[str] = []  # escrito aun no aceptado por la ventana
        self._fallos_ventana = 0
        self._texto_perdido = False
        self._cancelado = False
        self._hilo_stream: threading.Thread | None = None

        self.feedback = Feedback(cfg.feedback.sounds)
        self.recorder = Recorder(cfg.audio)
        self.injector = Injector(cfg.injection)
        # El listener va ANTES que el modelo: valida la hotkey al instante, en vez
        # de hacer esperar 30 s de carga para luego fallar por una errata.
        self.listener = HotkeyListener(
            cfg.hotkey.key, self._on_press, self._on_release, cfg.hotkey.bloquear_win
        )

        self.overlay = self._crear_overlay()

        # El modelo NO se carga aqui. Tarda entre 8 y 30 segundos, y en segundo
        # plano no hay consola donde avisar: el indicador tiene que aparecer ya,
        # mostrando que esta cargando, o el usuario cree que no paso nada y
        # vuelve a abrir el programa.
        self.transcriber = None
        self._listo = threading.Event()

    def _crear_overlay(self):
        if not self.cfg.overlay.enabled:
            return _SinIndicador()
        try:
            from .overlay import Overlay
        except ImportError as exc:  # instalacion de Python sin tkinter
            print(f"[ui] Indicador desactivado: falta tkinter ({exc}).")
            return _SinIndicador()

        raiz = self.cfg.source_path.parent if self.cfg.source_path else Path.cwd()
        return Overlay(
            on_toggle=self.toggle,
            on_quit=self.listener.stop,
            on_cancel=self.cancelar,
            state_path=raiz / ".vozflow_ui.json",
            modo=self.cfg.overlay.modo,
            hotkey=self.cfg.hotkey.key,
            # La onda sigue al microfono en tiempo real.
            nivel_voz=lambda: self.recorder.nivel,
        )

    def toggle(self) -> None:
        """Clic en el indicador: alterna grabar / parar.

        Reutiliza exactamente el mismo camino que la hotkey, sin estado propio.
        """
        with self._lock:
            estado = self.state
        if estado is State.IDLE:
            self._on_press()
        elif estado is State.RECORDING:
            self._on_release()

    def cancelar(self) -> None:
        """Descarta el dictado en curso y deshace lo que ya se hubiera escrito."""
        with self._lock:
            if self.state is not State.RECORDING:
                return
            self.state = State.TRANSCRIBING
            self._cancelado = True

        self.recorder.stop()  # el audio se tira sin transcribir
        threading.Thread(target=self._deshacer, daemon=True).start()

    def _deshacer(self) -> None:
        try:
            # El hilo de escritura puede estar a medio pegar un trozo.
            if self._hilo_stream is not None:
                self._hilo_stream.join(timeout=10)

            escrito = "".join(self._emitido)
            borradas = self.injector.borrar(len(escrito)) if escrito else 0
            if borradas:
                print(f"[cancel] Dictado cancelado, {borradas} caracteres deshechos.")
                self.overlay.avisar("Dictado cancelado")
            elif escrito:
                print("[cancel] Cancelado, pero lo ya escrito no se pudo deshacer.")
                self.overlay.avisar("Cancelado (sin deshacer)")
            else:
                print("[cancel] Dictado cancelado.")
                self.overlay.avisar("Dictado cancelado")
        except Exception as exc:
            print(f"[cancel] {type(exc).__name__}: {exc}")
        finally:
            if self._cutter is not None:
                self.injector.end_session(restaurar=True)
            self.feedback.error()
            with self._lock:
                self.state = State.IDLE
            self.overlay.set_state("idle")

    def _on_press(self) -> None:
        if not self._listo.is_set():
            print("[rec] Todavia cargando el modelo, espera unos segundos.")
            self.overlay.avisar("Cargando modelo...")
            return
        with self._lock:
            if self.state is not State.IDLE:
                return
            self.state = State.RECORDING

        try:
            self.recorder.start()
        except Exception as exc:
            print(f"[audio] No se pudo abrir el microfono: {type(exc).__name__}: {exc}")
            self.feedback.error()
            self.overlay.set_state("error")
            with self._lock:
                self.state = State.IDLE
            return

        self._record_started = time.perf_counter()
        # Si el modo en vivo no arranca, se degrada al pegado unico. Dejar que la
        # excepcion salga de aqui dejaria la maquina de estados clavada en
        # RECORDING, sin forma de volver a dictar.
        try:
            self._iniciar_streaming()
        except Exception as exc:
            print(f"[stream] No se pudo iniciar la escritura en vivo: {type(exc).__name__}: {exc}")
            print("[stream] Se continua con el pegado unico al soltar.")
            self._cutter = None
        self.feedback.start()
        self.overlay.set_state("recording")
        print("[rec] Grabando...")
        threading.Thread(target=self._watch_limit, daemon=True).start()

    # --- escritura en vivo ---

    def _iniciar_streaming(self) -> None:
        self._cutter = None
        self._emitido = []
        self._pendiente = []
        self._fallos_ventana = 0
        self._texto_perdido = False
        self._cancelado = False
        self._hilo_stream = None
        if not self.cfg.streaming.enabled:
            return

        from .streaming import crear_streamer

        # begin_session fija AHORA la ventana destino, antes de que el usuario
        # pueda cambiarse de aplicacion hablando.
        self.injector.begin_session()
        self._cutter = crear_streamer(self.cfg.streaming, self.cfg.audio.sample_rate)
        self._hilo_stream = threading.Thread(target=self._bucle_stream, daemon=True, name="stream")
        self._hilo_stream.start()

    def _bucle_stream(self) -> None:
        intervalo = self.cfg.streaming.interval_ms / 1000
        while True:
            time.sleep(intervalo)
            with self._lock:
                if self.state is not State.RECORDING:
                    return
            audio = self.recorder.snapshot()
            try:
                texto = self._cutter.nuevo_texto(audio, self.transcriber)
            except Exception as exc:
                print(f"[stream] Fallo transcribiendo: {type(exc).__name__}: {exc}")
                return
            self._emitir(texto)

    def _emitir(self, texto: str) -> None:
        """Intenta escribir en la app lo nuevo mas lo que quedara pendiente.

        Un cambio de foco NUNCA cancela el dictado ni descarta texto. Lo que no
        se puede escribir se acumula en `_pendiente` y se reintenta en cada
        vuelta; si la ventana vuelve, entra todo junto y en orden. Lo que siga
        pendiente al final acaba en el portapapeles (ver _cerrar_en_vivo).

        Que el bucle siguiera vivo importa mas de lo que parece: si se abandonara
        al primer tropiezo, el texto posterior ni siquiera llegaria a generarse.

        El espaciado viene ya en el texto (Whisper entrega cada palabra con su
        espacio inicial); solo hay que quitarlo al principio del dictado.
        """
        if self._cancelado:
            return
        if texto:
            self._pendiente.append(texto)
        if not self._pendiente:
            return

        junto = "".join(self._pendiente)
        if not self._emitido:
            junto = junto.lstrip()
            if not junto:
                self._pendiente.clear()
                return

        if not self.injector.append(junto):
            self._fallos_ventana += 1
            if self._fallos_ventana == 1:
                print("[stream] Otra ventana tiene el foco; el texto espera a que vuelvas.")
            return

        if self._fallos_ventana:
            print("[stream] Ventana recuperada, se escribe lo que estaba en espera.")
        self._fallos_ventana = 0
        self._pendiente.clear()
        self._emitido.append(junto)
        print(f"[stream] +{junto}")

    def _watch_limit(self) -> None:
        """Corta la grabacion al superar audio.max_seconds."""
        while True:
            if self.recorder.limit_reached.wait(timeout=0.1):
                print(f"[rec] Limite de {self.cfg.audio.max_seconds:g} s alcanzado, cortando.")
                self._on_release()
                return
            with self._lock:
                if self.state is not State.RECORDING:
                    return

    def _on_release(self) -> None:
        # Transicion atomica: hace esta funcion segura aunque la llamen a la vez
        # el listener (tecla arriba), el watchdog (limite) y el clic del indicador.
        with self._lock:
            if self.state is not State.RECORDING:
                return
            self.state = State.TRANSCRIBING

        self.overlay.set_state("transcribing")
        # El buffer del microfono va por detras del teclado: parar en seco se
        # come el final de la ultima palabra.
        if self.cfg.audio.cola_ms:
            time.sleep(self.cfg.audio.cola_ms / 1000)
        audio = self.recorder.stop()
        threading.Thread(target=self._process, args=(audio,), daemon=True).start()

    def _process(self, audio: np.ndarray) -> None:
        try:
            duration = len(audio) / self.cfg.audio.sample_rate
            if duration < self.cfg.audio.min_seconds:
                print(f"[rec] Descartado: {duration:.2f} s (minimo {self.cfg.audio.min_seconds:g} s)")
                self.feedback.error()
                self.overlay.set_state("error")
                return

            if self._cutter is not None:
                self._cerrar_en_vivo(audio, duration)
            else:
                self._dictado_de_una_vez(audio, duration)
        except Exception as exc:
            print(f"[error] {type(exc).__name__}: {exc}")
            self.feedback.error()
            self.overlay.set_state("error")
        finally:
            if self._cutter is not None:
                # Si quedo texto sin escribir, el portapapeles lo lleva: restaurarlo
                # a su contenido previo borraria lo unico que queda del dictado.
                self.injector.end_session(restaurar=not self._texto_perdido)
            with self._lock:
                self.state = State.IDLE
            # set_state ignora este 'idle' si hay un destello de error en curso.
            self.overlay.set_state("idle")

    def _cerrar_en_vivo(self, audio: np.ndarray, duration: float) -> None:
        """Escribe la cola que quedo sin transcribir tras el ultimo corte."""
        # El hilo de streaming puede estar transcribiendo aun: esperarlo evita que
        # su trozo y la cola se escriban en orden invertido.
        if self._hilo_stream is not None:
            self._hilo_stream.join(timeout=15)

        t0 = time.perf_counter()
        cola = self._cutter.cola(audio)
        texto_cola = ""
        from .streaming import hay_voz

        # Sin la comprobacion de voz, Whisper alucina muletillas de su corpus
        # ("Gracias por ver el video") sobre la cola de silencio final.
        if len(cola) >= int(0.2 * self.cfg.audio.sample_rate) and hay_voz(
            cola, self.cfg.audio.sample_rate
        ):
            texto_cola = self.transcriber.transcribe(
                cola, contexto=getattr(self._cutter, "contexto", "")
            )
            if texto_cola and (self._emitido or self._pendiente):
                texto_cola = " " + texto_cola
        asr_ms = (time.perf_counter() - t0) * 1000

        t1 = time.perf_counter()
        # Un ultimo intento: si la ventana volvio, entra todo lo que quedaba.
        self._emitir(texto_cola)
        escritura_ms = (time.perf_counter() - t1) * 1000

        escrito = "".join(self._emitido).strip()
        # Todo lo que el usuario dijo, se haya podido escribir o no.
        completo = ("".join(self._emitido) + "".join(self._pendiente)).strip()
        if not completo:
            print("[asr] Sin texto (silencio o ruido). No se escribio nada.")
            self.feedback.error()
            self.overlay.set_state("error")
            return

        # Regla del proyecto: el texto dictado nunca se pierde en silencio. Si algo
        # no llego a la aplicacion, queda en el portapapeles para pegarlo a mano.
        self._texto_perdido = bool(self._pendiente)
        if self._texto_perdido:
            print(f"[ok] {escrito}" if escrito else "[ok] (nada llego a la aplicacion)")
            print(f"[stream] No se pudo escribir: {''.join(self._pendiente).strip()}")
            if self.injector.dejar_en_portapapeles(completo):
                print("[stream] El texto COMPLETO queda en el portapapeles: pegalo con Ctrl+V.")
            self.feedback.error()
            self.overlay.set_state("error")
            return

        self.feedback.done()
        print(f"[ok] {escrito}")
        print(
            f"[lat] audio {duration:.1f} s | cola {asr_ms:.0f} ms | "
            f"escritura {escritura_ms:.0f} ms | {len(self._emitido)} trozo(s)"
        )

    def _dictado_de_una_vez(self, audio: np.ndarray, duration: float) -> None:
        t0 = time.perf_counter()
        text = self.transcriber.transcribe(audio)
        asr_ms = (time.perf_counter() - t0) * 1000

        if not text:
            print("[asr] Sin texto (silencio o ruido). No se inyecta nada.")
            self.feedback.error()
            self.overlay.set_state("error")
            return

        t1 = time.perf_counter()
        self.injector.inject(text)
        inject_ms = (time.perf_counter() - t1) * 1000

        self.feedback.done()
        print(f"[ok] {text}")
        print(
            f"[lat] audio {duration:.1f} s | asr {asr_ms:.0f} ms | "
            f"inyeccion {inject_ms:.0f} ms | total {asr_ms + inject_ms:.0f} ms"
        )

    def _cargar_modelo(self) -> None:
        """Carga el modelo sin bloquear la interfaz."""
        try:
            self.transcriber = Transcriber(self.cfg.transcription)
            self._listo.set()
            self.overlay.set_state("idle")
            self.overlay.avisar("VozFlow listo")
            print(f"  Listo. Manten [{self.cfg.hotkey.key}] pulsado y habla.")
        except Exception as exc:
            print(f"[error] No se pudo cargar el modelo: {type(exc).__name__}: {exc}")
            self.overlay.set_state("error")
            self.overlay.avisar("Error al cargar")

    def run(self) -> None:
        cfg = self.cfg
        con_indicador = not isinstance(self.overlay, _SinIndicador)

        print()
        print("  " + "=" * 56)
        print(f"  VozFlow arrancando. Modelo: {cfg.transcription.model}")
        print(f"  Idioma: {cfg.transcription.language or 'auto'}")
        print("  Cargando el modelo... el indicador avisara cuando este listo.")
        if con_indicador:
            print("  Indicador: clic = grabar/parar | arrastrar = mover | clic dcho = salir")
        print("  Ctrl+C aqui para salir.")
        print("  " + "=" * 56)
        print()

        self.overlay.set_state("cargando")
        threading.Thread(target=self._cargar_modelo, daemon=True, name="modelo").start()

        try:
            if con_indicador:
                # tkinter exige el hilo principal, asi que el listener se muda.
                self._instalar_sigint()
                threading.Thread(target=self.listener.run, daemon=True, name="hotkey").start()
                self.overlay.run()
            else:
                self.listener.run()
        except KeyboardInterrupt:
            pass
        finally:
            self._cerrar()

    def _instalar_sigint(self) -> None:
        """Convierte Ctrl+C en una peticion de cierre ordenada.

        tkinter atrapa las excepciones lanzadas dentro de sus callbacks y las
        reporta en vez de propagarlas, asi que un KeyboardInterrupt NUNCA sale de
        mainloop(): sin esto, Ctrl+C no cierra la aplicacion y queda un proceso
        huerfano que ni siquiera muere al cerrar la terminal.
        """
        import signal

        def _manejar(signum, frame):
            print("\n[exit] Ctrl+C recibido, cerrando...")
            self.overlay.stop()  # lo recoge _tick en <= 80 ms

        # SIGBREAK (Ctrl+Pausa) queda como salida de emergencia garantizada.
        for sig in (signal.SIGINT, getattr(signal, "SIGBREAK", None)):
            if sig is None:
                continue
            try:
                signal.signal(sig, _manejar)
            except (ValueError, OSError):
                pass  # solo se puede instalar desde el hilo principal

    def _cerrar(self) -> None:
        self.listener.stop()
        self.overlay.stop()
        # Un stream de audio abierto puede dejar hilos de PortAudio vivos al salir.
        if self.recorder.is_recording:
            try:
                self.recorder.stop()
            except Exception:
                pass
        print("[exit] Saliendo.")
