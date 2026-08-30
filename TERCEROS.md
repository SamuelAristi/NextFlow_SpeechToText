# Licencias de terceros

VozFlow se publica bajo licencia MIT (ver `LICENSE`). Usa estas dependencias,
que cada usuario instala por su cuenta con `pip` y conservan su propia licencia:

| Paquete | Licencia | Para que |
|---|---|---|
| faster-whisper | MIT | Reconocimiento de voz |
| CTranslate2 | MIT | Motor de inferencia |
| onnxruntime | MIT | Detector de voz (Silero VAD) |
| PyAV | BSD | Decodificacion de audio |
| sounddevice | MIT | Captura del microfono |
| pyperclip | BSD | Portapapeles |
| numpy | BSD | Calculo numerico |
| **pynput** | **LGPLv3** | Atajo de teclado global |

## Nota sobre pynput (LGPLv3)

pynput es la unica dependencia con licencia copyleft. Distribuir VozFlow **como
codigo fuente**, como se hace aqui, no impone ninguna restriccion: es `pip` quien
instala pynput en la maquina de cada usuario, y este puede sustituirlo cuando
quiera.

Si en el futuro se empaquetara VozFlow en un ejecutable con pynput incluido, la
LGPL exigiria permitir al usuario reemplazar esa libreria (por ejemplo,
distribuyendo en carpeta en vez de en un unico .exe). Es la razon por la que este
proyecto se distribuye como fuente y no como binario cerrado.

## Modelo de voz

El modelo `large-v3-turbo` lo descarga faster-whisper desde Hugging Face en la
primera ejecucion. Whisper es de OpenAI y sus pesos se publican bajo licencia MIT.
