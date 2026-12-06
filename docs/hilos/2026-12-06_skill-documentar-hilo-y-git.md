# Bitácora de hilo: Creación de skill documentar-hilo-md y configuración de Git

- **Fecha:** 2026-12-06
- **Proyecto / Workspace:** carysistem
- **Estado final:** Completado

## 1. Objetivo de la sesión
Crear y verificar la skill `documentar-hilo-md` en Antigravity, y configurar Git para subir el proyecto `carysistem` a GitHub.

## 2. Decisiones tomadas
- Instalar `documentar-hilo-md` de forma global en `~/.gemini/config/skills/documentar-hilo-md/` para usarla en cualquier workspace.
- Ajustar `SKILL.md` siguiendo `writing-skills`: dejar `description` enfocada solo en disparadores, alinear las 6 secciones con `plantilla-hilo.md`, añadir sufijos incrementales (`-v2`, `-v3`, ...), criterio explícito de `Estado final`, redacción con `[REDACTED]` y plantilla fija de confirmación.
- Validar la skill con subagentes mediante el ciclo TDD (prueba base sin skill y escenarios de prueba con la skill).
- Usar Device Flow (`git credential-manager github login --device`) para autenticar GitHub sin depender de redirecciones locales en `127.0.0.1`.

## 3. Archivos creados o modificados
| Archivo | Acción | Resumen del cambio |
| :--- | :--- | :--- |
| `~/.gemini/config/skills/documentar-hilo-md/SKILL.md` | Creado | Instrucciones, reglas de estilo y criterios de verificación de la skill global (editado luego para precisar `Estado final`). |
| `~/.gemini/config/skills/documentar-hilo-md/plantilla-hilo.md` | Creado | Plantilla base de 6 secciones para las bitácoras en Markdown. |

## 4. Comandos y pruebas ejecutadas
```bash
# Verificación de entorno y repositorio en el workspace (vía PowerShell)
Get-ChildItem -Force "c:\Users\PC\OneDrive\Documents\carysistem"
& "C:\Program Files\Git\cmd\git.exe" --version
# Resultado: git version 2.56.1.windows.2

$env:Path = "C:\Program Files\Git\cmd;" + $env:Path; git credential-manager github login --help
# Resultado: opciones verificadas (--device disponible, GCM 3.1.0)

& "C:\Program Files\Git\cmd\git.exe" -C "c:\Users\PC\OneDrive\Documents\carysistem" log --stat -n 3
# Resultado: commit fe8716a ("Initial commit", 25 archivos) en rama master

# Comandos ejecutados por el usuario en PowerShell
git --version
git config --global user.name "juan"
git config --global user.email "jdrojasramirez@gmail.com"
git branch -M main
git credential-manager github login --device
git push -u origin main
# Resultado: autenticación completada y subida realizada a origin/main

# Pruebas TDD de la skill con subagentes (research)
# 1) Baseline sin skill (RED): omitió Estado final, creó secciones libres, usó <REDACTADO> y devolvió resumen largo.
# 2) Con skill (GREEN): cumplió -v3, [REDACTED], secciones vacías con "Ninguno en esta sesión." y confirmación exacta de 2 líneas.
# 3) Reverificación tras editar Estado final (REFACTOR): cumplió Estado final: Bloqueado, -v2 y confirmación exacta.
```

## 5. Errores encontrados y solución
- **Error:** `git : El término 'git' no se reconoce como nombre de un cmdlet...` en PowerShell.
  - **Causa y arreglo:** Git ya estaba instalado en `C:\Program Files\Git\cmd\git.exe`, pero la ventana de PowerShell estaba abierta antes de actualizar el `PATH`. Se recargó `$env:Path` desde las variables de entorno `Machine` y `User`.
- **Error:** `error: src refspec main does not match any` al ejecutar `git push -u origin main`.
  - **Causa y arreglo:** La rama local aún se llamaba `master` porque no se había ejecutado `git branch -M main`. Se renombró la rama a `main` antes de volver a hacer `push`.
- **Error:** `127.0.0.1 rechazó la conexión` (`ERR_CONNECTION_REFUSED`) durante la autenticación web de GitHub.
  - **Causa y arreglo:** Falló el callback OAuth en `127.0.0.1`. Se autenticó usando `git credential-manager github login --device` (Device Flow) y luego se completó `git push -u origin main`.

## 6. Siguientes pasos (para el próximo hilo)
- [ ] Crear un `.gitignore` en la raíz de `carysistem` para excluir archivos sensibles o locales (`.env`, `.vscode/`, y `docs/hilos/` si se prefiere no versionar bitácoras).
- [ ] Ejecutar `git add .`, `git commit` y `git push` si se decide subir esta bitácora al repositorio en GitHub.

flowchart LR
    subgraph ARR["1. Arranque y Configuracion"]
        BAT["iniciar.bat (Crea .venv e instala deps)"]
        CSV["csv/inventario.csv (12 SKUs + INV-01)"]
        ENV[".env (GEMINI_API_KEY, MAKE_WEBHOOK_URL, STAFF_PASSWORD)"]
    end

    subgraph WEB["2. Frontend (index.html)"]
        CAT["Pestana Catalogo (Busqueda y filtros)"]
        SOL["Pestana Solicitar Cotizacion (Checkbox Ley 1581)"]
        STF["Pestana Bandeja Staff (Login, estados, stock y KPIs)"]
    end

    subgraph API["3. Backend (app.py - FastAPI)"]
        SEC["8 Controles de Seguridad (Pydantic 422, HMAC, Rate Limit, XSS/Headers)"]
        PUB["GET /api/catalogo y POST /api/solicitudes"]
        ADM["POST /api/staff/login, /api/staff/solicitudes, /api/staff/inventario"]
        REP["GET /api/kpis y GET /reporte (JSON o CSV)"]
        SEC --- PUB
        SEC --- ADM
    end

    subgraph DATA["4. Persistencia Local"]
        DB[("carsystem.db (SQLite: repuestos y solicitudes)")]
    end

    subgraph EXT["5. Integraciones y Salidas"]
        GEM["Gemini API (Fallback deterministico local si no hay clave)"]
        MAKE["Make Webhook (Log local si no hay URL)"]
        PBI["Power BI Desktop (Conectado a GET /reporte)"]
        GH["GitHub (carsystem-bootcamp-b04-06-12-2026 sin .env ni .db)"]
    end

    BAT -->|"Carga idempotente"| DB
    BAT -->|"Levanta uvicorn app:app"| API
    CSV -->|"Semilla inicial"| BAT
    ENV -->|"Variables locales"| API

    CAT -->|"GET /api/catalogo"| PUB
    SOL -->|"POST /api/solicitudes + Ley 1581"| PUB
    STF -->|"Cookie HttpOnly + CRUD"| ADM
    STF -->|"Metricas en vivo"| REP

    PUB -->|"SQL parametrizado"| DB
    ADM -->|"SQL parametrizado"| DB
    REP -->|"Consulta SQLite"| DB

    PUB -->|"Pre-cotizacion IA"| GEM
    PUB -->|"Notificacion no bloqueante"| MAKE
    REP -->|"Dataset tabular"| PBI
    API -.->|"Codigo y docs/negocio.md"| GH
    