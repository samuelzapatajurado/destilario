@echo off
chcp 65001 >nul
setlocal disabledelayedexpansion
title Instalar Destilario

REM Destino del motor. Para usar otra carpeta, arrastrala encima de este .bat.
set "DEST=C:\Herramientas\mineru4"
if not "%~1"=="" set "DEST=%~1"

REM Versiones del motor: se instalan y se comprueban con esta misma lista.
set "PIEZAS=mineru[full]==4.4.6 torch==2.11.0 torchvision==0.26.0 pywebview==6.2.1"

set "AQUI=%~dp0"
set "VENV=%DEST%\.venv"
set "PY=%VENV%\Scripts\python.exe"
set "UV=%USERPROFILE%\.local\bin\uv.exe"
REM Los errores se miran con "%errorlevel%": "if errorlevel 1" no ve los codigos
REM negativos, que son los de un programa al que le falta una DLL.
set "PWSH=powershell -NoProfile -ExecutionPolicy Bypass"
REM Abierto desde PowerShell 7, este heredaria sus modulos, que no le sirven, y
REM no podria comprobar la firma de Microsoft. Vacia, usa los suyos.
set "PSModulePath="

echo ==========================================================
echo   INSTALAR DESTILARIO
echo   El motor quedara en: "%DEST%"
echo ==========================================================
echo.

REM Al abrir un .bat desde dentro del ZIP, Windows extrae solo ese archivo.
if not exist "%AQUI%Destilario.pyw" goto :sin_extraer
if not exist "%AQUI%destilario\nucleo.py" goto :sin_extraer
if not exist "%AQUI%crear_acceso.ps1" goto :sin_extraer
if not exist "%AQUI%preparar_windows.ps1" goto :sin_extraer
if not exist "%AQUI%herramientas\comprobar_motor.py" goto :sin_extraer

echo   Se hace una sola vez y descarga varios GB. No toca otros
echo   programas de Python que tengas. Deja esta ventana abierta
echo   hasta que diga "DESTILARIO QUEDO INSTALADO".
echo.
if not defined CI pause
echo.

REM ---------------------------------------------------------
echo [1/6] Piezas de Microsoft (Visual C++ y WebView2)...
REM ---------------------------------------------------------
%PWSH% -File "%AQUI%preparar_windows.ps1"
if not "%errorlevel%"=="0" goto :error_windows
echo.

REM ---------------------------------------------------------
echo [2/6] Instalador de Python (uv)...
REM ---------------------------------------------------------
if exist "%UV%" goto :uv_revisar
for /f "delims=" %%i in ('where uv 2^>nul') do set "UV=%%i"
if not exist "%UV%" goto :uv_bajar
:uv_revisar
REM Un uv antiguo no conoce --torch-backend: se reemplaza por uno al dia.
"%UV%" pip install --help 2>nul | findstr /c:"torch-backend" >nul
if not errorlevel 1 goto :uv_listo
:uv_bajar
echo       Descargando uv desde astral.sh...
set "UV=%USERPROFILE%\.local\bin\uv.exe"
set "UV_INSTALL_DIR=%USERPROFILE%\.local\bin"
%PWSH% -Command "irm https://astral.sh/uv/install.ps1 | iex"
if not exist "%UV%" goto :error_uv
:uv_listo
echo       Listo.
echo.

REM ---------------------------------------------------------
echo [3/6] Entorno propio con Python 3.12...
REM ---------------------------------------------------------
if not exist "%PY%" goto :venv_limpiar
echo       Ya hay un motor en esa carpeta. Comprobandolo...
call :comprobar
if not defined NIVEL goto :venv_preguntar
echo       Esta completo: se conserva.
echo.
goto :modelos

:venv_limpiar
if not exist "%VENV%" goto :venv_crear
:venv_preguntar
echo.
echo   Hay una instalacion incompleta o de otra version en:
echo   "%VENV%"
echo   Para seguir hay que BORRAR esa carpeta e instalar de nuevo.
echo.
set "OKBORRAR="
set /p "OKBORRAR=  Escribe SI y pulsa Enter para borrarla (otra cosa cancela): "
if /i not "%OKBORRAR%"=="SI" goto :cancelado
rmdir /s /q "%VENV%"
if exist "%VENV%" goto :error_borrar
:venv_crear
REM Python propio de uv, para no depender del que tenga (o quite) el usuario.
set "UV_PYTHON_PREFERENCE=only-managed"
if not exist "%DEST%" mkdir "%DEST%"
"%UV%" venv --python 3.12 "%VENV%"
if not "%errorlevel%"=="0" goto :error_venv
if not exist "%PY%" goto :error_venv
echo.

REM ---------------------------------------------------------
REM  Motor: MinerU 4, PyTorch (tarjeta NVIDIA o procesador) y ventana
REM ---------------------------------------------------------
set "TORCH_BACKEND=cpu"
where nvidia-smi >nul 2>&1
if not errorlevel 1 set "TORCH_BACKEND=cu128"
REM Para instalar sin tarjeta grafica aunque la haya: set DESTILARIO_SIN_GPU=1
if defined DESTILARIO_SIN_GPU set "TORCH_BACKEND=cpu"

