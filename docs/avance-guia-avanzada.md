# Estado de Avance según `guia-avanzado.pdf` (Bootcamp 2 Carsystem 360 — Nivel Alto)

- **Fecha de registro:** 2026-12-06
- **Documento de referencia:** `guia-avanzado.pdf`
- **Bloque actual en la agenda de 6 horas:** **Bloque 4 (`3:30 a 4:30 · KPI en Power BI, seguridad y cloud`)** — los 9 indicadores ya están implementados en backend, frontend y CSV para Power BI.
- **Siguiente foco acordado:** Refrescar `Carsystem_Dashboard.pbix` con los 9 indicadores y luego cerrar **Seguridad avanzada (roles asesor/gerencia + auditoría + `docs/despliegue.md`)** y **Frente de negocio (`docs/negocio.md`, `README.md`, `integrantes.txt`)**.

---

## 1. Avance por los 8 Componentes Obligatorios (Sección 2)

| # | Componente obligatorio | Estado | Qué tenemos hoy | Qué falta según la guía |
| :---: | :--- | :---: | :--- | :--- |
| 1 | Catálogo por marca, línea y año (12 referencias + `INV-01`) | ✅ Listo | `csv/inventario.csv`, `GET /api/catalogo`, pestaña Catálogo. | — |
| 2 | Solicitud (nombre, tipo cliente, **canal**, Ley 1581) | ✅ Listo | Nombre, tipo de cliente, `canal`, `codigo_campana` (`?c=WA-CMP01`) y compuerta Ley 1581 (`400` + timestamp). | — |
| 3 | Respuesta automática (precio, vigencia, hora y aviso en segundos) | ✅ Listo | Calcula precio real, `vigencia_horas` (48 h), `respondida_at`, `tiempo_respuesta_seg`, `es_automatica` y aviso a Make. | — |
| 4 | Bandeja del asesor (sin existencias → Gemini da urgencia y borrador) | ✅ Listo | Bandeja Staff con clasificación de `urgencia` (`alta`/`media`/`normal`), borrador IA/fallback y edición completa. | — |
| 5 | Cierre con motivo que descuenta existencias | ✅ Listo | `motivo_cierre` guardado en SQLite y descuento automático de `stock` en `repuestos` al confirmar (sin doble descuento). | — |
| 6 | Tablero Power BI con línea base y metas | ⚠️ En progreso | `/reporte?format=csv` ya expone las 30 columnas de los 9 indicadores. | Refrescar `Carsystem_Dashboard.pbix` y añadir tarjetas/gráficos de los nuevos campos (`tiempo_respuesta_seg`, `es_automatica`, `canal`, `roas_campana`, `version_recordatorio`). |
| 7 | Seguridad (8 controles), 1 comando y despliegue documentado | ✅ Listo | `iniciar.bat`, hash PBKDF2-SHA256, roles `asesor`/`gerencia` (solo gerencia cambia precios), auditoría (`auditoria`), respaldo/restauración SQLite (`scripts/respaldo_sqlite.py` y `POST /api/staff/backup`) y `docs/despliegue.md`. | — |
| 8 | Relacionamiento / Frente de negocio y entregables | ✅ Casi listo | Campañas/ROAS + escenario `-20 %` (`GET /api/kpis/marketing`), 5 pruebas de precio con margen mínimo y oferta de inauguración, cartera RFM exclusiva `gerencia` (`GET /api/staff/rfm`), 12 PQR (`GET /api/pqr`), 3 ataques IA resistidos, `README.md`, `integrantes.txt`, `docs/negocio.md`, `docs/nota-ia.md`, `docs/aportes.md`. | Solo falta llenar nombres reales en `integrantes.txt` / `docs/aportes.md` y enlaces Canva/NotebookLM en `docs/negocio.md`. |

---

## 2. Estado de los 9 Indicadores (Sección 3 — Implementados en API, UI y CSV)

| # | Indicador | Línea base (Guía) | Meta | Estado actual | Dónde está |
| :---: | :--- | :--- | :--- | :---: | :--- |
| 1 | **Tiempo de respuesta** (`MEDIAN`) | 4 horas (`240 min`) | Menor (segundos) | ✅ Listo | `mediana_tiempo_respuesta_seg` en `/api/kpis` y `tiempo_respuesta_seg` en `/reporte?format=csv`. |
| 2 | **Respuestas automáticas (%)** | `0 %` | `>= 80 %` | ✅ Listo | `respuestas_automaticas_pct` en `/api/kpis` y `es_automatica` en CSV. |
| 3 | **Tasa de cierre (%)** | **`45,8 %`** (COT-01) | `>= 50 %` | ✅ Listo | `tasa_conversion_pct` con base `45.8` en `/api/kpis` y CSV. |
| 4 | **Cotizaciones con canal (%)** | Histórico incompleto | `100 %` | ✅ Listo | `cotizaciones_con_canal_pct` en `/api/kpis` y `canal` en CSV. |
| 5 | **Recuperadas tras recordatorio** | Sin registro | Meta E-Commerce | ✅ Listo | `recuperadas_recordatorio` en `/api/kpis`, UI Staff y CSV. |
| 6 | **Venta cruzada** | Sin registro | Meta E-Commerce | ✅ Listo | `ventas_cruzadas` en `/api/kpis`, UI Staff y CSV. |
| 7 | **Conversión por segmento** | Histórico | Meta de la mesa | ✅ Listo | `conversion_por_segmento` (`taller`/`particular`) en `/api/kpis` y `tipo_cliente` en CSV. |
| 8 | **ROAS por campaña** | Expediente | Meta Marketing | ✅ Listo | Tabla `campanas` + `roas_por_campana` en `/api/kpis` y `codigo_campana`/`roas_campana` en CSV. |
| 9 | **Conversión por versión A/B del recordatorio** | Sin registro | Gana la mejor versión | ✅ Listo | `conversion_ab` (`A`/`B`/`ganadora`) en `/api/kpis` y `version_recordatorio` en CSV. |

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
