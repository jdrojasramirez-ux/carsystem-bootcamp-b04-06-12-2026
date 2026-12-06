# Diseño: Carsystem MVP Local (Python + FastAPI + SQLite + Power BI)

**Fecha:** 2026-12-06  
**Basado en:** `readme.md.txt`, `mermaid propuesto.jpeg`, `Retroalimentacion BootCamp Carsystem - Domingo B-05.pdf` y esquema de `carsystem-crm`.

## 1. Intención y Por Qué
Construir el MVP local de **Carsystem** ($0 USD, arranque en 1 comando) siguiendo exactamente el mapa de `mermaid propuesto.jpeg` y `readme.md.txt`, corrigiendo al mismo tiempo las brechas señaladas por el jurado en Mesa B-05 (3,48/5,0):
- Controles explícitos de seguridad y protección de datos personales (**compuerta Ley 1581**).
- KPIs de conversión, inventario y tiempos con **línea base y meta** (y feed directo para **Power BI Desktop** en `GET /reporte`).
- Documentación de negocio honesta (`docs/negocio.md`, aclarando que Gemini es un modelo propietario vía API, no open source).

## 2. Alcance, No-Objetivos y Anti-Objetivos

### Objetivos (En alcance)
1. **Arranque en 1 comando (`iniciar.bat`):** crea entorno virtual `.venv` si no existe, instala `requirements.txt`, carga el inventario inicial desde `csv/` hacia `carsystem.db` (si está vacío o mediante carga idempotente) y levanta `uvicorn app:app`.
2. **Backend unificado (`app.py` con FastAPI + SQLite):**
   - Catálogo público con búsqueda y filtros (`GET /api/catalogo`).
   - Registro de solicitudes/cotizaciones con compuerta obligatoria Ley 1581 (`POST /api/solicitudes`).
   - Integración con **Gemini API** (`GEMINI_API_KEY` en `.env`) desde el servidor para redactar una pre-cotización/respuesta sugerida usando el inventario real; si no hay clave configurada, genera una pre-cotización determinística local sin fallar.
   - Integración con **Make** (`MAKE_WEBHOOK_URL` en `.env`) mediante envío HTTP al recibir solicitudes o alertas de stock/ROAS; si no hay URL configurada, registra el evento localmente sin bloquear al usuario.
   - Bandeja de Staff autenticada para listar solicitudes, cambiar estado (`pendiente`, `contactado`, `confirmada`, `cancelada`) y gestionar inventario.
   - Endpoint **`GET /reporte`** optimizado para **Power BI Desktop** (JSON tabular plano o `?format=csv`) con métricas de solicitudes, inventario, conversión y alertas.
3. **Frontend limpio en un archivo (`index.html`):**
   - Pestaña **Catálogo**: búsqueda por nombre/referencia y filtros por marca/modelo/disponibilidad.
   - Pestaña **Solicitar cotización**: formulario validado con checkbox obligatorio de autorización de tratamiento de datos (Ley 1581).
   - Pestaña **Bandeja Staff**: login administrativo, gestión de estados de cotizaciones, alta/edición rápida de inventario y resumen de KPIs (línea base vs. meta).
