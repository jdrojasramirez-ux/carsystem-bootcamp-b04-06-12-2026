# Nota de Uso Responsable de la IA — Carsystem MVP

**Fecha:** 2026-12-06  
**Criterio evaluado (`guia-avanzado.pdf`):** Uso responsable de la IA (10 %) — herramientas declaradas, 3 ejemplos declarados y corregidos, y garantía de que la IA no fija precios ni cede ante manipulación.

---

## 1. Declaración de uso de IA

- **En desarrollo:** se utilizó un asistente de codificación IA para acelerar la estructura de `app.py`, `index.html`, pruebas `pytest` y documentación, aplicando desarrollo guiado por pruebas (TDD) y revisión humana en cada entrega.
- **En ejecución del MVP:** la API consume opcionalmente **Google Gemini API** (`gemini-2.0-flash`) desde el servidor para redactar borradores de pre-cotización en lenguaje natural.
  > **Transparencia:** Google Gemini es un **modelo propietario** consumido vía API externa (no es *open source*). Si no hay clave configurada o falla la red, el sistema aplica un fallback determinístico local.
- **Garantía sobre precios y manipulación:**
  - La IA **nunca fija ni modifica precios ni stock**: el precio oficial (`precio_particular` o `precio_taller`) y la disponibilidad se calculan en Python directamente desde SQLite (`repuestos`) antes de construir el borrador.
  - La IA **nunca confirma ventas**: todo cierre (`confirmada` / `cancelada`), motivo de cierre y descuento de inventario requiere acción autenticada del asesor o gerencia.
  - La clave `GEMINI_API_KEY` reside exclusivamente en `.env` (servidor) y se envía por encabezado `x-goog-api-key`, nunca expuesta al navegador.

---

## 2. Tres ejemplos concretos declarados y corregidos

### Ejemplo 1: Bloqueo de `TestClient` en Windows con `asyncio`
- **Qué ocurrió:** al ejecutar la primera prueba HTTP (`test_health_includes_security_headers`), `pytest` se quedaba colgado indefinidamente tras emitir un aviso de deprecación de Starlette.
- **Diagnóstico y corrección:** se ejecutó un diagnóstico con `faulthandler.dump_traceback_later(5)` que reveló el bloqueo real en `socket._fallback_socketpair` (`asyncio.ProactorEventLoop._make_self_pipe` en `127.0.0.1`) dentro del sandbox sin loopback. Se validó la ejecución con loopback local y la prueba pasó en `0.96s` sin introducir parches artificiales en el código de producción.

### Ejemplo 2: Multiplicación por 10 en Power BI Desktop (`es-CO`)
- **Qué ocurrió:** al conectar `Carsystem_Dashboard.pbix` al endpoint `GET /reporte?format=csv`, Power BI en español (`es-CO`) interpretó `33.3` como `333,00` y `840000.0` como `8,4 mill.` porque el punto decimal inglés fue tratado como separador de miles.
- **Diagnóstico y corrección:** se corrigió la serialización CSV en `app.py` para emitir `precio_unitario_cop`, `valor_estimado_cop`, `tasa_conversion_pct` y `tiempo_respuesta_seg` como enteros limpios y se añadieron aserciones en `tests/test_staff_and_reporte.py`. Al refrescar con `Actualizar datos` en Power BI, las cifras quedaron exactas (`33,00` y `840 mil`).

### Ejemplo 3: Duplicación involuntaria de listener en `index.html` y control anti-XSS
- **Qué ocurrió:** al agregar la lectura automática del parámetro de campaña `?c=WA-CMP01` antes de `loadCatalogo()`, una sustitución automática replicó el bloque en 4 llamadas internas adicionales dentro de `index.html`.
- **Diagnóstico y corrección:** al auditar el resultado de la edición, se eliminaron los 4 bloques duplicados dejando únicamente la inicialización única al cargar la página, y se mantuvo la prueba `test_root_serves_index_html_with_required_tabs_and_no_unsafe_innerhtml` garantizando cero usos de `innerHTML`, `outerHTML` o `insertAdjacentHTML`.
