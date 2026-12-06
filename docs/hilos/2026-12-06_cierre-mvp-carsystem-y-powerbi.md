# Bitácora de hilo: Cierre del MVP Carsystem y tablero Power BI

- **Fecha:** 2026-12-06
- **Proyecto / Workspace:** carysistem
- **Estado final:** Completado

## 1. Objetivo de la sesión
Completar la implementación TDD del MVP local de Carsystem (Tareas 1 a 5 del plan), validar las pruebas y el servidor local con `uvicorn`, y guiar al usuario en la prueba end-to-end y conexión del tablero en Power BI Desktop.

## 2. Decisiones tomadas
- Ejecutar `pytest` y el smoke test de `uvicorn` fuera del sandbox restringido de loopback para evitar el bloqueo de `socket._fallback_socketpair` en Windows con `asyncio.ProactorEventLoop`.
- Implementar la autenticación Staff con comparación en tiempo constante (`hmac.compare_digest`) y cookie `HttpOnly` + `SameSite=Lax` firmada con HMAC-SHA256.
- Enviar la clave de Gemini por encabezado `x-goog-api-key` y mantener fallback determinístico local cuando no haya clave configurada o falle la red.
- Formatear `precio_unitario_cop`, `valor_estimado_cop` y `tasa_conversion_pct` como enteros en `GET /reporte?format=csv` para evitar errores de interpretación de separador decimal en Power BI Desktop en español (`es-CO`), sin modificar manualmente el archivo binario `Carsystem_Dashboard.pbix`.

## 3. Archivos creados o modificados
| Archivo | Acción | Resumen del cambio |
| :--- | :--- | :--- |
| `app.py` | Editado | Implementación completa de `/`, `/api/catalogo`, `/api/solicitudes` (Ley 1581, Gemini/Make fallbacks, rate limit), `/api/staff/*` (HMAC), `/api/kpis`, `/reporte` JSON/CSV y ajuste de enteros en CSV para Power BI `es-CO`. |
| `index.html` | Creado | Interfaz SPA de un archivo con pestañas Catálogo, Solicitar cotización (checkbox Ley 1581) y Bandeja Staff, renderizada sin `innerHTML` (anti-XSS). |
| `iniciar.bat` | Creado | Script de arranque en 1 comando: detecta Python 3.12, crea `.venv`, instala `requirements.txt`, ejecuta semilla idempotente y levanta `uvicorn` en `127.0.0.1:8000`. |
| `docs/negocio.md` | Creado | Documentación de arquitectura (aclarando que Gemini es propietario vía API), 8 controles de seguridad, KPIs línea base vs. meta, guía Power BI y marcadores para NotebookLM/Canva. |
| `tests/test_public_api.py` | Creado | Pruebas TDD de catálogo, compuerta Ley 1581, validación Pydantic, fallbacks Gemini/Make y rate limiting. |
| `tests/test_staff_and_reporte.py` | Creado | Pruebas TDD de cookie HMAC Staff, rate limiting de login, gestión de solicitudes/inventario, `/api/kpis` y `/reporte` JSON/CSV. |
| `tests/test_frontend_route.py` | Creado | Prueba TDD de `GET /` verificando pestañas requeridas, enlace CSV y ausencia de `innerHTML`. |

## 4. Comandos y pruebas ejecutadas
```bash
# Diagnóstico del bloqueo en Tarea 1 con faulthandler
.venv\Scripts\python.exe -c "import faulthandler, ... TestClient(create_app()).get('/health')"
# Resultado: Timeout en socket.py:_fallback_socketpair (loopback bloqueado en sandbox)

# Suite Tarea 1 en verde
.venv\Scripts\pytest.exe tests\test_db_seed.py -v
# Resultado: 2 passed in 0.96s

# Ciclo TDD Tareas 2, 3 y 4 (RED -> GREEN)
.venv\Scripts\pytest.exe tests\test_public_api.py -v
# Resultado: 5 failed (404) -> 5 passed in 1.61s

.venv\Scripts\pytest.exe tests\test_staff_and_reporte.py -v
# Resultado: 4 failed (404) -> 4 passed in 1.55s

.venv\Scripts\pytest.exe tests\test_frontend_route.py -v
# Resultado: 1 failed (404) -> 1 passed

# Verificación integral y smoke test en vivo con uvicorn
.venv\Scripts\pytest.exe -v
# Resultado: 12 passed in 2.86s

# Sonda HTTP a uvicorn en vivo (http://127.0.0.1:8000)
# Resultado: HEALTH 200 {"status":"ok","repuestos_count":13}, REPORTE_JSON 200, REPORTE_CSV 200 text/csv; charset=utf-8, INDEX 200

# Verificación Git (.env y carsystem.db ignorados)
& "C:\Program Files\Git\cmd\git.exe" status --short --ignored
# Resultado: .env, carsystem.db y .venv/ marcados como ignorados (!!)

# Verificación en vivo del CSV ajustado para Power BI
(Invoke-WebRequest -Uri "http://127.0.0.1:8000/reporte?format=csv" -UseBasicParsing).Content
# Resultado: 3 solicitudes reales con tasa_conversion_pct=33 y valor_estimado_cop en enteros (840000, 105000, 59000)
```

## 5. Errores encontrados y solución
- **Error:** `test_health_includes_security_headers` se colgaba en `TestClient(create_app()).get("/health")`.
  - **Causa y arreglo:** `asyncio.ProactorEventLoop._make_self_pipe` usa `socket._fallback_socketpair` en `127.0.0.1`, bloqueado dentro del sandbox restringido. Se ejecutó `pytest` con acceso loopback y la prueba pasó sin cambios en el código.
- **Error:** En Power BI Desktop en español (`es-CO`), `tasa_conversion_pct` (`33.3`) y `valor_estimado_cop` (`840000.0`) aparecían multiplicados por 10 (`333,00` y `8,4 mill.`).
  - **Causa y arreglo:** El separador decimal `.` del CSV fue interpretado como separador de miles en configuración regional `es-CO`. Se actualizó `GET /reporte?format=csv` en `app.py` para emitir enteros (`int(round(...))`) y se validó con `Actualizar datos` en Power BI.

## 6. Siguientes pasos (para el próximo hilo)
- [ ] Ejecutar `git add`, `git commit` y `git push origin main` verificando que `.env` y `carsystem.db` permanezcan ignorados (incluyendo `Carsystem_Dashboard.pbix` y esta bitácora si se desea).
- [ ] Completar los marcadores `[PENDIENTE VALIDAR EN NOTEBOOKLM]` y el enlace de Canva en `docs/negocio.md`.
- [ ] Verificar el envío real a Make si se configura `MAKE_WEBHOOK_URL` en `.env`.
