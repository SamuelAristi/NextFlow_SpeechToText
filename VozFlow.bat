@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo.
    echo  [X] VozFlow no esta instalado todavia.
    echo      Ejecuta primero instalar.bat
    echo.
    pause
    exit /b 1
)

set PYTHONPATH=%~dp0src
".venv\Scripts\python.exe" -m vozflow %*

REM Si termino con error, dejar la ventana abierta para poder leerlo.
if errorlevel 1 pause
