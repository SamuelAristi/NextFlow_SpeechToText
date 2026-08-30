# VozFlow

Dictado por voz **100% local** para Windows: mantienes una tecla, hablas, y el texto
transcrito se inserta donde este el cursor, en cualquier aplicacion.

Alternativa a Wispr Flow. El diferenciador es deliberado: **el audio nunca sale de la
maquina**. Wispr es cloud-only, sube el audio a terceros y su app Electron consume
~800 MB de RAM. El analisis completo del competidor esta en `docs/research-wispr.md`
(documento de referencia de producto, no de implementacion).

## Estado

**v0.1 (MVP)** — bucle cerrado hotkey -> voz -> texto en el cursor. Sin UI, sin nube,
sin capa LLM, sin instalador.

## Comandos

Todo se ejecuta con el Python del venv y `src` en el PYTHONPATH:

```powershell
.\run.ps1                 # bucle de dictado (equivale a python -m vozflow)
.\run.ps1 --check         # diagnostico de arranque: CUDA, micro, modelo, portapapeles
.\run.ps1 --keytest       # que teclas ve pynput; no carga el modelo, arranca al instante
.\run.ps1 --file a.wav    # transcribe un archivo, sin hotkeys ni portapapeles
.\run.ps1 --list-devices  # microfonos disponibles con sus indices
```

Para depurar "pulso la hotkey y no pasa nada", el orden es `--keytest` (¿llega la tecla?)
y luego `--file` (¿transcribe?). Eso aisla el fallo a teclado, ASR o insercion.

Equivalente manual:

```powershell
$env:PYTHONPATH="src"; .\.venv\Scripts\python.exe -m vozflow --check
```

Instalacion desde cero:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Arquitectura

```
src/vozflow/
  __main__.py    entrypoint + modos de diagnostico (--check, --file, --list-devices)
  app.py         maquina de estados; es el unico modulo que conoce a los demas
  config.py      carga config.toml en dataclasses (tomllib, stdlib en 3.11)
  cuda_setup.py  registra las DLLs de NVIDIA; debe correr ANTES de importar faster_whisper
  audio.py       captura de microfono en memoria (sounddevice)
  transcriber.py faster-whisper; el modelo se carga una vez y queda caliente
  injector.py    portapapeles + Ctrl+V con backup/restore
  hotkey.py      listener global push-to-talk (pynput); teclas sueltas y combinaciones
  feedback.py    beeps de estado (winsound, en hilo daemon)
  overlay.py     indicador anclado al borde: boton / pastilla / capsula con onda
  streaming.py   PalabraStreamer (LocalAgreement-2) y FraseStreamer (corte por VAD)
  console.py     spinner para las esperas largas
```

Flujo:

```
IDLE --(tecla abajo)--> RECORDING --(tecla arriba)--> TRANSCRIBING --> IDLE
                             |
                             +--(> max_seconds)--> corte automatico
```

Reparto de hilos con el indicador activo:

- **hilo principal**: mainloop de tkinter. No es negociable, tkinter no admite otra cosa
- **hilo `hotkey`**: listener de pynput
- **hilo de audio**: callback de sounddevice
- **un hilo por dictado**: ASR + inyeccion

Sin indicador (`[overlay] enabled = false`), el listener recupera el hilo principal.

**Los widgets no se tocan desde otros hilos.** `Overlay.set_state()` solo escribe una
variable; es `_tick`, ya dentro del hilo de la UI, quien redibuja. Ese mismo `_tick` cada
80 ms es lo que permite que un Ctrl+C se procese: el interprete solo atiende senales
entre callbacks de tkinter.

## Reglas del proyecto

1. **El modelo se carga UNA vez y se queda caliente en VRAM.** Nunca instanciar
   `WhisperModel` dentro del bucle de dictado: convierte ~0,8 s en 5-8 s. Vive en el
   constructor de `Transcriber`, que ademas hace un `warmup()`: la primera inferencia
   cuesta ~2,5 s por la compilacion de kernels CUDA, y se paga al arrancar en vez de
   en el primer dictado del usuario.

