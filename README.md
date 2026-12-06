# Carsystem MVP Local — Bootcamp 2 Carsystem 360 (Nivel Alto)

Producto Mínimo Viable (**\$0 USD**, arranque en **1 comando**) para reducir el tiempo de respuesta en cotizaciones de autopartes de una mediana de **4 horas** a **segundos**, con base de datos relacional **SQLite**, API unificada **FastAPI**, pre-cotización asistida con **Gemini API** (con fallback determinístico local), webhook a **Make**, **9 indicadores** y tablero en vivo en **Power BI Desktop**.

---

## 1. Arranque en 1 comando (Windows)

### Requisitos previos
- **Python 3.12** instalado (`winget install Python.Python.3.12` si no está instalado).
- *(Opcional)* **Power BI Desktop** para abrir `Carsystem_Dashboard.pbix`.

### Pasos
1. Clona el repositorio y entra a la carpeta:
   ```powershell
   git clone https://github.com/jdrojasramirez-ux/carsystem-bootcamp-b04-06-12-2026.git
   cd carsystem-bootcamp-b04-06-12-2026
   ```
2. Crea tu archivo `.env` local a partir de la plantilla (nunca subas `.env` a Git):
   ```powershell
   copy .env.example .env
   ```
   Configura en `.env`: `GEMINI_API_KEY` (opcional; sin clave usa fallback local), `STAFF_PASSWORD`, `ASESOR_PASSWORD`, `STAFF_SESSION_SECRET` y opcionalmente `MAKE_WEBHOOK_URL`.
3. Ejecuta el arranque en 1 comando:
   ```powershell
   .\iniciar.bat
   ```
   `iniciar.bat` crea `.venv`, instala `requirements.txt`, inicializa `carsystem.db` con semilla idempotente desde `csv/inventario.csv` (12 SKUs reales + `INV-01`) y levanta el servidor en `http://127.0.0.1:8000`.

---

## 2. Rutas principales para probar

| Recurso | URL local | Descripción |
| :--- | :--- | :--- |
| Interfaz Web (SPA) | `http://127.0.0.1:8000` | Pestañas **Catálogo**, **Solicitar cotización** (Ley 1581) y **Bandeja Staff**. |
| Atribución de campaña | `http://127.0.0.1:8000/?c=WA-CMP01` | Prellena canal `WhatsApp` y campaña `WA-CMP01` para ROAS. |
| Documentación API (Swagger) | `http://127.0.0.1:8000/docs` | Prueba interactiva de todos los endpoints REST. |
| Health Check | `http://127.0.0.1:8000/health` | Estado del servicio y conteo de SKUs sin exponer secretos. |
| KPIs en vivo (9 indicadores) | `http://127.0.0.1:8000/api/kpis` | Mediana de tiempo, automáticas, cierre (base 45,8 %), canal, recuperadas, venta cruzada, segmento, ROAS y A/B. |
| Feed Power BI (CSV) | `http://127.0.0.1:8000/reporte?format=csv` | Dataset plano de 30 columnas listo para `Carsystem_Dashboard.pbix`. |

### Roles de prueba en Bandeja Staff
- **`gerencia`**: acceso completo (bandeja, stock, edición de precios, creación de SKUs, auditoría y respaldo SQLite).
- **`asesor`**: gestión de solicitudes, cierres con motivo y stock; **bloqueado (`403 Forbidden`)** para cambiar precios o crear SKUs.
*(Las contraseñas de prueba se entregan en el formulario docente, nunca en el repositorio).*

---

## 3. Pruebas automatizadas y respaldo SQLite

```powershell
# Ejecutar toda la suite TDD (18 pruebas)
.venv\Scripts\pytest.exe -v

# Crear respaldo consistente de carsystem.db en backups/
.venv\Scripts\python.exe scripts\respaldo_sqlite.py backup

# Restaurar desde un archivo de respaldo
.venv\Scripts\python.exe scripts\respaldo_sqlite.py restore backups\carsystem_backup_YYYYMMDD_HHMMSS.db
```

---

## 4. Documentación del proyecto

- [docs/despliegue.md](docs/despliegue.md) — Modalidad de despliegue, entrada/prueba y evidencia de los 8 controles de seguridad.
- [docs/negocio.md](docs/negocio.md) — Propuesta de valor, KPIs línea base vs. meta, guía Power BI y enlaces de negocio.
- [docs/nota-ia.md](docs/nota-ia.md) — Declaración de uso responsable de IA y 3 casos reales verificados y corregidos.
- [docs/aportes.md](docs/aportes.md) — Tabla de aportes del equipo contrastable con los commits.
- [docs/avance-guia-avanzada.md](docs/avance-guia-avanzada.md) — Seguimiento frente a `guia-avanzado.pdf`.
- `Carsystem_Dashboard.pbix` — Tablero de Power BI Desktop conectado a `/reporte?format=csv`.
