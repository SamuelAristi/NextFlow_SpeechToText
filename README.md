# VozFlow

**Habla y el texto aparece donde tengas el cursor.** En WhatsApp, en el navegador, en
Word, en tu editor de código. Mantienes una tecla, hablas, y ya está escrito.

**Tu voz nunca sale de tu ordenador.** No hay cuenta, no hay nube, no hay suscripción, y
funciona sin internet una vez instalado. Todo el reconocimiento ocurre en tu propia
tarjeta gráfica. Y como el código está aquí, no tienes que creerme: puedes comprobarlo.

---

## Antes de empezar, lee esto

Para que no te lleves una decepción a mitad de la instalación:

| | |
|---|---|
| **Sistema** | Solo **Windows** 10 u 11. No hay versión de Mac ni Linux |
| **Tarjeta gráfica** | Muy recomendable una **NVIDIA**. Sin ella funciona, pero cada dictado tarda 3-4 segundos en vez de menos de 1 |
| **Descarga** | La primera vez baja unos **2 GB** entre componentes y el modelo de voz. Solo la primera vez |
| **Espacio** | Unos 4 GB libres en disco |

Si no tienes tarjeta NVIDIA, pruébalo igual: puede que la velocidad te valga.

---

## Instalación

**1.** Instala Python. Abre la **Microsoft Store**, busca **Python 3.11** y pulsa Obtener.
Es gratis y tarda un minuto.

**2.** Descarga este proyecto: botón verde **Code** → **Download ZIP**.

Descomprímelo en una carpeta **corta y cercana a la raíz del disco**, por ejemplo
`C:\VozFlow`. Esto importa: Windows no admite rutas de más de 260 caracteres, y si lo
dejas en Descargas dentro de OneDrive con carpetas anidadas, la instalación falla a
medias. El instalador te avisa si detecta este problema.

**3.** Doble clic en **`instalar.bat`**. Se abrirá una ventana negra que irá descargando
todo. Tarda varios minutos: déjala trabajar hasta que diga *Listo*.

---

## Cómo se usa

Doble clic en **`VozFlow.bat`**.

La primera vez descarga el modelo de voz (1,6 GB) y tarda unos minutos. Verás un
indicador girando: mientras se mueva, está trabajando. **No lo cierres.** Las siguientes
veces arranca en unos segundos.

Cuando aparezca el recuadro que dice **VozFlow listo**:

1. Haz clic donde quieras escribir (la caja de mensaje de WhatsApp, por ejemplo)
2. **Mantén pulsada la tecla `F9`**
3. Habla con normalidad
4. Suelta `F9`

El texto va apareciendo mientras hablas. Revísalo y envíalo tú: VozFlow **nunca envía
nada**, solo escribe.

> **Haz la primera prueba en el Bloc de notas** o en el chat contigo mismo de WhatsApp.
> Así, si algo sale raro, no le llega a nadie.

### El indicador

En el borde derecho de la pantalla hay un botón redondo. Si acercas el ratón, te recuerda
el atajo. Mientras dictas se convierte en una cápsula con la onda de tu voz y dos botones:

| Botón | Qué hace |
|---|---|
| **✕** arriba | Cancela y borra lo que se hubiera escrito |
| **✓** abajo | Termina y escribe, sin soltar la tecla |

Puedes **arrastrarlo** para ponerlo donde quieras, y **clic derecho** para cerrar VozFlow.

---

## Si algo no funciona

Ejecuta **`Diagnostico.bat`**, copia todo lo que salga, y compártelo al pedir ayuda. Ese
informe dice exactamente qué falla.

Los problemas más comunes:

**El instalador dice que la carpeta está demasiado hondo.** Muévela a `C:\VozFlow` y
vuelve a ejecutar `instalar.bat`. Es una limitación de Windows con las rutas largas.

**Windows dice "protegió tu PC" al abrir el .bat.** Pulsa *Más información* →
*Ejecutar de todas formas*. Windows avisa así con cualquier script descargado de internet.

**Tarda muchísimo en arrancar la primera vez.** Es normal: está descargando 1,6 GB.

**Dice que va por CPU en vez de la tarjeta gráfica.** No tienes GPU NVIDIA, o le faltan
los controladores. Funciona igual, solo que más lento.

**Pulso F9 y no pasa nada.** Comprueba que la ventana negra de VozFlow sigue abierta.
Tiene que quedarse abierta todo el rato.

**Se escribe pero le faltan palabras o cambia mayúsculas.** Es el precio de que el texto
aparezca mientras hablas. Si prefieres que sea exacto, abre `config.toml` con el Bloc de
notas y cambia `mode = "palabra"` por `mode = "frase"`: esperará a tus pausas, pero
escribirá mejor.

**Quiero cambiar la tecla.** En `config.toml`, la línea `key = "f9"`. Usa una tecla que no
escriba nada: `f8`, `scroll_lock`, `pause`.

En [`docs/manual.md`](docs/manual.md) están todos los ajustes explicados.

---

## Para quien quiera mirar el código

Está en Python, sin dependencias de interfaz raras, y se entiende. Empieza por
[`CLAUDE.md`](CLAUDE.md): explica la arquitectura, las decisiones y por qué están tomadas
así.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:PYTHONPATH="src"; .\.venv\Scripts\python.exe -m vozflow --check
.\.venv\Scripts\python.exe tests\ejecutar.py          # 11 suites, unos segundos
.\.venv\Scripts\python.exe tests\ejecutar.py --todas  # incluye las que usan la GPU
```

Las pruebas que necesitan voz generan sus propios audios con el sintetizador de Windows,
así que no hay archivos binarios en el repositorio.

---

## Licencia

MIT: úsalo, modifícalo y compártelo como quieras. Ver [`LICENSE`](LICENSE).

Las librerías que usa conservan la suya; una de ellas (pynput) es LGPL. Está todo
explicado en [`TERCEROS.md`](TERCEROS.md).
