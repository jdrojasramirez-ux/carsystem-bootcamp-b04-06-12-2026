# Estado de Avance según `guia-avanzado.pdf` (Bootcamp 2 Carsystem 360 — Nivel Alto)

- **Fecha de registro:** 2026-12-06
- **Documento de referencia:** `guia-avanzado.pdf`
- **Bloque actual en la agenda de 6 horas:** Entre **Bloque 2–3** (flujo base + Power BI conectado) y **Bloque 4 (`3:30 a 4:30 · KPI en Power BI, seguridad y cloud`)**.
- **Siguiente foco acordado:** **Sección 3 — Los 9 Indicadores** (backend, `/api/kpis`, `/reporte?format=csv` y páginas de Power BI).

---

## 1. Avance por los 8 Componentes Obligatorios (Sección 2)

| # | Componente obligatorio | Estado | Qué tenemos hoy | Qué falta según la guía |
| :---: | :--- | :---: | :--- | :--- |
| 1 | Catálogo por marca, línea y año (12 referencias + `INV-01`) | ✅ Listo | `csv/inventario.csv`, `GET /api/catalogo`, pestaña Catálogo. | — |
| 2 | Solicitud (nombre, tipo cliente, **canal**, Ley 1581) | ⚠️ Parcial | Nombre, tipo de cliente y compuerta Ley 1581 (`400` + timestamp). | Agregar campo **`canal`** (`web`, `whatsapp`, `telefono`, `presencial`) y **`codigo_campana`** (`?c=WA-CMP01`). |
| 3 | Respuesta automática (precio, vigencia, hora y aviso en segundos) | ⚠️ Parcial | Calcula precio real y genera respuesta inmediata en segundos + Make. | Guardar **`vigencia_horas`**, **`respondida_at`**, **`tiempo_respuesta_seg`** y **`es_automatica`** (1 si hubo stock, 0 si no). |
| 4 | Bandeja del asesor (sin existencias → Gemini da urgencia y borrador) | ⚠️ Parcial | Bandeja Staff con borrador IA/fallback y cambio de estado. | Clasificar **`urgencia`** (`alta`/`media`/`baja`) cuando no hay existencias. |
| 5 | Cierre con motivo que descuenta existencias | ❌ Pendiente | Cambio de estado a `confirmada` / `cancelada`. | Exigir **`motivo_cierre`** y descontar automáticamente `stock` en `repuestos` al confirmar venta (sin doble descuento). |
| 6 | Tablero Power BI con línea base y metas | ⚠️ En progreso | `Carsystem_Dashboard.pbix` conectado en vivo a `/reporte?format=csv` con 3 tarjetas, 2 gráficos y tabla Ley 1581. | Incorporar los **9 indicadores completos** de la Sección 3 con línea base real (`4 h`, `45,8 %`, `0 %`) y metas, verificando que la mediana de tiempo cambie al actualizar. |
| 7 | Seguridad (8 controles), 1 comando y despliegue documentado | ⚠️ En progreso | `iniciar.bat`, `.env` fuera de Git, SQL parametrizado, Pydantic, HMAC Staff, anti-XSS, rate limit, errores seguros. | Agregar roles **`asesor` vs. `gerencia`** (solo gerencia cambia precios), auditoría (`usuario` y `hora` de cada cambio), respaldo/restauración SQLite y `docs/despliegue.md`. |
| 8 | Relacionamiento / Frente de negocio y entregables | ❌ Pendiente | `docs/negocio.md` base creado. | Integrar campañas/ROAS, versión A/B, recuperadas/venta cruzada, completar `docs/negocio.md`, `README.md`, `integrantes.txt` y tabla de aportes/evidencias. |

---

## 2. Estado de los 9 Indicadores (Sección 3 — Próximo paso inmediato)

