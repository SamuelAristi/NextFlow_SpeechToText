"""Entrypoint de VozFlow.

    python -m vozflow                    # bucle de dictado
    python -m vozflow --check            # diagnostico de arranque
    python -m vozflow --file audio.wav   # transcribe un archivo, sin hotkeys
    python -m vozflow --list-devices     # microfonos disponibles
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

PROYECTO = Path(__file__).resolve().parents[2]

from .config import load_config


def _list_devices() -> int:
    from .audio import list_input_devices

    devices = list_input_devices()
    if not devices:
        print("No se detectaron dispositivos de entrada.")
        return 1
    print("Dispositivos de entrada disponibles:")
    for idx, name, sr in devices:
        print(f"  [{idx:2d}] {name}  ({sr:.0f} Hz)")
    print("\nPon parte del nombre en config.toml -> [audio] device")
    return 0


def _check(cfg) -> int:
    import numpy as np

    from .cuda_setup import register_cuda_dlls

    problems: list[str] = []
    print("=" * 62)
    print("  VozFlow --check")
    print("=" * 62)

    print("\n[1/5] Configuracion")
    print(f"  origen : {cfg.source_path or '(valores por defecto)'}")
    print(f"  idioma : {cfg.transcription.language or 'auto'}")

    from .hotkey import parse_combo

    try:
        n_teclas = len(parse_combo(cfg.hotkey.key))
        tipo = "combinacion" if n_teclas > 1 else "tecla suelta"
        print(f"  hotkey : {cfg.hotkey.key}  ({tipo}, {n_teclas} tecla/s)")
    except ValueError as exc:
        print(f"  hotkey : ERROR -> {exc}")
        problems.append("La hotkey de config.toml no es valida")

    print("\n[2/5] CUDA")
    registered = register_cuda_dlls()
    print(f"  directorios de DLLs NVIDIA registrados : {len(registered)}")
    import ctranslate2

    n_gpu = ctranslate2.get_cuda_device_count()
    print(f"  GPUs CUDA visibles                     : {n_gpu}")
    if n_gpu:
        tipos = sorted(ctranslate2.get_supported_compute_types("cuda"))
        print(f"  compute types soportados en GPU        : {tipos}")
        if cfg.transcription.compute_type not in tipos:
            problems.append(
                f"compute_type '{cfg.transcription.compute_type}' no soportado por esta GPU"
            )
    else:
        problems.append("No se detecto GPU CUDA: se usara CPU (mas lento)")

    print("\n[3/5] Microfono")
    from .audio import list_input_devices, resolve_device

    devices = list_input_devices()
    if not devices:
        problems.append("No hay dispositivos de entrada de audio")
        print("  ERROR: ninguno detectado")
    else:
        idx = resolve_device(cfg.audio.device)
        elegido = next((d for d in devices if d[0] == idx), None) if idx is not None else None
        print(f"  dispositivos de entrada : {len(devices)}")
        nombre = elegido[1] if elegido else "(por defecto del sistema)"
        print(f"  seleccionado            : {nombre}")

    print("\n[4/5] Modelo ASR")
    from .transcriber import Transcriber

    try:
        tr = Transcriber(cfg.transcription)
    except Exception as exc:
        print(f"  ERROR al cargar el modelo: {type(exc).__name__}: {exc}")
        return 1
    print(f"  carga : {tr.load_seconds:.1f} s")

    # Pasada real del decoder sobre ruido, con VAD desactivado: si cuDNN o cuBLAS
    # estuvieran mal enlazados, es aqui donde revienta.
    rng = np.random.default_rng(0)
    noise = (rng.standard_normal(3 * cfg.audio.sample_rate) * 0.01).astype(np.float32)
    t0 = time.perf_counter()
    try:
        tr.transcribe(noise, vad_filter=False)
    except Exception as exc:
        print(f"  ERROR en la inferencia: {type(exc).__name__}: {exc}")
        return 1
    print(f"  inferencia de humo (3 s de ruido) : {(time.perf_counter() - t0) * 1000:.0f} ms")
    if tr.device != cfg.transcription.device:
        problems.append(f"El modelo cayo a '{tr.device}' en vez de '{cfg.transcription.device}'")

    print("\n[5/5] Portapapeles")
    import pyperclip

    try:
        original = pyperclip.paste()
        pyperclip.copy("vozflow-check")
        ok = pyperclip.paste() == "vozflow-check"
        pyperclip.copy(original)
        print(f"  lectura/escritura/restauracion : {'OK' if ok else 'FALLO'}")
        if not ok:
            problems.append("El portapapeles no devuelve lo que se escribe")
    except Exception as exc:
        print(f"  ERROR: {type(exc).__name__}: {exc}")
        problems.append("Portapapeles inaccesible")

    print("\n" + "=" * 62)
    if problems:
        print("  Diagnostico con avisos:")
        for p in problems:
            print(f"    - {p}")
    else:
        print("  Todo correcto. Lanza 'python -m vozflow' y dicta.")
    print("=" * 62)
    return 0


def _keytest(cfg) -> int:
    """Muestra que tecla ve pynput en cada pulsacion.

    Es la forma de saber si la hotkey configurada llega o no: si al pulsarla no
    aparece nada aqui, el problema esta en la captura de teclado, no en el ASR.
    """
    from pynput import keyboard

    from .hotkey import HotkeyListener

    print("=" * 62)
    print("  Prueba de teclado")
    print("=" * 62)
    print(f"\n  Hotkey configurada : {cfg.hotkey.key}")
    print("  Pulsa teclas y mira que nombre aparece.")
    print("  Cuando la combinacion completa se detecte, veras COMBO ACTIVADA.")
    print("  Pulsa ESC para salir.\n")

    def nombre(key) -> str:
        return getattr(key, "name", None) or getattr(key, "char", None) or str(key)

    detector = HotkeyListener(
        cfg.hotkey.key,
        lambda: print("  >>> COMBO ACTIVADA (aqui empezaria a grabar)"),
        lambda: print("  <<< COMBO SOLTADA (aqui pararia y transcribiria)"),
    )

    # Windows repite on_press decenas de veces mientras la tecla sigue abajo.
    # Sin filtrarlo, la pantalla se llena de ruido y no se lee nada.
    abajo: set = set()

    def on_press(key):
        # El nombre se imprime ANTES de pasar el evento al detector, o el mensaje
        # de COMBO ACTIVADA aparece encima de la tecla que lo provoco.
        if key not in abajo:
            abajo.add(key)
            print(f"  abajo  : {nombre(key)}")
        detector._handle_press(key)
        if key == keyboard.Key.esc:
            return False

    def on_release(key):
        abajo.discard(key)
        print(f"  arriba : {nombre(key)}")
        detector._handle_release(key)

    with keyboard.Listener(on_press=on_press, on_release=on_release) as listener:
        listener.join()

    print("\n  Fin de la prueba.")
    return 0


def _stream_test(cfg, path: str) -> int:
    """Simula un dictado en vivo sobre un archivo, sin tocar teclado ni portapapeles.

    Es el equivalente de --keytest para la escritura en vivo: si aqui las palabras
    salen bien, el streaming funciona y el problema esta en la inyeccion.
    """
    import numpy as np
    from faster_whisper.audio import decode_audio

    from .streaming import crear_streamer
    from .transcriber import Transcriber

    p = Path(path)
    if not p.exists():
        print(f"No existe el archivo: {p}")
        return 1

    sr = cfg.audio.sample_rate
    audio = np.asarray(decode_audio(str(p), sampling_rate=sr), dtype=np.float32)
    print("=" * 62)
    print("  VozFlow --stream-test")
    print("=" * 62)
    print(f"\n  archivo : {p.name}  ({len(audio) / sr:.1f} s)")
    print(f"  modo    : {cfg.streaming.mode}")
    print("  Nada de esto se escribe en ninguna aplicacion.\n")

    tr = Transcriber(cfg.transcription)
    streamer = crear_streamer(cfg.streaming, sr)

    paso = max(1, int(cfg.streaming.interval_ms / 1000 * sr))
    emitido: list[str] = []
    for fin in range(paso, len(audio) + paso, paso):
        ahora = min(fin, len(audio))
        texto = streamer.nuevo_texto(audio[:ahora], tr)
        if texto:
            emitido.append(texto)
            print(f"  t={ahora / sr:5.1f} s  +{texto}")

    cola = streamer.cola(audio)
    if len(cola) >= int(0.2 * sr):
        from .streaming import hay_voz

        if hay_voz(cola):
            texto = tr.transcribe(cola)
            if texto:
                emitido.append((" " if emitido else "") + texto)
                print(f"  al soltar  +{texto}")

    completo = "".join(emitido).strip()
    print(f"\n  trozos escritos : {len(emitido)}")
    print(f"  texto final     : {completo or '(vacio)'}")
    print("\n" + "=" * 62)
    if len(emitido) <= 1:
        print("  Aviso: no hubo escritura progresiva, todo salio al final.")
    else:
        print("  La escritura en vivo funciona.")
    print("=" * 62)
    return 0


def _transcribe_file(cfg, path: str) -> int:
    p = Path(path)
    if not p.exists():
        print(f"No existe el archivo: {p}")
        return 1

    from .transcriber import Transcriber

    tr = Transcriber(cfg.transcription)
    t0 = time.perf_counter()
    text = tr.transcribe(str(p))
    ms = (time.perf_counter() - t0) * 1000
    print(f"\n--- transcripcion ({ms:.0f} ms) ---")
    print(text if text else "(sin texto)")
    return 0


def _unica_instancia():
    """Impide que VozFlow corra dos veces a la vez.

    Sin consola no hay forma de notar que ya estaba abierto, y dos instancias se
    pelearian por la misma tecla y escribirian el dictado por duplicado. El
    cerrojo es un archivo abierto en exclusiva: si otra instancia lo tiene
    cogido, esta se retira.
    """
    import msvcrt

    ruta = PROYECTO / ".vozflow.lock"
    try:
        fh = open(ruta, "w")
        msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        return fh
    except OSError:
        return None
    except Exception:
        return fh  # ante la duda, dejar arrancar


def _preparar_salida() -> None:
    """Deja la salida usable tanto con consola como sin ella.

    Con pythonw.exe (el modo en segundo plano) `sys.stdout` es None: cualquier
    escritura directa reventaria, y todos los mensajes del programa se
    perderian, incluidos los errores. Se redirigen a un archivo de registro para
    que siga habiendo un sitio donde mirar cuando algo falla.
    """
    if sys.stdout is None or sys.stderr is None:
        registro = PROYECTO / "vozflow.log"
        # En modo anadir, no en escritura: si alguien abre VozFlow por segunda
        # vez, el modo "w" borraria el registro de la instancia que SI esta
        # corriendo, que es justo la que interesa cuando algo va mal.
        try:
            if registro.exists() and registro.stat().st_size > 1_000_000:
                registro.unlink()  # no dejar que crezca sin limite
            fh = open(registro, "a", encoding="utf-8", buffering=1)
        except Exception:
            fh = open(os.devnull, "w", encoding="utf-8")
        sys.stdout = sys.stderr = fh
        print(f"\n{'=' * 60}\n[log] VozFlow arranca {time.strftime('%Y-%m-%d %H:%M:%S')}")
        return

    # La consola de Windows usa cp1252 por defecto; evita UnicodeEncodeError.
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def main(argv: list[str] | None = None) -> int:
    _preparar_salida()

    parser = argparse.ArgumentParser(prog="vozflow", description="Dictado por voz 100% local.")
    parser.add_argument("--config", metavar="RUTA", help="config.toml alternativo")
    parser.add_argument("--check", action="store_true", help="diagnostico de arranque y salir")
    parser.add_argument("--file", metavar="AUDIO", help="transcribir un archivo y salir")
    parser.add_argument("--list-devices", action="store_true", help="listar microfonos y salir")
    parser.add_argument(
        "--keytest", action="store_true", help="ver que teclas detecta el sistema y salir"
    )
    parser.add_argument(
        "--stream-test", metavar="AUDIO", help="simular el dictado en vivo sobre un archivo"
    )
    args = parser.parse_args(argv)

    try:
        if args.list_devices:
            return _list_devices()

        cfg = load_config(args.config)

        if args.keytest:
            return _keytest(cfg)
        if args.stream_test:
            return _stream_test(cfg, args.stream_test)
        if args.check:
            return _check(cfg)
        if args.file:
            return _transcribe_file(cfg, args.file)

        from .app import App

        cerrojo = _unica_instancia()
        if cerrojo is None:
            print("[exit] VozFlow ya esta corriendo. Mira el indicador en el borde.")
            return 0
        try:
            App(cfg).run()
        finally:
            cerrojo.close()
        return 0
    except KeyboardInterrupt:
        # Un Ctrl+C durante la carga del modelo es lo mas comun: son ~8 s de
        # espera que parecen un cuelgue. Mejor un mensaje claro que un traceback.
        print("\n[exit] Cancelado por el usuario (Ctrl+C). No se llego a arrancar.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
