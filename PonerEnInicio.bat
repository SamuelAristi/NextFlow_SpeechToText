@echo off
chcp 65001 >nul
cd /d "%~dp0"

REM Crea un acceso directo en la carpeta de Inicio de Windows. Es la forma
REM estandar de que un programa arranque con la sesion, sin tocar el registro
REM ni pedir permisos de administrador.
set "INICIO=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
set "ACCESO=%INICIO%\VozFlow.lnk"

powershell -NoProfile -Command ^
  "$s = (New-Object -ComObject WScript.Shell).CreateShortcut('%ACCESO%');" ^
  "$s.TargetPath = '%~dp0.venv\Scripts\pythonw.exe';" ^
  "$s.Arguments = '-m vozflow';" ^
  "$s.WorkingDirectory = '%~dp0';" ^
  "$s.Description = 'VozFlow - dictado por voz local';" ^
  "$s.Save()" >nul 2>&1

if not exist "%ACCESO%" (
    echo  [X] No se pudo crear el acceso directo de inicio.
    if "%~1"=="" pause
    exit /b 1
)

REM El acceso directo necesita saber donde esta el codigo.
setx PYTHONPATH "%~dp0src" >nul 2>&1

if "%~1"=="" (
    echo.
    echo  Listo: VozFlow arrancara solo al encender el equipo.
    echo  Para deshacerlo, ejecuta QuitarDelInicio.bat
    echo.
    pause
)
exit /b 0
