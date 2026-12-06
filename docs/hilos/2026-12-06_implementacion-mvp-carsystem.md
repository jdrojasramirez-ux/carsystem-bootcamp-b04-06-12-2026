# Bitácora de hilo: Plan e inicio de implementación del MVP Carsystem

- **Fecha:** 2026-12-06
- **Proyecto / Workspace:** carysistem
- **Estado final:** En progreso

## 1. Objetivo de la sesión
Crear la skill global `documentar-hilo-md`, subir `carysistem` a GitHub, generar el diagrama Mermaid y plan de implementación del MVP local (`Python + FastAPI + SQLite + Power BI`) e iniciar su construcción en el workspace.

## 2. Decisiones tomadas
- Instalar `documentar-hilo-md` de forma global en `~/.gemini/config/skills/documentar-hilo-md/` y validarla con pruebas TDD por subagente.
- Conectar el repositorio local a `https://github.com/jdrojasramirez-ux/carsystem-bootcamp-b04-06-12-2026.git` usando `main` y autenticación Device Flow en Git Credential Manager.
- Blindar el repositorio con `.gitignore` excluyendo `.env`, `.venv/`, `*.db`, `*.MOV`, `*.mp4` y `.vscode/`, manteniendo `.env.example` versionable.
- Ejecutar la implementación del MVP directamente en el workspace (Opción A) siguiendo el plan de 5 tareas en `docs/superpowers/plans/2026-12-06-carsystem-mvp.md` con datos reales de `Carsystem_9_Bases_Datos/`.
- Agregar `pytest.ini` con `pythonpath = .` para que `.venv\Scripts\pytest.exe` resuelva módulos en la raíz del proyecto.

## 3. Archivos creados o modificados
| Archivo | Acción | Resumen del cambio |
| :--- | :--- | :--- |
| `~/.gemini/config/skills/documentar-hilo-md/SKILL.md` | Creado | Skill global para documentar hilos en Markdown con reglas de seguridad y formato fijo. |
| `~/.gemini/config/skills/documentar-hilo-md/plantilla-hilo.md` | Creado | Plantilla base de 6 secciones para bitácoras de hilo. |
| `docs/hilos/2026-12-06_skill-documentar-hilo-y-git.md` | Creado | Primera bitácora del hilo (creación de skill y configuración inicial de Git). |
| `.gitignore` | Creado | Exclusión de `.env`, `.venv/`, `__pycache__/`, `*.db`, `*.sqlite`, `*.MOV`, `*.mp4` y `.vscode/`. |
| `.env.example` | Creado | Plantilla sin secretos para `GEMINI_API_KEY`, `MAKE_WEBHOOK_URL`, `STAFF_PASSWORD` y `STAFF_SESSION_SECRET`. |
| `.env` | Creado | Archivo local (ignorado por Git) donde el usuario guardó su `GEMINI_API_KEY` (`[REDACTED]`). |
| `docs/superpowers/plans/2026-12-06-carsystem-mvp.md` | Creado | Plan de implementación TDD en 5 tareas alineado a `docs/superpowers/specs/2026-12-06-carsystem-mvp-design.md`. |
| `requirements.txt` | Creado | Dependencias Python (`fastapi`, `uvicorn[standard]`, `pydantic`, `python-dotenv`, `httpx`, `pytest`). |
| `csv/inventario.csv` | Creado | Semilla con los 12 SKUs reales (`FR-101` a `FI-602`) de `Carsystem_9_Bases_Datos/` más `INV-01`. |
| `app.py` | Creado | Base FastAPI + SQLite (`repuestos` y `solicitudes`), semilla idempotente, cabeceras de seguridad y `GET /health`. |
| `tests/test_db_seed.py` | Creado | Pruebas de semilla idempotente y cabeceras de seguridad en `/health`. |
| `pytest.ini` | Creado | Configuración `pythonpath = .` y `testpaths = tests`. |

## 4. Comandos y pruebas ejecutadas
```bash
# Verificación de Python 3.12 y creación de entorno virtual
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" --version
# Resultado: Python 3.12.10

& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" -m venv .venv
& ".venv\Scripts\python.exe" -m pip install -r requirements.txt
# Resultado: instalados fastapi 0.165.2, uvicorn 0.55.0, pydantic 2.14.4, python-dotenv 1.2.4, httpx 0.29.0, pytest 9.2.0

# Verificación Git (.env ignorado)
& "C:\Program Files\Git\cmd\git.exe" -C "c:\Users\PC\OneDrive\Documents\carysistem" status --ignored
# Resultado: .env en Ignored files; .gitignore y .env.example listos para commit

# Pruebas TDD Tarea 1
& ".venv\Scripts\pytest.exe" "tests\test_db_seed.py" -v
# Resultado parcial: test_seed_inventory_is_idempotent_and_preserves_updates PASSED; test_health_includes_security_headers se colgó y se canceló
```

## 5. Errores encontrados y solución
- **Error:** `git` no reconocido en PowerShell, `src refspec main does not match any` y `127.0.0.1 rechazó la conexión` al autenticar GitHub.
  - **Causa y arreglo:** Se recargó `$env:Path`, se renombró la rama con `git branch -M main` y se autenticó con `git credential-manager github login --device` antes de `git push -u origin main`.
- **Error:** `pip install` falló inicialmente con `getaddrinfo failed`.
  - **Causa y arreglo:** El sandbox no tiene salida a red; se ejecutó `pip install` con acceso de red y finalizó correctamente.
- **Error:** `ModuleNotFoundError: No module named 'app'` al ejecutar `.venv\Scripts\pytest.exe`.
  - **Causa y arreglo:** `pytest.exe` no agrega la raíz al `sys.path` por defecto; se creó `pytest.ini` con `pythonpath = .`.
- **Error:** `test_health_includes_security_headers` quedó colgado en `TestClient(create_app()).get("/health")` (con advertencia `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.`).
  - **Causa y arreglo:** Pendiente de depurar en el próximo hilo (verificar uso de `with TestClient(...)` / compatibilidad `starlette 1.10.0` + `httpx` o `httpx2` y cierre limpio de `lifespan`).

## 6. Siguientes pasos (para el próximo hilo)
- [ ] Resolver el bloqueo de `test_health_includes_security_headers` en `tests/test_db_seed.py` (probar `with TestClient(create_app()) as client:` o `httpx2` / `anyio` y confirmar Tarea 1 en verde).
- [ ] Implementar Tarea 2: `GET /api/catalogo`, `POST /api/solicitudes` con compuerta Ley 1581, fallbacks de Gemini/Make y rate limiting (`tests/test_public_api.py`).
- [ ] Implementar Tarea 3: autenticación Staff HMAC, gestión de solicitudes/inventario, `GET /api/kpis` y `GET /reporte` JSON/CSV (`tests/test_staff_and_reporte.py`).
- [ ] Implementar Tarea 4: frontend `index.html` anti-XSS con las 3 pestañas y ruta `GET /` (`tests/test_frontend_route.py`).
- [ ] Implementar Tarea 5: `iniciar.bat`, `docs/negocio.md` y verificación completa de `pytest` + arranque local de `uvicorn`.
- [ ] Hacer commit y `git push` de los avances verificando que `.env` y `carsystem.db` sigan ignorados.
