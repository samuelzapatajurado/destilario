@echo off
chcp 65001 >nul
title Destilario - Documentos a Markdown (consola)

set "SCRIPT=%~dp0convertir.py"

REM Ubicacion por defecto del motor...
set "PY=C:\Herramientas\mineru4\.venv\Scripts\python.exe"

REM ...salvo que el instalador haya anotado otra en motor.txt
if exist "%~dp0motor.txt" (
    for /f "usebackq delims=" %%i in ("%~dp0motor.txt") do set "PY=%%i"
)

if not exist "%PY%" (
    echo.
    echo   No encuentro el entorno del motor en:
    echo   %PY%
    echo.
    echo   Ejecuta primero instalar_motor.bat
    echo.
    pause
    exit /b 1
)

if "%~1"=="" (
    "%PY%" "%SCRIPT%"
) else (
    "%PY%" "%SCRIPT%" "%~1"
)

if errorlevel 1 pause
