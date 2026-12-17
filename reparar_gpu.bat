@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
title Reparar motor GPU de Destilario

echo ==========================================================
echo   REPARAR MOTOR GPU DE DESTILARIO
echo.
echo   Arregla los dos fallos tipicos de Windows:
echo     1. HuggingFace no puede crear enlaces simbolicos
echo        (WinError 1314: privilegio no disponible)
echo     2. PyTorch quedo instalado SIN CUDA, asi que la
echo        tarjeta grafica NVIDIA no se usa
echo ==========================================================
echo.

set "PY=C:\Herramientas\mineru4\.venv\Scripts\python.exe"
if exist "%~dp0motor.txt" (
    for /f "usebackq delims=" %%i in ("%~dp0motor.txt") do set "PY=%%i"
)

if not exist "%PY%" (
    echo   No encuentro el entorno del motor en:
    echo   %PY%
    echo.
    echo   Ejecuta primero instalar_motor.bat
    pause
    exit /b 1
)

echo   Motor: %PY%
echo.
echo   La descarga de PyTorch con CUDA pesa ~3.2 GB.
echo.
pause
echo.

echo [1/3] Desactivando los enlaces simbolicos de HuggingFace...
setx HF_HUB_DISABLE_SYMLINKS 1 >nul
set "HF_HUB_DISABLE_SYMLINKS=1"
echo       Listo.
echo.

echo [2/3] Instalando PyTorch 2.11.0 con soporte CUDA 12.8...
echo.

set "UV=%USERPROFILE%\.local\bin\uv.exe"
if exist "%UV%" (
    "%UV%" pip install --python "%PY%" --index-url https://download.pytorch.org/whl/cu128 --reinstall-package torch --reinstall-package torchvision "torch==2.11.0+cu128" "torchvision==0.26.0+cu128"
) else (
    "%PY%" -m pip install --force-reinstall --no-deps "torch==2.11.0+cu128" "torchvision==0.26.0+cu128" --index-url https://download.pytorch.org/whl/cu128
)

if errorlevel 1 (
    echo.
    echo   ERROR instalando PyTorch con CUDA.
    pause
    exit /b 1
)
echo.

echo [3/3] Comprobando...
echo.
"%PY%" -c "import torch; ok = torch.cuda.is_available(); print('  PyTorch ............. ' + torch.__version__); print('  Aceleracion GPU ..... ' + ('SI  -> ' + torch.cuda.get_device_name(0) if ok else 'NO'))"

echo.
echo ==========================================================
echo   LISTO. Cierra esta ventana y abre una nueva antes de convertir.
echo ==========================================================
echo.
pause
