@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo.
echo  ============================================================
echo    VozFlow - Instalacion
echo  ============================================================
echo.

REM --- 0. Comprobar que la ruta no es demasiado larga ---
REM Windows corta las rutas a 260 caracteres. Algunos archivos que instala pip
REM tienen nombres larguisimos, asi que si la carpeta ya esta hondo en el disco
REM la instalacion falla a medias con un error que no dice nada util.
set "RUTA=%~dp0"
call :longitud "%RUTA%" LARGO
if %LARGO% GTR 90 (
    echo  [X] La carpeta esta demasiado hondo en el disco.
    echo.
    echo      Ruta actual ^(%LARGO% caracteres^):
    echo      %RUTA%
    echo.
    echo      Windows no admite rutas de mas de 260 caracteres, y los
    echo      componentes que hay que instalar tienen nombres muy largos.
    echo.
    echo      SOLUCION: mueve esta carpeta a un sitio mas corto, por ejemplo:
    echo        C:\VozFlow
    echo.
    echo      Luego vuelve a ejecutar instalar.bat desde ahi.
    echo.
    pause
    exit /b 1
)

REM --- 1. Comprobar que hay Python ---
python --version >nul 2>&1
if errorlevel 1 (
    echo  [X] No se ha encontrado Python.
    echo.
    echo      Instalalo desde la Microsoft Store ^(es gratis^):
    echo      busca "Python 3.11" y pulsa Instalar.
    echo.
    echo      Cuando termine, vuelve a ejecutar este archivo.
    echo.
    pause
    exit /b 1
)

for /f "tokens=2" %%v in ('python --version 2^>^&1') do set PYVER=%%v
echo  [1/4] Python %PYVER% encontrado.

REM --- 2. Crear el entorno aislado ---
if exist ".venv\Scripts\python.exe" (
    echo  [2/4] El entorno ya existe, se reutiliza.
) else (
    echo  [2/4] Creando el entorno aislado...
    python -m venv .venv
    if errorlevel 1 (
        echo  [X] No se pudo crear el entorno. Revisa que Python este bien instalado.
        pause
        exit /b 1
    )
)

REM --- 3. Instalar dependencias ---
REM Las librerias CUDA son 2 GB y solo sirven con tarjeta NVIDIA. Instalarlas a
REM todo el mundo obligaba a descargar 2 GB inutiles a quien no la tiene.
set "TIENE_NVIDIA="
nvidia-smi -L >nul 2>&1 && set "TIENE_NVIDIA=1"

if defined TIENE_NVIDIA (
    echo  [3/5] Tarjeta NVIDIA detectada: se instalara la aceleracion por GPU.
    echo        Descarga total ~2,7 GB. Dictados en menos de 1 segundo.
) else (
    echo  [3/5] Sin tarjeta NVIDIA: se omiten 2 GB de librerias que no usarias.
    echo        Descarga total ~200 MB. Dictados en 3-4 segundos.
)
echo.
".venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if not errorlevel 1 if defined TIENE_NVIDIA (
    echo.
    echo  [4/5] Descargando aceleracion por GPU ^(~2 GB, varios minutos^)...
    echo.
    ".venv\Scripts\python.exe" -m pip install -r requirements-gpu.txt
)
if errorlevel 1 (
    echo.
    echo  [X] Fallo la instalacion de componentes. Causas mas probables:
    echo.
    echo      1. Sin conexion a internet, o se corto la descarga.
    echo         Vuelve a ejecutar este archivo: continua donde lo dejo.
    echo.
    echo      2. La carpeta esta demasiado hondo en el disco y algun archivo
    echo         supera el limite de 260 caracteres de Windows.
    echo         Mueve la carpeta a C:\VozFlow y reintenta.
    echo.
    echo      3. Falta espacio en disco ^(hacen falta unos 4 GB^).
    echo.
    pause
    exit /b 1
)

REM --- 5. Configuracion personal ---
if not exist "config.toml" (
    copy "config.example.toml" "config.toml" >nul
    echo  [5/5] Configuracion creada ^(config.toml^).
) else (
    echo  [5/5] Ya tenias configuracion, se respeta.
)

REM --- Arrancar con Windows ---
echo.
echo  ============================================================
echo    Quieres que VozFlow arranque solo al encender el equipo?
echo  ============================================================
echo.
echo    Se quedaria esperando en segundo plano, sin ventanas.
echo    Solo verias el indicador en el borde de la pantalla, y F9
echo    funcionaria siempre sin tener que abrir nada.
echo.
echo    Podras quitarlo cuando quieras con QuitarDelInicio.bat
echo.
choice /c SN /n /m "   Pulsa S para si, N para no: "
if errorlevel 2 goto :sin_inicio
call "%~dp0PonerEnInicio.bat" --silencioso
echo.
echo    Listo: arrancara solo la proxima vez que enciendas el equipo.
:sin_inicio

REM --- Arrancarlo YA ---
REM Sin esto, el instalador termina y no pasa nada visible: quien elige el
REM arranque automatico se queda esperando un indicador que no aparecera hasta
REM el proximo reinicio, y cree que la instalacion fallo.
echo.
echo  ============================================================
echo    Instalacion terminada. Arrancando VozFlow...
echo  ============================================================
echo.
echo    La PRIMERA vez descarga el modelo de voz ^(1,6 GB^): puede
echo    tardar varios minutos. No cierres nada.
echo.
echo    Cuando termine veras un boton redondo en el borde DERECHO
echo    de la pantalla. Ese es VozFlow.
echo.
echo    Entonces: haz clic donde quieras escribir, manten F9,
echo    habla, y suelta.
echo.
set PYTHONPATH=%~dp0src
start "" ".venv\Scripts\pythonw.exe" -m vozflow

echo    Si pasados unos minutos no aparece el boton, ejecuta
echo    Diagnostico.bat y comparte el resultado.
echo.
pause

exit /b 0

:longitud
REM Devuelve en %~2 la longitud de la cadena %~1
set "TXT=%~1"
set "N=0"
:bucle_longitud
if defined TXT (
    set "TXT=%TXT:~1%"
    set /a N+=1
    goto bucle_longitud
)
set "%~2=%N%"
exit /b 0