echo [4/6] Motor de conversion (PyTorch: %TORCH_BACKEND%). Tarda varios minutos...
"%UV%" pip install --python "%PY%" --torch-backend=%TORCH_BACKEND% %PIEZAS%
if not "%errorlevel%"=="0" goto :error_motor
echo.

echo       Comprobando que el motor arranque...
call :comprobar
if not defined NIVEL goto :error_arranque
echo.

:modelos
REM ---------------------------------------------------------
REM  Modelos, junto al entorno
REM ---------------------------------------------------------
REM La app siempre usa los modelos "torch" (destilario\mineru_v4.py). Sin esta
REM linea, en un equipo sin tarjeta NVIDIA MinerU bajaria los ONNX y la app no
REM encontraria los suyos. Sin CUDA solo se usa la calidad liviana ("basic").
set "MINERU_MODEL_SMALL_BACKEND=torch"
set "MINERU_HOME=%DEST%\home"
set "HF_HOME=%DEST%\hf"
set "MINERU_MODEL_BASE_DIR=%DEST%\modelos"
setx HF_HUB_DISABLE_SYMLINKS 1 >nul
set "HF_HUB_DISABLE_SYMLINKS=1"
REM Sin el aviso en ingles que pide una cuenta de Hugging Face: no hace falta.
set "HF_HUB_VERBOSITY=error"
echo [5/6] Modelos de lectura (nivel %NIVEL%)...
"%PY%" -m mineru.kit.main models download --tier %NIVEL% --source huggingface
if not "%errorlevel%"=="0" goto :error_modelos
echo.

REM ---------------------------------------------------------
echo [6/6] Icono en el escritorio y en el menu Inicio...
REM ---------------------------------------------------------
%PWSH% -File "%AQUI%crear_acceso.ps1" -Callado
if not "%errorlevel%"=="0" goto :error_icono

echo.
echo ==========================================================
echo   DESTILARIO QUEDO INSTALADO
echo.
echo   Abrelo con el icono "Destilario" del escritorio.
echo   No muevas ni borres esta carpeta: el icono la usa.
echo ==========================================================
echo.
if not defined CI pause
exit /b 0

REM ---------------------------------------------------------
REM  Arranca el motor de verdad y, si esta bien, lo anota en motor.txt
REM ---------------------------------------------------------
:comprobar
set "NIVEL="
"%PY%" -X utf8 "%AQUI%herramientas\comprobar_motor.py" --anotar "%AQUI%motor.txt" %PIEZAS%
REM 0: con tarjeta NVIDIA. 3: bien, pero sin ella. Cualquier otro: fallo.
if "%errorlevel%"=="0" set "NIVEL=standard"
if "%errorlevel%"=="3" set "NIVEL=basic"
exit /b 0

REM =========================================================
REM  Salidas con error: dicen que paso y que hacer
REM =========================================================
:sin_extraer
echo   FALTAN ARCHIVOS junto a este instalador.
echo.
echo   Si lo abriste desde dentro del ZIP: cierra esta ventana, haz
echo   clic derecho sobre el ZIP, elige "Extraer todo" y abre
echo   instalar.bat en la carpeta que se crea.
goto :fallo

:error_windows
echo.
echo   No se pudo preparar Windows. Lee el mensaje de arriba.
goto :fallo

:error_uv
echo.
echo   No se pudo descargar uv. Revisa tu conexion a internet.
goto :fallo

:error_borrar
echo.
echo   No se pudo borrar la carpeta. Cierra Destilario y vuelve a intentarlo.
goto :fallo

:error_venv
echo.
echo   No se pudo crear el entorno de Python. Lee el mensaje de arriba.
goto :fallo

:error_motor
echo.
echo   No se pudo instalar el motor. Lee el mensaje de arriba.
echo   Suele ser la conexion a internet o falta de espacio en el disco.
goto :fallo

:error_arranque
echo.
echo   El motor se instalo, pero no arranca. Lee el mensaje de arriba.
goto :fallo

:error_modelos
echo.
echo   No se pudieron descargar los modelos. Revisa tu conexion a internet.
goto :fallo

:error_icono
echo.
echo   El motor quedo listo, pero no se pudo crear el icono.
echo   Mientras tanto puedes abrir la app con doble clic en Destilario.pyw
goto :fallo

:cancelado
echo.
echo   Cancelado. No se borro nada.
goto :fallo

:fallo
echo.
echo ==========================================================
echo   DESTILARIO NO QUEDO INSTALADO
echo.
echo   Corrige lo anterior y vuelve a abrir instalar.bat. Lo que
echo   ya se descargo se aprovecha.
echo ==========================================================
echo.
if not defined CI pause
exit /b 1
