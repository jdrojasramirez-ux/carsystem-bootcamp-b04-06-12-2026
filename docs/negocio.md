# Documentación de Negocio y Arquitectura — Carsystem MVP Local

**Fecha:** 2026-12-06  
**Versión:** MVP 1.0 (Local, \$0 USD)  
**Repositorio GitHub:** `https://github.com/jdrojasramirez-ux/carsystem-bootcamp-b04-06-12-2026`

---

## 1. Propuesta de Valor y Alcance Técnico

Carsystem digitaliza la atención de cotizaciones de autopartes (clientes particulares y talleres aliados) con un costo operativo de **\$0 USD** en entorno local y arranque en **1 comando (`iniciar.bat`)**:

- **Backend unificado (`app.py`):** Python 3.12 + FastAPI + SQLite (`carsystem.db`) con carga idempotente desde `csv/inventario.csv` (12 SKUs reales + `INV-01`).
- **Interfaz web (`index.html`):** Aplicación de una sola página con 3 pestañas (`Catálogo`, `Solicitar cotización` y `Bandeja Staff`).
- **Pre-cotización asistida por IA:** Integración opcional desde el servidor con **Google Gemini API** (`GEMINI_API_KEY` en `.env`).
  > **Nota de transparencia técnica:** Google Gemini es un **modelo propietario** consumido vía API externa (no es *open source*). Si la clave no está configurada o la red falla, el sistema ejecuta un **fallback determinístico local** usando los precios y el stock real de SQLite para garantizar continuidad del servicio.
- **Automatización (`Make`):** Envío HTTP no bloqueante a `MAKE_WEBHOOK_URL` al registrar solicitudes; si no está configurado, registra `make_estado = "omitido"` sin interrumpir al cliente.
- **Analítica (`Power BI Desktop`):** Endpoint `GET /reporte` (JSON tabular o `?format=csv`).

---

## 2. Los 8 Controles de Seguridad Implementados

1. **Secretos fuera del código y de Git:** `.env` está excluido en `.gitignore`; solo se versiona `.env.example` sin credenciales reales.
2. **Prevención de Inyección SQL (SQLi):** Todas las consultas en `sqlite3` son 100 % parametrizadas (`?`).
3. **Compuerta de Protección de Datos (Ley 1581 de 2012):** Validación obligatoria en backend (`POST /api/solicitudes` rechaza con `400 Bad Request` si `ley_1581_aceptada` es falso) y registro de fecha/hora UTC (`ley_1581_fecha`).
4. **Validación estricta de esquemas:** Modelos Pydantic v2 rechazan con `422 Unprocessable Entity` cantidades `<= 0`, años fuera de rango, correos inválidos o campos faltantes.
5. **Autenticación Staff con HMAC:** Contraseña en `.env` validada en tiempo constante (`hmac.compare_digest`) y sesión mediante cookie `HttpOnly` + `SameSite=Lax` firmada con HMAC-SHA256 (`exp|sig`).
6. **Protección XSS y cabeceras HTTP:** `index.html` renderiza datos exclusivamente con `textContent` / `document.createElement` (cero `innerHTML`), complementado con `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` y `Referrer-Policy: strict-origin-when-cross-origin`.
7. **Rate limiting en memoria:** Límite de 20 peticiones/minuto por IP en `POST /api/solicitudes` y 10 intentos/minuto en `POST /api/staff/login` (`429 Too Many Requests`).
8. **Manejo seguro de errores:** Middleware global que oculta *stack traces* y secretos en respuestas HTTP `500`.

---

## 3. KPIs: Línea Base vs. Meta (Respuesta a Mesa B-05)

Los siguientes indicadores están expuestos en vivo en `GET /api/kpis` y consolidados en `GET /reporte`:

| Indicador (KPI) | Línea Base (Proceso manual) | Meta MVP | Fuente en el sistema |
| :--- | :---: | :---: | :--- |
| Tiempo de primera respuesta / pre-cotización | 45 min | <= 5 min | Pre-cotización inmediata en `POST /api/solicitudes` |
| Tasa de conversión de cotizaciones | 18,0 % | 30,0 % | `tasa_conversion_pct` en `GET /api/kpis` |
| Cumplimiento consentimiento Ley 1581 | 0,0 % | 100,0 % | `cumplimiento_ley_1581_pct` + `ley_1581_fecha` |
| SKUs sin stock sin alerta | Sin control en tiempo real | 0 SKUs | `skus_sin_stock` y `skus_stock_bajo` en `GET /api/kpis` |

---

## 4. Guía Rápida: Conectar Power BI Desktop a `GET /reporte`

1. Ejecuta `iniciar.bat` y verifica que el servidor responda en `http://127.0.0.1:8000/health`.
2. Abre **Power BI Desktop** y haz clic en **Obtener datos -> Web**.
3. Ingresa la URL del feed plano en CSV:
   ```text
   http://127.0.0.1:8000/reporte?format=csv
   ```
   *(Alternativa en JSON estructurado: `http://127.0.0.1:8000/reporte`)*.
4. En la vista previa de Power Query, selecciona codificación **UTF-8 (65001)** y delimitador **Coma**, luego haz clic en **Cargar**.
5. Crea visuales recomendados: tarjeta de `tasa_conversion_pct`, gráfico de barras por `estado` y `marca_vehiculo`, y tabla de alertas por `stock_actual`.

---

## 5. Cifras de Negocio y Enlaces del Expediente (Validar en NotebookLM)

> **Importante:** Los campos marcados con `[PENDIENTE VALIDAR EN NOTEBOOKLM]` deben diligenciarse únicamente con cifras verificadas del expediente oficial de Carsystem (no inventar datos financieros ni proyecciones Q3).

- **Ingresos / Ventas Q3 Carsystem:** `[PENDIENTE VALIDAR EN NOTEBOOKLM]`
- **Ticket promedio (Particular vs. Taller):** `[PENDIENTE VALIDAR EN NOTEBOOKLM]`
- **Margen bruto estimado por categoría:** `[PENDIENTE VALIDAR EN NOTEBOOKLM]`
- **ROAS / Inversión comercial de referencia:** `[PENDIENTE VALIDAR EN NOTEBOOKLM]`
- **Presentación en Canva:** `[PEGAR ENLACE DE CANVA AQUÍ]`
- **Repositorio GitHub:** `https://github.com/jdrojasramirez-ux/carsystem-bootcamp-b04-06-12-2026`
