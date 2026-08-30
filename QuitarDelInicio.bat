@echo off
chcp 65001 >nul

set "ACCESO=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\VozFlow.lnk"

if exist "%ACCESO%" (
    del "%ACCESO%"
    echo.
    echo  Hecho: VozFlow ya no arrancara al encender el equipo.
    echo  Sigues pudiendo abrirlo cuando quieras con VozFlow.bat
) else (
    echo.
    echo  VozFlow no estaba configurado para arrancar con Windows.
)
echo.
pause