| # | Indicador | Línea base (Guía) | Meta | Estado actual | Qué requiere implementar |
| :---: | :--- | :--- | :--- | :---: | :--- |
| 1 | **Tiempo de respuesta** (`MEDIAN`) | 4 horas (`240 min`) | Menor (segundos) | ❌ Pendiente | Registrar `tiempo_respuesta_seg` en `solicitudes` y exponerlo en `/api/kpis` y `/reporte?format=csv`. |
| 2 | **Respuestas automáticas (%)** | `0 %` | Meta de la mesa (ej. `>= 80 %`) | ❌ Pendiente | Guardar `es_automatica` (`1` con stock / `0` sin stock) y calcular `%`. |
| 3 | **Tasa de cierre (%)** | **`45,8 %`** (COT-01) | Igual o mayor (`>= 45,8 %`) | ⚠️ Ajustar base | Actualizar línea base en `/api/kpis` de `18,0 %` a **`45,8 %`** (y meta `>= 50 %`). |
| 4 | **Cotizaciones con canal (%)** | Histórico incompleto | `100 %` | ❌ Pendiente | Hacer obligatorio `canal` en formulario y API; calcular `%` con canal informado. |
| 5 | **Recuperadas tras recordatorio** | Sin registro | Meta E-Commerce | ❌ Pendiente | Campo `recuperada_recordatorio` (`0`/`1`) editable en Bandeja Staff. |
| 6 | **Venta cruzada** | Sin registro | Meta E-Commerce | ❌ Pendiente | Campo `venta_cruzada` (`0`/`1`) editable en Bandeja Staff. |
| 7 | **Conversión por segmento** | Histórico | Meta de la mesa | ⚠️ Parcial | Exponer desglose por `tipo_cliente` (`particular` vs. `taller`) en `/api/kpis` y Power BI. |
| 8 | **ROAS por campaña** | Expediente | Meta Marketing | ❌ Pendiente | Guardar `codigo_campana` (ej. `?c=WA-CMP01`) + tabla `campanas` (inversión y umbral ROAS) para calcular ROAS en `/api/kpis` y `/reporte`. |
| 9 | **Conversión por versión A/B del recordatorio** | Sin registro | Gana la mejor versión | ❌ Pendiente | Campo `version_recordatorio` (`A` / `B` / `ninguna`) y cálculo de conversión por versión. |

---

## 3. Plan recomendado para continuar ahora (Foco: Indicadores)

1. **Actualizar esquema SQLite y `app.py` (con migración segura para `carsystem.db` existente):**
   - Agregar columnas a `solicitudes`: `canal`, `codigo_campana`, `es_automatica`, `vigencia_horas`, `respondida_at`, `tiempo_respuesta_seg`, `urgencia`, `motivo_cierre`, `recuperada_recordatorio`, `venta_cruzada`, `version_recordatorio`.
   - Agregar tabla `campanas` (semilla con 3 campañas ejemplo incluyendo `WA-CMP01` con inversión y umbral ROAS).
   - Actualizar `PATCH /api/staff/solicitudes/{id}` para registrar `motivo_cierre`, marcas de seguimiento/A-B/venta cruzada y descontar stock al confirmar.
   - Actualizar `GET /api/kpis` y `GET /reporte?format=csv` con los **9 indicadores**, líneas base exactas de la guía (`240 min`, `0 %`, `45,8 %`) y metas.
2. **Actualizar `index.html`:**
   - Capturar `canal` y `?c=CODIGO` desde la URL en el formulario de cotización.
   - Permitir al asesor registrar `motivo_cierre`, `recuperada_recordatorio`, `venta_cruzada` y `version_recordatorio` (`A`/`B`) desde Bandeja Staff.
3. **Actualizar `Carsystem_Dashboard.pbix`:**
   - Refrescar `reporte?format=csv` y agregar la tarjeta de **Mediana de tiempo de respuesta (`MEDIAN`)**, **% Respuestas automáticas**, **% Con canal**, **Conversión por segmento**, **ROAS por campaña** y **Conversión A/B**.
