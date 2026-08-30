@echo off
REM Arranca VozFlow en segundo plano, SIN ventana negra.
REM
REM La clave es pythonw.exe: es el mismo Python pero sin consola. El programa se
REM queda corriendo y lo unico visible es el indicador flotante del borde.
REM Para cerrarlo: clic derecho en ese indicador.
cd /d "%~dp0"

if not exist ".venv\Scripts\pythonw.exe" (
    echo.
    echo  [X] VozFlow no esta instalado todavia.
    echo      Ejecuta primero instalar.bat
    echo.
    pause
    exit /b 1
)

set PYTHONPATH=%~dp0src
start "" ".venv\Scripts\pythonw.exe" -m vozflow %*
