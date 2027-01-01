@echo off
cd /d "%~dp0"
setlocal
set "PSModulePath="
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0crear_acceso.ps1"
