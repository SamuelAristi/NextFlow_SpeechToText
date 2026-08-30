@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo  [X] VozFlow no esta instalado. Ejecuta primero instalar.bat
    pause
    exit /b 1
)

echo.
echo  Comprobando tu equipo. Copia TODO lo que salga y compartelo
echo  si necesitas ayuda.
echo.

set PYTHONPATH=%~dp0src
".venv\Scripts\python.exe" -m vozflow --check
echo.
pause