4. **8 controles de seguridad:**
   1. Secretos fuera del código y de Git (`.env`, `.env.example`, `.gitignore`).
   2. Consultas SQL 100 % parametrizadas en `sqlite3` (anti-SQLi).
   3. Compuerta Ley 1581 validada en backend (`400 Bad Request` si no se acepta) con registro de fecha/hora de consentimiento.
   4. Validación estricta de esquemas y límites con Pydantic (`422` en datos inválidos).
   5. Autenticación Staff con contraseña en `.env` (hash/comparación en tiempo constante `hmac.compare_digest` y cookie `HttpOnly`/`SameSite=Lax` firmada con HMAC).
   6. Protección XSS en `index.html` (`textContent` / escape HTML estricto) + cabeceras HTTP de seguridad (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`).
   7. Rate limiting en memoria para `POST /api/solicitudes` y `POST /api/staff/login`.
   8. Manejo seguro de errores (sin filtrar *stack traces* ni secretos en respuestas HTTP).
5. **Datos semilla y docs:** `csv/inventario.csv` con 12 SKUs iniciales + `INV-01` compatibles con el esquema previo de Carsystem, más `docs/negocio.md` (plantilla verificable con espacios marcados para cifras de NotebookLM y enlaces de Canva/GitHub).

### No-Objetivos (Fuera de alcance)
- Sin Next.js, Vercel, Supabase ni n8n en este MVP.
- Sin bot de Telegram (se retoma el esquema exacto del Mermaid con Make + Web; puede añadirse luego si se requiere).
- Sin generación automática del archivo binario `.pbix` desde código (se entrega `GET /reporte` + guía breve para conectarlo en Power BI Desktop).

### Anti-Objetivos
- Nunca subir `.env` ni `carsystem.db` con datos sensibles a GitHub.
- Nunca inventar cifras financieras/Q3 en `docs/negocio.md` (se dejan marcadores claros para validar en NotebookLM).
- Nunca afirmar que Gemini es open source.

## 3. Enfoques Considerados
1. **Mejorar `carsystem-crm` (HTML/JS + Supabase + n8n):** descartado por el usuario para priorizar una arquitectura 100 % Python local de $0 USD.
2. **Python estándar puro (`http.server` + `sqlite3` sin `pip`):** descartado frente a FastAPI para respetar `readme.md.txt` y `mermaid propuesto.jpeg`, obtener validación Pydantic automática y documentación `/docs` lista para la sustentación.
3. **Enfoque elegido — Esquema de 4 archivos técnicos del Mermaid (`iniciar.bat`, `requirements.txt`, `app.py`, `index.html`) + `csv/` + `docs/`:** cumple el 100 % del diagrama propuesto, es fácil de copiar/mantener y concentra la lógica en un backend auditable.

## 4. Restricciones y Hallazgos del Entorno
- **Python no está instalado actualmente en el equipo** (solo el stub de Microsoft Store). Antes o durante la ejecución será necesario instalar Python 3.11/3.12 (por ejemplo vía `winget install Python.Python.3.12`) para poder correr pruebas e `iniciar.bat`.
- **No hay CSVs oficiales del expediente en la carpeta todavía**; usaremos el mismo esquema de columnas de `carsystem-crm/supabase/ejemplo_inventario.csv` (`referencia,nombre,marca_vehiculo,modelo_vehiculo,anio_desde,anio_hasta,stock,precio_particular,precio_taller`) con 12 SKUs de repuestos automotrices + `INV-01` fácilmente reemplazables.

## 5. Arquitectura y Modelo de Datos (`carsystem.db`)

### Tablas SQLite
- **`repuestos`**: `id` (PK), `referencia` (UNIQUE, e.g. `INV-01`..`INV-12` o SKUs), `nombre`, `marca_vehiculo`, `modelo_vehiculo`, `anio_desde`, `anio_hasta`, `stock` (INTEGER >= 0), `precio_particular` (REAL), `precio_taller` (REAL), `updated_at`.
- **`solicitudes`**: `id` (PK), `nombre`, `telefono`, `email`, `tipo_cliente` (`particular` | `taller`), `referencia_repuesto`, `repuesto_solicitado`, `marca_vehiculo`, `modelo_vehiculo`, `anio_vehiculo`, `cantidad`, `notas`, `ley_1581_aceptada` (INTEGER 1), `ley_1581_fecha`, `estado` (`pendiente` | `contactado` | `confirmada` | `cancelada`), `respuesta_ia`, `make_estado`, `created_at`.

### Endpoints principales en `app.py`
- `GET /` — Sirve `index.html`.
- `GET /health` — Estado del servicio y conteo básico sin secretos.
- `GET /api/catalogo` — Filtros por `q`, `marca`, `disponible`.
- `POST /api/solicitudes` — Valida datos + Ley 1581, busca coincidencia en `repuestos`, genera borrador con Gemini (o fallback local), guarda en SQLite y notifica a Make (no bloqueante).
- `POST /api/staff/login` y `POST /api/staff/logout` — Sesión Staff con cookie `HttpOnly`.
- `GET /api/staff/solicitudes`, `PATCH /api/staff/solicitudes/{id}` — Bandeja Staff protegida.
- `POST /api/staff/inventario`, `PATCH /api/staff/inventario/{id}` — Gestión de stock protegida.
- `GET /api/kpis` — KPIs en vivo para la web (total, pendientes, confirmadas, conversión %, sin stock, línea base vs. meta).
- `GET /reporte` — Dataset plano JSON (o `?format=csv`) para **Power BI Desktop**, combinando solicitudes, resumen por SKU y métricas KPI.

## 6. Decisiones que quedan para el constructor
- Diseño visual y responsive de `index.html` (CSS limpio embebido o inline sin frameworks externos pesados, con alto contraste, tablas claras y estados visibles).
- Umbrales exactos de rate limiting (p. ej. 20 req/min en solicitudes y 10 req/min en login por IP).
- Estructura exacta de pruebas automatizadas (`tests/test_app.py` con `pytest` y `TestClient`) cubriendo flujo completo, los 8 controles de seguridad y `/reporte`.
