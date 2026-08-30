# VozFlow

Dictado por voz **100% local** para Windows. Mantienes una tecla, hablas, y el texto
aparece donde tengas el cursor: Slack, VS Code, el navegador, Word, lo que sea.

El audio **nunca sale de tu maquina**. Sin cuenta, sin nube, sin suscripcion.

## Requisitos

- Windows 10/11 x64
- Python 3.11
- GPU NVIDIA recomendada (funciona en CPU, mas lento)

## Instalacion

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

La primera ejecucion descarga el modelo (~1,6 GB) a la cache de Hugging Face.

## Uso

```powershell
.\run.ps1 --check    # comprueba que todo esta en su sitio
.\run.ps1            # arranca el dictado
```

**El arranque tarda.** Cargar el modelo en la GPU lleva unos 8 s, y puede irse a 30 s
si otras aplicaciones estan usando la tarjeta. La primera vez de todas descarga 1,6 GB
y tarda de 1 a 3 minutos. Veras un indicador girando con los segundos transcurridos:
mientras se mueva, esta trabajando. No lo cortes con Ctrl+C.

Espera al mensaje `VozFlow listo`. A partir de ahi cada dictado tarda ~0,7 s.

Con la app corriendo: **manten pulsado F9**, habla, y suelta. El texto se inserta en la
aplicacion que tengas activa.

F9 es la tecla por defecto por un motivo concreto: no escribe ningun caracter, no abre
ninguna ventana y **no es un modificador**. Mientras dictas no hay ningun Ctrl, Alt ni
Windows hundido, asi que el Ctrl+V con el que se escribe el texto sale limpio. Con un
atajo que llevara la tecla Windows, ese Ctrl+V se convertia en Ctrl+Win+V y abria el
historial del portapapeles a mitad del dictado.

Si prefieres otra tecla, cualquiera que no escriba nada sirve: `scroll_lock`, `pause`,
`f8`. Evita los modificadores.

Beeps: agudo al empezar a grabar, medio al insertar el texto, grave doble si algo fallo.

## Escritura en vivo

El texto va entrando en la aplicacion segun hablas, sin esperar a que sueltes la tecla.

Solo se escribe lo que ya no va a cambiar. Whisper revisa lo que transcribio cuando le
llega mas contexto ("vamos a ver" puede volverse "vamos a verlo manana"), asi que nunca
se escribe texto que aun pueda rectificarse. Nunca hace falta borrar lo ya puesto.

Hay dos modos, en `config.toml` -> `[streaming] mode`:

| Modo | Como se ve | Calidad del texto |
|---|---|---|
| `palabra` (por defecto) | Las palabras van saliendo cada ~0,5 s, como si escribieras | Puede perder alguna palabra suelta o capitalizar raro |
| `frase` | Cada frase sale entera al hacer una pausa | Exacta |

**El modo `palabra` cambia precision por fluidez, y conviene saberlo.** Cada trozo se
transcribe por separado, asi que de vez en cuando aparece una mayuscula donde no toca o se
cuela un error en una palabra suelta. Para reducirlo, a cada trozo se le pasa como contexto
lo que ya llevas dictado, lo que evita que Whisper trate cada fragmento como una frase
nueva. Aun asi, si te importa mas que el texto salga perfecto que verlo aparecer al
momento, pon `mode = "frase"`.

**El texto dictado nunca se pierde.** La ventana destino se fija al empezar a hablar y se
comprueba antes de escribir, para que nada acabe en la aplicacion equivocada. Si cambias
de ventana:

- El texto **espera**, no se descarta. En cuanto vuelves a la ventana original, entra todo
  junto y en orden.
- Si no vuelves antes de soltar la tecla, el dictado **completo** queda en el portapapeles
  y la consola te lo dice: solo tienes que pegar con Ctrl+V donde quieras.

Para volver al comportamiento anterior (todo el texto de golpe al soltar la tecla),
`enabled = false` en la seccion `[streaming]` de `config.toml`.

## El indicador

Anclado al borde derecho, cambia de forma segun lo que estes haciendo:

| Momento | Aspecto |
|---|---|
| En reposo | Un boton redondo con el microfono, discreto |
| Raton encima | Se despliega y recuerda el atajo: `Dictar F9` |
| Dictando | Capsula vertical con la onda de tu voz en directo |
| Aviso | Pastilla con un mensaje breve, que se va sola |

Mientras dictas, la capsula tiene dos botones:

| Boton | Que hace |
|---|---|
| **X** (arriba) | Cancela: descarta el audio **y borra lo que ya se hubiera escrito** |
| **check** (abajo) | Acepta: para de grabar y escribe, igual que soltar la tecla |

| Gesto | Que hace |
|---|---|
| Clic en el cuerpo | Empieza a grabar; otro clic para y transcribe |
| Arrastrar | Lo mueve. La posicion se recuerda entre arranques |
| Clic derecho | Cierra la aplicacion |

El deshacer del boton X solo actua **si sigues en la misma ventana**. Si te cambiaste de
aplicacion, no se borra nada: mandar retrocesos a ciegas destruiria texto tuyo.

