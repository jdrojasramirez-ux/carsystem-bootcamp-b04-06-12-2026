@echo off
setlocal enabledelayedexpansion

echo ========================================================
echo   CARSYSTEM MVP LOCAL - Arranque en 1 Comando ($0 USD)
echo ========================================================

cd /d "%~dp0"

set "PYTHON_CMD="
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    set "PYTHON_CMD=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
) else (
    for /f "delims=" %%P in ('where python 2^>nul') do (
        echo "%%P" | findstr /i "WindowsApps" >nul
        if errorlevel 1 (
            if not defined PYTHON_CMD set "PYTHON_CMD=%%P"
        )
    )
)

if not defined PYTHON_CMD (
    echo [ERROR] No se encontro Python 3.12 instalado.
    echo Instala Python 3.12 con: winget install Python.Python.3.12
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/4] Creando entorno virtual .venv...
    "%PYTHON_CMD%" -m venv .venv
    if errorlevel 1 (
        echo [ERROR] No se pudo crear .venv.
        pause
        exit /b 1
    )
) else (
    echo [1/4] Entorno virtual .venv detectado.
)

if not exist ".venv\Scripts\uvicorn.exe" (
    echo [2/4] Instalando dependencias desde requirements.txt...
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [ERROR] Fallo la instalacion de dependencias.
        pause
        exit /b 1
    )
) else (
    echo [2/4] Dependencias ya instaladas en .venv.
)

if not exist ".env" (
    if exist ".env.example" (
        echo [AVISO] No existe .env. Copia .env.example a .env para configurar GEMINI_API_KEY y STAFF_PASSWORD.
    )
)

echo [3/4] Inicializando SQLite (carsystem.db) y cargando semilla idempotente...
".venv\Scripts\python.exe" -c "from app import init_db, seed_inventory_from_csv; init_db(); n = seed_inventory_from_csv(); print(f'Base lista. Nuevos SKUs insertados: {n}')"
if errorlevel 1 (
    echo [ERROR] Fallo la inicializacion de la base de datos.
    pause
    exit /b 1
)

echo [4/4] Iniciando servidor Carsystem en http://127.0.0.1:8000 ...
echo       Documentacion API: http://127.0.0.1:8000/docs
echo       Feed Power BI CSV: http://127.0.0.1:8000/reporte?format=csv
echo       Presiona Ctrl+C para detener el servidor.
echo.

".venv\Scripts\uvicorn.exe" app:app --host 127.0.0.1 --port 8000
endlocal
