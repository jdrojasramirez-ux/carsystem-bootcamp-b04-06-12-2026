# Tabla de Aportes del Equipo — Carsystem MVP

**Instrucción:** completar los nombres de los integrantes correspondientes a cada frente antes de la entrega final para que el jurado contraste cada aporte con el historial de commits en GitHub.

| Integrante | Frente | Aportes concretos en el MVP / Repositorio | Evidencia / Archivos |
| :--- | :--- | :--- | :--- |
| `[Nombre 1]` | Backend, BD y Seguridad | API FastAPI, esquema SQLite + migraciones, semilla `csv/inventario.csv`, 8 controles de seguridad (PBKDF2, roles `asesor`/`gerencia`, auditoría, Ley 1581, rate limit), respaldo SQLite y 18 pruebas `pytest`. | `app.py`, `scripts/respaldo_sqlite.py`, `tests/`, `docs/despliegue.md` |
| `[Nombre 2]` | Frontend y Analítica Power BI | Interfaz SPA anti-XSS (`index.html`), arranque en 1 comando (`iniciar.bat`), conexión en vivo de `Carsystem_Dashboard.pbix` a `/reporte?format=csv` con los 9 indicadores. | `index.html`, `iniciar.bat`, `Carsystem_Dashboard.pbix` |
| `[Nombre 3]` | Negocio (Marketing, Contenidos, E-Commerce) | Campañas y atribución (`?c=WA-CMP01`), reglas de segmento, piezas en Canva, validación de cifras en NotebookLM y recomendaciones firmadas. | `docs/negocio.md`, `docs/nota-ia.md`, enlaces Canva |