Con `[overlay] modo = "siempre"` se queda desplegado todo el rato. Con `enabled = false`
desaparece del todo.

## Diagnostico

```powershell
.\run.ps1 --check           # CUDA, microfono, modelo y portapapeles
.\run.ps1 --keytest         # que teclas detecta el sistema (arranca al instante)
.\run.ps1 --list-devices    # microfonos disponibles
.\run.ps1 --file audio.wav  # transcribe un archivo, sin hotkeys
```

**Si al pulsar la hotkey no pasa nada, empieza por `--keytest`.** No carga el modelo, asi
que arranca en un segundo. Pulsa tu combinacion: si no aparece `COMBO ACTIVADA`, el
problema es la captura de teclado y el resto de la cadena da igual.

Si la hotkey si se detecta pero el texto no aparece, `--file` separa el problema: si
transcribe bien un archivo, el fallo esta en la insercion, no en el reconocimiento.

## Configuracion

Todo vive en `config.toml`. Lo que mas se toca:

| Clave | Por defecto | Para que |
|---|---|---|
| `hotkey.key` | `f9` | Push-to-talk. Mejor una tecla sin modificadores: `f9`, `scroll_lock`, `pause` |
| `audio.device` | `""` | Parte del nombre del microfono, ej. `"Realtek"`. Vacio = el del sistema |
| `transcription.model` | `large-v3-turbo` | Baja a `medium` o `small` si vas justo de VRAM |
| `transcription.language` | `es` | `""` para deteccion automatica (mas lento) |
| `injection.paste_delay_ms` | `80` | Subelo si alguna app pega texto incompleto |
| `injection.restore_delay_ms` | `400` | Espera antes de devolver el portapapeles. Subelo si se pierde el final |
| `audio.cola_ms` | `250` | Sigue grabando tras soltar. Subelo si se corta la ultima palabra |
| `streaming.interval_ms` | `300` | Cada cuanto busca texto nuevo. Bajarlo NO da mas velocidad util |
| `overlay.modo` | `auto` | `siempre` = orbe siempre grande |
| `streaming.enabled` | `true` | `false` = todo el texto de golpe al soltar |
| `streaming.mode` | `palabra` | `frase` = espera a las pausas, texto mas exacto |
| `hotkey.bloquear_win` | `true` | Impide que Windows vea la tecla Win mientras dictas |
| `streaming.silence_ms` | `600` | Pausa que cierra una frase. Subelo si te corta a media frase |

Hay que reiniciar la app tras editar el archivo.

## Problemas frecuentes

**El modelo cae a CPU.** `--check` lo avisa. Suele ser que faltan las DLLs de CUDA:
verifica que `nvidia-cublas-cu12` y `nvidia-cudnn-cu12` (version 9 o superior) estan
instalados en el venv.

**No pega nada en cierta aplicacion.** Sube `injection.paste_delay_ms` a 150-200. Algunas
apps leen el portapapeles con retraso.

**Se dispara solo.** Cambia `hotkey.key` a una tecla mas aislada, como `f9`.

**Transcribe en otro idioma.** Confirma que `transcription.language` es `"es"`.

**Corta las frases demasiado pronto.** Si hablas con pausas largas entre palabras, sube
`streaming.silence_ms` a 900-1200 para que espere mas antes de dar una frase por cerrada.

**Dejo de escribir a mitad.** Es la proteccion de ventana: hiciste clic en otro sitio
mientras dictabas. La consola imprime lo que quedo sin escribir.

**Se pierde el final de lo que dije.** Sube `injection.restore_delay_ms` a 600-800: es el
tiempo que se le da a la aplicacion para leer el portapapeles antes de devolverlo a su
contenido previo. Las aplicaciones de terminal suelen necesitar mas. Si lo que se corta es
la ultima palabra en si, sube `audio.cola_ms` a 400.

**Aparecen frases que no dije** (*"Gracias por ver el video"*, *"Suscribete al canal"*).
Son muletillas del corpus con el que se entreno Whisper. Ya se filtran por tres vias, pero
si se cuela alguna nueva, dimela y se anade a la lista de `transcriber.py`.

**Se salta palabras o pone mayusculas raras.** Es el coste del modo `palabra`. Cambia a
`streaming.mode = "frase"` para texto exacto a cambio de esperar a las pausas.

**Se abren ventanas raras al dictar, o el teclado deja de responder.** Es senal de que la
hotkey lleva un modificador (Ctrl, Alt o Windows). Usa una tecla suelta: `f9`,
`scroll_lock` o `pause`.

## Estado

v0.1 (MVP). Ver `CLAUDE.md` para arquitectura y roadmap, y `docs/research-wispr.md`
para el analisis del competidor.

## Como cerrar la aplicacion

Cualquiera de estas tres:

- **Clic derecho** en el indicador flotante
- **Ctrl+C** en la ventana de la consola
- **Ctrl+Pausa** (Ctrl+Break), salida de emergencia

Si alguna vez quedara un proceso colgado, esto lo lista y lo cierra:

```powershell
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*vozflow*' } |
    Select-Object ProcessId, CommandLine        # primero mira que vas a cerrar
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*vozflow*' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
```
