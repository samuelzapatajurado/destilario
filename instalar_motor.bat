@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
title Instalador del motor de Destilario (MinerU 4)

REM Destino del entorno aislado del motor. Puedes cambiarlo de dos formas:
REM   a) arrastrando una carpeta encima de este .bat
REM   b) editando la linea de abajo
set "DEST=C:\Herramientas\mineru4"
if not "%~1"=="" set "DEST=%~1"

set "VENV=%DEST%\.venv"
set "PY=%VENV%\Scripts\python.exe"
set "UV=%USERPROFILE%\.local\bin\uv.exe"

echo ==========================================================
echo   DESTILARIO - INSTALADOR DEL MOTOR (MinerU 4 + WebView2)
echo   Destino: %DEST%
echo ==========================================================
echo.
echo Este instalador NO toca tu Python del sistema.
echo Crea un entorno aislado propio. Para desinstalarlo algun dia,
echo basta con borrar la carpeta %DEST%
echo.
pause
echo.

REM ---------------------------------------------------------
REM  PASO 1 de 5 - Comprobar uv
REM ---------------------------------------------------------
echo [1/5] Comprobando uv...
if exist "%UV%" (
    echo       uv ya esta instalado.
) else (
    where uv >nul 2>&1
    if not errorlevel 1 (
        for /f "delims=" %%i in ('where uv') do set "UV=%%i"
        echo       uv encontrado en !UV!
    ) else (
        echo       Instalando uv desde astral.sh...
        powershell -ExecutionPolicy Bypass -NoProfile -Command "irm https://astral.sh/uv/install.ps1 | iex"
        if not exist "%UV%" (
            echo.
            echo   ERROR: no se pudo instalar uv.
            echo   Revisa tu conexion a internet y vuelve a intentarlo.
            pause
            exit /b 1
        )
    )
)
echo.

REM ---------------------------------------------------------
REM  PASO 2 de 5 - Entorno con Python 3.12
REM ---------------------------------------------------------
echo [2/5] Creando entorno con Python 3.12 ...
if not exist "%DEST%" mkdir "%DEST%"
if not exist "%VENV%" goto :venv_libre
echo.
echo   ATENCION: ya existe un entorno en "%VENV%".
echo   Se BORRARA COMPLETO para instalar limpio.
echo.
set "OKBORRAR="
set /p "OKBORRAR=  Escribe SI y pulsa Enter para borrarlo (cualquier otra cosa cancela): "
if /i "%OKBORRAR%"=="SI" goto :venv_borrar
echo.
echo   Cancelado. No se borro nada.
pause
exit /b 1
:venv_borrar
rmdir /s /q "%VENV%"
:venv_libre
"%UV%" venv --python 3.12 "%VENV%"
if not exist "%PY%" (
    echo.
    echo   ERROR: no se pudo crear el entorno de Python.
    pause
    exit /b 1
)
echo.

REM ---------------------------------------------------------
REM  PASO 3 de 5 - Instalar MinerU 4, PyTorch (GPU o CPU) y pywebview
REM ---------------------------------------------------------
set "TORCH_BACKEND=cpu"
where nvidia-smi >nul 2>&1
if not errorlevel 1 set "TORCH_BACKEND=cu128"

echo [3/5] Instalando MinerU 4.4.6 y pywebview (PyTorch: %TORCH_BACKEND%)...
echo       Esto tarda varios minutos...
"%UV%" pip install --python "%PY%" --torch-backend=%TORCH_BACKEND% "mineru[full]==4.4.6" "torch==2.11.0" "torchvision==0.26.0" "pywebview==6.2.1"
if errorlevel 1 (
    echo.
    echo   ERROR instalando el motor. Revisa el mensaje de arriba.
    pause
    exit /b 1
)
echo.

echo       Ajustando la descarga de modelos para Windows...
setx HF_HUB_DISABLE_SYMLINKS 1 >nul
set "HF_HUB_DISABLE_SYMLINKS=1"
echo.

REM ---------------------------------------------------------
REM  PASO 4 de 5 - Modelos (~3 GB) junto al entorno
REM ---------------------------------------------------------
echo [4/5] Descargando los modelos (~3 GB)...
set "MINERU_HOME=%DEST%\home"
set "HF_HOME=%DEST%\hf"
set "MINERU_MODEL_BASE_DIR=%DEST%\modelos"
"%PY%" -m mineru.kit.main models download --tier standard --source huggingface
if errorlevel 1 (
    echo.
    echo   ERROR descargando los modelos. Revisa internet y vuelve a intentarlo.
    pause
    exit /b 1
)
echo.

REM ---------------------------------------------------------
REM  PASO 5 de 5 - Verificacion
REM ---------------------------------------------------------
echo [5/5] Verificando la instalacion...
echo.
"%PY%" -c "import torch, mineru, webview; ok = torch.cuda.is_available(); print('  Motor MinerU ........ OK'); print('  Interfaz WebView2 ... OK'); print('  PyTorch ............. ' + torch.__version__); print('  Aceleracion GPU ..... ' + ('SI  -> ' + torch.cuda.get_device_name(0) if ok else 'NO (ira por CPU, mas lento)'))"

> "%~dp0motor.txt" echo %PY%

echo.
echo ==========================================================
echo   INSTALACION DEL MOTOR TERMINADA
echo.
echo   Ahora ejecuta instalar_app.bat para crear el icono de Destilario.
echo ==========================================================
echo.
pause
