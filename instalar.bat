@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo.
echo  ============================================================
echo    VozFlow - Instalacion
echo  ============================================================
echo.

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
echo  [3/4] Descargando componentes ^(unos 700 MB, puede tardar varios minutos^)...
echo.
".venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo  [X] Fallo la instalacion de componentes.
    echo      Comprueba tu conexion a internet y vuelve a intentarlo.
    pause
    exit /b 1
)

REM --- 4. Configuracion personal ---
if not exist "config.toml" (
    copy "config.example.toml" "config.toml" >nul
    echo  [4/4] Configuracion creada ^(config.toml^).
) else (
    echo  [4/4] Ya tenias configuracion, se respeta.
)

echo.
echo  ============================================================
echo    Listo.
echo  ============================================================
echo.
echo    Ahora ejecuta VozFlow.bat para empezar a dictar.
echo.
echo    La PRIMERA vez descargara el modelo de voz ^(1,6 GB^) y
echo    tardara unos minutos. Las siguientes arranca en segundos.
echo.
echo    Si algo no funciona, ejecuta Diagnostico.bat y comparte
echo    el resultado para pedir ayuda.
echo.
pause
