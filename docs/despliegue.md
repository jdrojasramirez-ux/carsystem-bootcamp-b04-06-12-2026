# Despliegue y Seguridad — Carsystem MVP Local

**Fecha:** 2026-12-06  
**Modalidad elegida:** Ejecución **100 % local en un solo comando (`iniciar.bat`)**, costo **\$0 USD**.

---

## 1. Dónde quedó el MVP y por qué se eligió esta modalidad

El MVP se ejecuta localmente en Windows con **Python 3.12 + FastAPI + SQLite + Power BI Desktop** (`http://127.0.0.1:8000`).

**Motivos de la decisión (alineados a `guia-avanzado.pdf`):**
1. **Costo \$0 USD garantizado:** sin tarjeta de crédito ni cuotas cloud.
2. **Reproducibilidad en 1 comando:** cualquier jurado puede clonar el repositorio, configurar `.env` a partir de `.env.example` y ejecutar `iniciar.bat` para crear `.venv`, instalar `requirements.txt`, sembrar `csv/inventario.csv` en `carsystem.db` y levantar el servidor.
3. **Aislamiento de secretos y base de datos:** ni la API, ni `.env`, ni `carsystem.db` se exponen en el navegador ni en GitHub.

---

## 2. Cómo se entra y se prueba

1. Copia `.env.example` a `.env` y define tus claves locales (`GEMINI_API_KEY`, `STAFF_PASSWORD`, `ASESOR_PASSWORD`, `STAFF_SESSION_SECRET`, opcional `MAKE_WEBHOOK_URL`).
2. Ejecuta `iniciar.bat` (doble clic o desde PowerShell: `.\iniciar.bat`).
3. Abre en el navegador:
   - **Aplicación web:** `http://127.0.0.1:8000` (o con campaña: `http://127.0.0.1:8000/?c=WA-CMP01`)
   - **Documentación interactiva API:** `http://127.0.0.1:8000/docs`
   - **Health check:** `http://127.0.0.1:8000/health`
   - **Feed Power BI Desktop (CSV):** `http://127.0.0.1:8000/reporte?format=csv`
4. **Roles de prueba:**
   - `gerencia`: acceso completo (bandeja, stock, cambio de precios, auditoría y respaldo SQLite).
   - `asesor`: gestión de solicitudes y stock; **bloqueado (`403 Forbidden`)** para cambiar precios o crear SKUs.
   *(Las contraseñas de prueba se entregan en el formulario docente y se configuran en `.env`, nunca en el repositorio).*

---

## 3. Evidencia de los 8 Controles de Seguridad (`guia-avanzado.pdf`, Sección 4)

| # | Control exigido | Implementación y evidencia verificable |
| :---: | :--- | :--- |
| 1 | **Autenticación con hash** | Tabla `usuarios` en SQLite con `PBKDF2-HMAC-SHA256` (120 000 iteraciones + sal aleatoria por usuario) y cookie `HttpOnly` + `SameSite=Lax` firmada con HMAC. Verificado en `tests/test_seguridad_avanzada.py`. |
| 2 | **Rol verificado en la API (solo gerencia cambia precios)** | Dependencias `require_staff` y `require_gerencia` en `app.py`; `PATCH /api/staff/inventario/{id}` devuelve `403 Forbidden` si `asesor` intenta cambiar `precio_particular` o `precio_taller`. |
| 3 | **Validación y consultas parametrizadas** | Modelos Pydantic v2 (`422`), compuerta Ley 1581 en backend (`400`) y 100 % consultas SQL parametrizadas con `?` en `sqlite3`. |
| 4 | **Claves en variables de entorno** | `.env` ignorado en `.gitignore`; solo se versiona `.env.example` sin secretos. |
| 5 | **Solo datos del caso** | `csv/inventario.csv` cargado únicamente con los 12 SKUs reales del expediente (`FR-101` a `FI-602`) + `INV-01`. |
| 6 | **Usuario y hora de cada cambio** | Tabla `auditoria` registra automáticamente `usuario`, `rol`, `accion`, `entidad`, `entidad_id`, `detalle` y `created_at` (UTC) en cada operación Staff; visible en `GET /api/staff/auditoria` y en la Bandeja Staff. |
| 7 | **Respaldo y restauración de SQLite** | API `POST /api/staff/backup` (solo `gerencia`) y CLI `scripts/respaldo_sqlite.py` usando `sqlite3.Connection.backup()`. Verificado en `test_sqlite_backup_and_restore_roundtrip`. |
| 8 | **Clave de Gemini solo en la API y el asesor confirma** | `GEMINI_API_KEY` se usa exclusivamente en el servidor vía encabezado `x-goog-api-key` con fallback local determinístico; la IA nunca modifica precios ni confirma ventas sin acción del asesor. |

---

## 4. Respaldo y Restauración de `carsystem.db`

Desde PowerShell en la raíz del proyecto:

```powershell
# Crear respaldo consistente en backups/
.venv\Scripts\python.exe scripts\respaldo_sqlite.py backup

# Restaurar desde un respaldo específico
.venv\Scripts\python.exe scripts\respaldo_sqlite.py restore backups\carsystem_backup_YYYYMMDD_HHMMSS.db
```

También puede ejecutarse desde la interfaz web iniciando sesión como **`gerencia`** y haciendo clic en **Respaldar SQLite**.

---

## 5. Verificación automatizada

```powershell
.venv\Scripts\pytest.exe -v
```
