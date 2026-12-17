@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
title Instalar la aplicacion Destilario

echo ==========================================================
echo   INSTALAR LA APLICACION DESTILARIO
echo   (ventana nativa Edge WebView2 + acceso directo)
echo ==========================================================
echo.

set "AQUI=%~dp0"
if "%AQUI:~-1%"=="\" set "AQUI=%AQUI:~0,-1%"

REM ----------------------------------------------------------
REM  1. Localizar el entorno del motor
REM ----------------------------------------------------------
set "PY=C:\Herramientas\mineru4\.venv\Scripts\python.exe"

for %%D in ("%AQUI%" "%AQUI%\..\Destilario" "%AQUI%\..") do (
    if exist "%%~fD\motor.txt" (
        for /f "usebackq delims=" %%i in ("%%~fD\motor.txt") do set "PY=%%i"
    )
)

if not exist "%PY%" (
    echo   No encuentro el entorno del motor en:
    echo   %PY%
    echo.
    echo   Ejecuta primero instalar_motor.bat
    echo.
    pause
    exit /b 1
)

echo   Motor encontrado: %PY%
echo.

REM ----------------------------------------------------------
REM  2. Comprobar pywebview en el entorno
REM ----------------------------------------------------------
echo [1/2] Comprobando interfaz Edge WebView2 (pywebview)...
"%PY%" -c "import webview" 2>nul
if errorlevel 1 (
    set "UV=%USERPROFILE%\.local\bin\uv.exe"
    if exist "!UV!" (
        "!UV!" pip install --python "%PY%" -q "pywebview==6.2.1"
    ) else (
        "%PY%" -m pip install -q "pywebview==6.2.1"
    )
    "%PY%" -c "import webview" 2>nul
    if errorlevel 1 (
        echo.
        echo   ERROR: no se pudo instalar pywebview.
        pause
        exit /b 1
    )
)
echo       Listo.
echo.

REM ----------------------------------------------------------
REM  3. Crear accesos directos en escritorio y menu Inicio
REM ----------------------------------------------------------
echo [2/2] Creando accesos directos de Destilario...
powershell -NoProfile -ExecutionPolicy Bypass -File "%AQUI%\crear_acceso.ps1"

if errorlevel 1 (
    echo       No se pudo crear el acceso directo automaticamente.
    echo       Puedes abrir la app con doble clic en Destilario.pyw
)

echo.
echo ==========================================================
echo   LISTO
echo.
echo   Tienes el icono "Destilario" en el escritorio y menu Inicio.
echo ==========================================================
echo.
pause
