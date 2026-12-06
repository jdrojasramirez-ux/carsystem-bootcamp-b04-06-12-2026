# Tabla de Aportes del Equipo — Carsystem MVP

| Integrante | Frente | Aportes concretos en el MVP / Repositorio | Evidencia / Archivos |
| :--- | :--- | :--- | :--- |
| Juan David Rojas Ramírez | Backend, BD y Seguridad | API FastAPI, esquema SQLite + migraciones, semilla `csv/inventario.csv`, 8 controles de seguridad (PBKDF2, roles `asesor`/`gerencia`, auditoría, Ley 1581, rate limit), respaldo SQLite y 21 pruebas `pytest`. | `app.py`, `scripts/respaldo_sqlite.py`, `tests/`, `docs/despliegue.md` |
| Johan Esteban Márquez Ruiz | Frontend y Analítica Power BI | Interfaz SPA anti-XSS (`index.html`), arranque en 1 comando (`iniciar.bat`), conexión en vivo de `Carsystem_Dashboard.pbix` a `/reporte?format=csv` con los 9 indicadores y mediana de tiempo de respuesta. | `index.html`, `iniciar.bat`, `Carsystem_Dashboard.pbix` |
| Janer Blawer Moncada Alcaraz | Marketing Digital | Atribución con código de campaña (`?c=WA-CMP01`), panel de costo por venta, ROAS, escenario con `-20 %` de inversión y alerta por umbral. | `app.py` (`/api/kpis/marketing`), `docs/negocio.md` |
| Fanny Vianeth Rubiano Ortiz | Contenidos Digitales | Base de conocimiento de 12 PQR en SQLite, estructura de recordatorio A/B, documentación de uso responsable de IA y pruebas de 3 ataques resistidos. | `app.py` (`/api/pqr`), `docs/nota-ia.md`, `docs/negocio.md` |
| Shaiel Palacio Rubiano | E-Commerce y Relacionamiento | Reglas de precio por segmento con margen mínimo (20 %), oferta de inauguración con vigencia, 5 pruebas de precio, punto de reorden (`INV-01`) y cartera RFM exclusiva de gerencia. | `app.py` (`calcular_precio_cotizacion`, `/api/staff/rfm`), `tests/test_frente_negocio.py` |
