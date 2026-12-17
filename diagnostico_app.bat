@echo off
chcp 65001 >nul
title Diagnostico de Destilario

set "PY=C:\Herramientas\mineru4\.venv\Scripts\python.exe"
if exist "%~dp0motor.txt" (
    for /f "usebackq delims=" %%i in ("%~dp0motor.txt") do set "PY=%%i"
)

echo ==========================================================
echo   DIAGNOSTICO DE DESTILARIO
echo ==========================================================
echo.
echo   Python:  %PY%
echo.

if not exist "%PY%" (
    echo   ERROR: no existe ese python. Ejecuta instalar_motor.bat.
    pause
    exit /b 1
)

echo   Comprobando componentes...
"%PY%" -c "import webview; print('   pywebview ....... OK')" 2>nul || echo    pywebview ....... FALTA (ejecuta instalar_app.bat)
"%PY%" -c "import mineru; print('   mineru .......... OK')" 2>nul || echo    mineru .......... FALTA (ejecuta instalar_motor.bat)
"%PY%" -c "import torch; print('   GPU CUDA ........ ' + ('SI (' + torch.cuda.get_device_name(0) + ')' if torch.cuda.is_available() else 'NO (CPU)'))" 2>nul
echo.
echo   Abriendo Destilario con consola visible:
echo   ----------------------------------------------------------
"%PY%" "%~dp0Destilario.pyw"
echo   ----------------------------------------------------------
echo.
echo   Destilario termino con codigo: %errorlevel%
echo.
pause