2. **Los callbacks del listener deben retornar de inmediato.** Cualquier trabajo pesado
   va a un hilo aparte, o se pierden pulsaciones de tecla.

3. **Nada de red para el audio.** El ASR es local. Si algo necesitase salir a internet
   (la capa LLM de v0.2), debe ser opcional, apagado por defecto y explicito.

4. **Salida de consola en ASCII.** La consola de Windows usa cp1252; los mensajes del
   programa van sin acentos. El texto transcrito si los lleva (se reconfigura stdout a
   UTF-8 en `main()`).

5. **La inyeccion es por portapapeles, no por SendInput.** SendInput caracter a caracter
   es lento y rompe tildes y enes: inviable en espanol.

6. **En vivo solo se escribe lo que ya no puede cambiar.** Whisper revisa su propia
   salida al recibir mas contexto. Como en la aplicacion del usuario no se puede
   desescribir sin mandar borrados, `StreamCutter` solo da por bueno el audio que
   termina en una pausa confirmada por el VAD. Nunca emitir texto no consolidado.

7. **La ventana destino se fija al empezar a dictar y se comprueba antes de cada
   trozo.** Sin esa guardia, cambiar de ventana a mitad desparramaria el resto del
   dictado en la aplicacion equivocada. Y el indicador lleva WS_EX_NOACTIVATE para no
   robar el foco al pulsarlo, o el texto se pegaria dentro de nuestra propia ventana.

8. **Con la escritura en vivo, el Ctrl+V se envia con la hotkey aun hundida.** Si el
   atajo lleva la tecla Windows, eso es un Ctrl+Win+V: abre el historial del
   portapapeles y arruina el dictado. Soltar el modificador por software no sirve, la
   tecla fisica lo repone. Por eso `hotkey.py` la suprime en el hook de bajo nivel.
   Dos invariantes que no se pueden romper: nunca tocar eventos con LLKHF_INJECTED
   (son los nuestros), y suprimir siempre keydown y keyup en pareja o Windows se queda
   creyendo la tecla hundida. Como el evento suprimido no llega a `on_press`, la
   maquina de estados se alimenta desde el propio filtro, y en un hilo aparte: Windows
   desengancha un hook que tarde mas de ~300 ms.

9. **La hotkey no debe llevar modificadores.** Con la escritura en vivo el Ctrl+V se
   envia mientras la tecla sigue hundida: un atajo con Ctrl/Alt/Win convierte ese pegado
   en otro atajo. Peor aun, soltar por software un modificador que el usuario mantiene
   fisicamente desincroniza el estado del teclado y lo deja trabado, con lo que cada
   pulsacion suya pasa a ser un atajo. Por eso `_release_modifiers` consulta
   `GetAsyncKeyState` y nunca suelta la tecla Windows. Por defecto: `f9`.

10. **El texto dictado nunca se pierde en silencio.** Si la ventana destino cambia, el
    texto se acumula en `_pendiente` y se reintenta; el bucle NO se aborta, porque
    abandonarlo impediria incluso generar el texto posterior. Lo que siga pendiente al
    final va al portapapeles y `end_session(restaurar=False)` evita machacarlo con el
    contenido previo.

11. **El final del dictado necesita margen explicito.** Los trozos intermedios tienen
    hasta el siguiente ciclo para que la app lea el portapapeles; el ultimo solo tenia
    `paste_delay_ms`. Por eso existe `restore_delay_ms` antes de restaurar, y `cola_ms`
    para seguir grabando tras soltar la tecla: el buffer del micro va por detras.

12. **Cada trozo se transcribe con `initial_prompt`.** Sin el contexto de lo ya dictado,
    Whisper trata cada fragmento de uno o dos segundos como una frase suelta: capitaliza
    a mitad de oracion y pierde palabras en los bordes. Es la mejora de precision mas
    grande del modo palabra.

