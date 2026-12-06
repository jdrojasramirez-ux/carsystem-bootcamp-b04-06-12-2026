# Carsystem MVP Local Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implementar el MVP local completo de Carsystem ($0 USD, arranque en 1 comando) con FastAPI, SQLite, frontend en `index.html`, los 8 controles de seguridad, integración resiliente con Gemini/Make y feed para Power BI Desktop.

**Architecture:** Un backend unificado en `app.py` (FastAPI + `sqlite3` parametrizado en `carsystem.db`) sirve la SPA estática `index.html`, los endpoints públicos (`/api/catalogo`, `/api/solicitudes`), el panel protegido Staff (`/api/staff/*` con cookie `HttpOnly` firmada con HMAC) y el endpoint analítico `/reporte` (JSON o CSV) para Power BI. La semilla inicial `csv/inventario.csv` deriva de los 12 SKUs reales en `Carsystem_9_Bases_Datos/` más `INV-01`, y `iniciar.bat` automatiza `.venv`, dependencias, semilla idempotente y arranque de `uvicorn`.

**Tech Stack:** Python 3.12, FastAPI, Uvicorn, Pydantic v2, SQLite (`sqlite3`), python-dotenv, httpx, pytest + FastAPI TestClient, HTML/CSS/JS puro.

**Spec:** [2026-12-06-carsystem-mvp-design.md](file:///c:/Users/PC/OneDrive/Documents/carysistem/docs/superpowers/specs/2026-12-06-carsystem-mvp-design.md)

## Global Constraints

- Costo $0 USD y ejecución 100 % local en 1 comando (`iniciar.bat`), sin Next.js, Vercel, Supabase, n8n ni bot de Telegram.
- Python 3.12 (`$env:LOCALAPPDATA\Programs\Python\Python312\python.exe` en esta máquina hasta reiniciar sesión de terminal).
- Exactamente los 4 archivos técnicos principales (`iniciar.bat`, `requirements.txt`, `app.py`, `index.html`) más `csv/inventario.csv`, `docs/negocio.md` y pruebas en `tests/`.
- 8 controles de seguridad obligatorios: (1) secretos fuera del código/Git (`.env`), (2) SQL 100 % parametrizado, (3) compuerta Ley 1581 en backend (`400 Bad Request` si no se acepta + timestamp), (4) validación Pydantic (`422` en datos inválidos), (5) auth Staff con `hmac.compare_digest` + cookie `HttpOnly`/`SameSite=Lax` firmada HMAC, (6) anti-XSS (`textContent` / escape) + cabeceras (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`), (7) rate limiting en memoria en `POST /api/solicitudes` y `POST /api/staff/login`, (8) errores sin *stack traces* ni secretos.
- Nunca afirmar que Gemini es open source ni inventar cifras Q3 en `docs/negocio.md`.

## Review Focus

- **Semilla idempotente tras ediciones Staff:** si `carsystem.db` ya tiene cambios de stock hechos desde Bandeja Staff, volver a arrancar `iniciar.bat` o `seed_inventory_from_csv()` no debe sobrescribir ni duplicar filas existentes (`INSERT OR IGNORE` por `referencia`).
- **Compuerta Ley 1581 bajo manipulación directa de API:** enviar `ley_1581_aceptada: false` o omitir el campo a `POST /api/solicitudes` debe retornar `400` o `422` sin insertar fila ni disparar Gemini/Make.
- **Fallos o ausencia de Gemini / Make:** si `GEMINI_API_KEY` está vacía, es placeholder o la API falla/timeout, `POST /api/solicitudes` debe devolver `201` con una pre-cotización determinística basada en el inventario real; si `MAKE_WEBHOOK_URL` está vacía o falla, debe registrar `make_estado` (`omitido` / `error_local`) sin bloquear al cliente.
- **Cookie Staff falsificada o expirada y rate limiting:** una cookie manipulada debe recibir `401 Unauthorized`; exceder el umbral en `POST /api/staff/login` o `POST /api/solicitudes` debe responder `429 Too Many Requests` sin filtrar detalles internos.
- **Payload XSS en catálogo o solicitudes:** nombres/notas con `<script>alert(1)</script>` almacenados en SQLite deben renderizarse en `index.html` únicamente vía `textContent` / creación segura de nodos DOM, nunca `innerHTML` sin escape.

---

### Task 1: Dependencias, CSV semilla real, esquema SQLite e inicialización idempotente

**Files:**
- Create: `requirements.txt`
- Create: `csv/inventario.csv`
- Create: `app.py` (esquema SQLite, configuración desde `.env`, carga idempotente de CSV, cabeceras de seguridad y `GET /health`)
- Test: `tests/test_db_seed.py`

**Interfaces:**
- Consumes: `.env` (`GEMINI_API_KEY`, `MAKE_WEBHOOK_URL`, `STAFF_PASSWORD`, `STAFF_SESSION_SECRET`, opcional `CARSYSTEM_DB_PATH` para pruebas), `csv/inventario.csv`.
- Produces: `init_db(db_path: str | None = None) -> None`, `seed_inventory_from_csv(csv_path: str | Path, db_path: str | None = None) -> int`, `get_connection(db_path: str | None = None) -> sqlite3.Connection`, `create_app(...) -> FastAPI` y variable `app: FastAPI`, `GET /health`.

- [ ] **Step 1: Crear `requirements.txt` y `csv/inventario.csv`**
  - `requirements.txt` con `fastapi`, `uvicorn[standard]`, `pydantic`, `python-dotenv`, `httpx`, `pytest`.
  - `csv/inventario.csv` con las columnas `referencia,nombre,marca_vehiculo,modelo_vehiculo,anio_desde,anio_hasta,stock,precio_particular,precio_taller`, cargando los 12 SKUs reales (`FR-101` a `FI-602` usando stock físico y precios de `Carsystem_9_Bases_Datos/inventario.csv` y `productos.csv`) más `INV-01`.

- [ ] **Step 2: Escribir las pruebas fallidas en `tests/test_db_seed.py`**

```python
def test_seed_inventory_is_idempotent_and_preserves_updates(tmp_path, monkeypatch):
    db_file = tmp_path / "test.db"
    monkeypatch.setenv("CARSYSTEM_DB_PATH", str(db_file))
    from app import init_db, seed_inventory_from_csv, get_connection
    init_db()
    inserted_first = seed_inventory_from_csv("csv/inventario.csv")
    assert inserted_first == 13
    with get_connection() as conn:
        conn.execute("UPDATE repuestos SET stock = 99 WHERE referencia = 'FR-101'")
    inserted_second = seed_inventory_from_csv("csv/inventario.csv")
    assert inserted_second == 0
    with get_connection() as conn:
        row = conn.execute("SELECT stock FROM repuestos WHERE referencia = 'FR-101'").fetchone()
    assert row["stock"] == 99

def test_health_includes_security_headers(tmp_path, monkeypatch):
    monkeypatch.setenv("CARSYSTEM_DB_PATH", str(tmp_path / "test.db"))
    from fastapi.testclient import TestClient
    from app import create_app
    client = TestClient(create_app())
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    assert res.headers["X-Frame-Options"] == "DENY"
    assert "Referrer-Policy" in res.headers
```

- [ ] **Step 3: Ejecutar las pruebas para confirmar que fallan (RED)**
  - Run: `pytest tests/test_db_seed.py -v`
  - Expected: FAIL (`ModuleNotFoundError: No module named 'app'`)

- [ ] **Step 4: Implementar la base de `app.py` (configuración, tablas `repuestos` y `solicitudes`, `seed_inventory_from_csv`, middleware de cabeceras y `GET /health`)**
  - Usar `sqlite3` con `row_factory = sqlite3.Row` y consultas 100 % parametrizadas.
  - Middleware HTTP que agregue `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin` y manejador global de excepciones que no filtre *stack traces* ni secretos.

- [ ] **Step 5: Ejecutar pruebas y confirmar que pasan (GREEN)**
  - Run: `pytest tests/test_db_seed.py -v`
  - Expected: PASS (`2 passed`)

- [ ] **Step 6: Commit**
  - `git add requirements.txt csv/inventario.csv app.py tests/test_db_seed.py`
  - `git commit -m "feat: base fastapi, esquema sqlite y semilla de inventario"`

---

### Task 2: Catálogo público, compuerta Ley 1581, solicitudes con Gemini/Make fallbacks y rate limiting

**Files:**
- Modify: `app.py`
- Test: `tests/test_public_api.py`

**Interfaces:**
- Consumes: `get_connection`, `create_app`, variables `GEMINI_API_KEY`, `MAKE_WEBHOOK_URL` desde Task 1.
- Produces: `GET /api/catalogo` (`q`, `marca`, `disponible`), `POST /api/solicitudes`, `generate_quote_reply(solicitud: dict, repuesto: dict | None) -> str`, `notify_make_webhook(payload: dict) -> str`, `InMemoryRateLimiter`.

- [ ] **Step 1: Escribir pruebas en `tests/test_public_api.py`**
  - `test_catalogo_filters_by_query_marca_and_stock`
  - `test_solicitud_rejects_without_ley_1581` (`ley_1581_aceptada=False` -> `400`, 0 filas en `solicitudes`)
  - `test_solicitud_rejects_invalid_pydantic_payload` (cantidad `<= 0` o campos faltantes -> `422`)
  - `test_solicitud_succeeds_with_local_fallback_when_gemini_and_make_missing` (`201`, `ley_1581_fecha` persistida, `respuesta_ia` con precio real, `make_estado == "omitido"`)
  - `test_solicitudes_rate_limiting_returns_429` (20 req/min por IP; la petición 21 retorna `429`)

- [ ] **Step 2: Ejecutar para verificar fallo (RED)**
  - Run: `pytest tests/test_public_api.py -v`
  - Expected: FAIL (`404 Not Found` en rutas aún no implementadas)

- [ ] **Step 3: Implementar `GET /api/catalogo`, `POST /api/solicitudes`, `generate_quote_reply`, `notify_make_webhook` y `InMemoryRateLimiter` en `app.py`**
  - Si `GEMINI_API_KEY` está vacía o empieza con `PEGA_AQUI` / `tu_clave`, usar fallback determinístico sin llamada de red; si hay clave real y falla la petición HTTP a Gemini (`httpx`, timeout corto), capturar error sin exponer la clave y devolver fallback determinístico.
  - Si `MAKE_WEBHOOK_URL` está vacía, retornar `make_estado = "omitido"`; si falla el envío HTTP, retornar `"error_local"` sin fallar el `POST`.

- [ ] **Step 4: Ejecutar pruebas y confirmar que pasan (GREEN)**
  - Run: `pytest tests/test_public_api.py -v`
  - Expected: PASS (`5 passed`)

- [ ] **Step 5: Commit**
  - `git add app.py tests/test_public_api.py`
  - `git commit -m "feat: catalogo, solicitudes con ley 1581, fallbacks ia/make y rate limit"`

---

### Task 3: Autenticación Staff (HMAC), bandeja administrativa, inventario, KPIs y `/reporte`

**Files:**
- Modify: `app.py`
- Test: `tests/test_staff_and_reporte.py`

**Interfaces:**
- Consumes: `get_connection`, `InMemoryRateLimiter`, `STAFF_PASSWORD`, `STAFF_SESSION_SECRET` desde Tasks 1–2.
- Produces: `POST /api/staff/login`, `POST /api/staff/logout`, `GET /api/staff/solicitudes`, `PATCH /api/staff/solicitudes/{id}`, `POST /api/staff/inventario`, `PATCH /api/staff/inventario/{id}`, `GET /api/kpis`, `GET /reporte` (`format=json|csv`).

- [ ] **Step 1: Escribir pruebas en `tests/test_staff_and_reporte.py`**
  - `test_staff_endpoints_require_valid_signed_cookie` (sin cookie o con cookie manipulada -> `401`)
  - `test_staff_login_rate_limiting_and_constant_time_check` (clave errónea -> `401`, tras 10 intentos -> `429`)
  - `test_staff_can_update_solicitud_estado_and_inventory` (login -> cookie `HttpOnly` `SameSite=Lax` -> `PATCH /api/staff/solicitudes/{id}` a `confirmada` -> `POST`/`PATCH /api/staff/inventario`)
  - `test_kpis_and_reporte_json_and_csv_for_power_bi` (`GET /api/kpis` incluye línea base vs meta; `GET /reporte` devuelve JSON tabular y `?format=csv` devuelve `text/csv` con encabezados planos)

- [ ] **Step 2: Ejecutar para verificar fallo (RED)**
  - Run: `pytest tests/test_staff_and_reporte.py -v`
  - Expected: FAIL (`404 Not Found`)

- [ ] **Step 3: Implementar autenticación HMAC (`hmac.compare_digest`, token firmado `exp|sig`), endpoints `/api/staff/*`, `/api/kpis` y `/reporte` en `app.py`**
  - Validar estados permitidos (`pendiente`, `contactado`, `confirmada`, `cancelada`) y `stock >= 0`.
  - Definir metas y líneas base explícitas en `/api/kpis` y columnas planas consistentes en `/reporte` para consumo directo en Power BI Desktop.

- [ ] **Step 4: Ejecutar pruebas y confirmar que pasan (GREEN)**
  - Run: `pytest tests/test_staff_and_reporte.py -v`
  - Expected: PASS (`4 passed`)

- [ ] **Step 5: Commit**
  - `git add app.py tests/test_staff_and_reporte.py`
  - `git commit -m "feat: autenticacion staff hmac, gestion, kpis y endpoint reporte"`

---

### Task 4: Frontend en un archivo (`index.html`) y verificación integral

**Files:**
- Create: `index.html`
- Modify: `app.py` (`GET /` sirviendo `index.html`)
- Test: `tests/test_frontend_route.py`

**Interfaces:**
- Consumes: Todos los endpoints REST de `app.py` (`/api/catalogo`, `/api/solicitudes`, `/api/staff/*`, `/api/kpis`, `/reporte?format=csv`).
- Produces: `index.html` (pestañas Catálogo, Solicitar cotización con checkbox Ley 1581, Bandeja Staff) y ruta `GET /` en `app.py`.

- [ ] **Step 1: Escribir prueba en `tests/test_frontend_route.py`**
  - `test_root_serves_index_html_with_required_tabs_and_no_unsafe_innerhtml`:
    - `GET /` devuelve `200`, `text/html`.
    - Contiene pestañas/secciones de `Catálogo`, `Solicitar cotización` (con checkbox Ley 1581) y `Bandeja Staff`.
    - Verifica que el JS incluido no use `innerHTML` con datos de usuario (usa `textContent` / `createElement`).

- [ ] **Step 2: Ejecutar para verificar fallo (RED)**
  - Run: `pytest tests/test_frontend_route.py -v`
  - Expected: FAIL

- [ ] **Step 3: Crear `index.html` y conectar `GET /` en `app.py`**
  - CSS limpio embebido, diseño responsive de alto contraste, tres pestañas claras (`Catálogo`, `Solicitar cotización`, `Bandeja Staff`), renderizado seguro con DOM API (`document.createElement` + `textContent`) y botón/enlace directo a `/reporte?format=csv`.

- [ ] **Step 4: Ejecutar toda la suite de pruebas (GREEN)**
  - Run: `pytest -v`
  - Expected: PASS (todas las pruebas pasando)

- [ ] **Step 5: Commit**
  - `git add index.html app.py tests/test_frontend_route.py`
  - `git commit -m "feat: interfaz web index.html segura contra xss"`

---

### Task 5: Arranque en 1 comando (`iniciar.bat`) y documentación de negocio (`docs/negocio.md`)

**Files:**
- Create: `iniciar.bat`
- Create: `docs/negocio.md`

**Interfaces:**
- Consumes: `requirements.txt`, `csv/inventario.csv`, `app.py`, `.env`.
- Produces: `iniciar.bat` (detecta Python 3.12 en `PATH` o `%LOCALAPPDATA%\Programs\Python\Python312\python.exe`, crea `.venv`, instala deps, ejecuta semilla idempotente y levanta `uvicorn app:app --host 127.0.0.1 --port 8000`), `docs/negocio.md` (arquitectura honesta aclarando Gemini API propietario, 8 controles de seguridad, KPIs base vs meta, guía rápida Power BI Desktop y marcadores para cifras de NotebookLM / enlaces Canva).

- [ ] **Step 1: Crear `iniciar.bat` y `docs/negocio.md`**

- [ ] **Step 2: Verificar arranque real en entorno local (creando `.venv`, ejecutando `pytest -v` dentro de `.venv` y probando `GET /health` + `GET /reporte` en vivo)**
  - Run: crear `.venv` con `Python312\python.exe`, instalar `requirements.txt`, ejecutar `.venv\Scripts\pytest.exe -v` y probar `uvicorn` en el mismo comando con `Invoke-WebRequest` a `/health` y `/reporte`.
  - Expected: `pytest` 100 % PASS y `/health` devuelve `200 {"status": "ok"}`.

- [ ] **Step 3: Commit**
  - `git add iniciar.bat docs/negocio.md`
  - `git commit -m "feat: arranque en 1 comando iniciar.bat y docs/negocio.md"`