13. **Tres capas contra las alucinaciones de Whisper.** `no_speech_prob > 0.6`,
    `hallucination_silence_threshold`, y una lista negra de muletillas del corpus de
    YouTube ("Gracias por ver el video"). Ninguna basta sola: el caso real que sufrio el
    usuario tenia voz de verdad en el audio, asi que `hay_voz` no lo cubria. Al tocar la
    lista negra, comprobar SIEMPRE que no se come texto legitimo: el riesgo de estos
    filtros es al reves de lo que parece.

14. **`min_audio_s` no baja de 0,8 s.** Es el audio que ve Whisper por pasada. Medido:
    recortarlo le quita contexto y empieza a confundir palabras ("por voz" -> "por los").
    Para ganar velocidad, acortar `interval_ms`, que hace mirar mas a menudo sin quitarle
    audio. El `beam_size` en vivo si puede ser 1: medido, no cambia ni una palabra.

15. **Deshacer solo si la ventana sigue siendo la misma.** `Injector.borrar()` manda
    retrocesos, y hacerlo en la aplicacion equivocada destruiria texto del usuario. Se
    comprueba el handle de la ventana y hay un tope (`MAX_BORRADO`). Ante la duda, no
    borrar: quedarse sin deshacer molesta, borrar lo que no toca es imperdonable.

16. **`_SinIndicador` implementa la interfaz COMPLETA de `Overlay`.** Es el objeto mudo
    que se usa con `overlay.enabled = false`. Si le falta un metodo, desactivar el
    indicador rompe funciones que no tienen nada que ver con la interfaz: paso de verdad
    con `avisar()` al implementar el cancelar.

17. **Las esquinas redondeadas son reales.** El fondo se pinta con
    `CLAVE_TRANSPARENTE` y Windows lo borra via `-transparentcolor`. Nada de dibujo
    puede usar ese color o se agujerearia.

18. **La ultima palabra de una hipotesis nunca se confirma.** Es la peor alineada,
   porque Whisper aun no ha oido lo que viene detras. Confirmarla hace avanzar mal el
   puntero de audio y acaba perdiendo o repitiendo palabras.

## Restricciones de hardware

RTX 3050 Ti Laptop con **4 GB de VRAM**. Es la restriccion que define el diseno:
no caben Whisper y un LLM local a la vez. Por eso la capa de limpieza LLM (v0.2) ira
por API, no en local.

Modelo por defecto: `large-v3-turbo` en `int8_float16`, ~1,6 GB de VRAM. Los modelos
`distil-*` estan descartados: son solo ingles y aqui se dicta en espanol.

Latencia objetivo: 10 s de voz -> 0,6-1,2 s de transcripcion.

## Gotchas conocidos

- **DLLs de CUDA**: pip deja cuBLAS/cuDNN en `site-packages/nvidia/*/bin`, fuera del
  PATH. Sin `cuda_setup.register_cuda_dlls()` CTranslate2 falla con un error opaco
  (`Library cublas64_12.dll is not found`). Debe llamarse antes de importar faster_whisper.
- **cuDNN 9, no 8**: CTranslate2 4.5+ lo exige.
- **Python de Microsoft Store**: su `site-packages` esta en un LocalCache sandboxed.
  Por eso el venv no es opcional.
- **Modificadores residuales**: antes de enviar Ctrl+V hay que soltar Alt/Shift/Ctrl
  explicitamente, o el pegado se convierte en un atajo arbitrario de la app destino.

## Roadmap

- **v0.3 (hecho, adelantado)** — indicador flotante arrastrable que ademas graba al clic
- **v0.2 (hecho, adelantado)** — escritura en vivo palabra a palabra mientras se habla
- **v0.2b** — capa de limpieza LLM opcional (Claude Haiku via API, toggleable); modo
  toggle por doble pulsacion de la hotkey
- **v0.4** — diccionario personal, snippets, context-awareness por aplicacion
