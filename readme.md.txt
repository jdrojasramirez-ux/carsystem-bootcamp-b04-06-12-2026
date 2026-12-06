1. Análisis de tu punto de partida (ya tienes el 70 % del camino hecho)
Aunque sientas que sabes poco porque tu único proyecto fue kit3d.co, ahí ya resolviste casi exactamente lo mismo que exige este reto: un catálogo con filtros, formulario con compuerta Ley 1581, panel de administración (Staff), manejo de claves en .env fuera de GitHub y llamadas a la API de Gemini desde servidor.
La única diferencia hoy es que no vamos a usar Next.js ni Vercel (que tienen pasos de compilación y no sirven bien para SQLite local), sino un esquema todavía más simple de 4 archivos en Python + HTML puro, aprovechando al máximo tu Google AI Pro y todo lo que es 100 % gratis sin tarjeta.
2. Nuevo mapa Mermaid (Entorno Google AI Pro + 100 % Gratis)
flowchart LR
    subgraph GOO["Tu Entorno Google (AI Pro + Gratis)"]
        GPRO["Gemini AI Pro (Escribe los 4 archivos y docs)"]
        NBLM["NotebookLM (Cuaderno Carsystem: valida cifras Q3)"]
        AIST["Google AI Studio (API Key gratis para .env)"]
        GWS["Google Sheets y Drive (Cálculo ROAS/RFM y respaldo .db)"]
    end

    subgraph PC["Portátil: Solo 4 Archivos (Local 1 comando = $0)"]
        BAT["iniciar.bat (Instala, carga CSV y arranca)"]
        APP["app.py (FastAPI + Seguridad + SQLite + Gemini + Make)"]
        HTML["index.html (Catálogo, Solicitud y Bandeja)"]
        DB[("carsystem.db (SQLite 12 SKUs + INV-01)")]
        PBI["Power BI Desktop Gratis (.pbix -> /reporte)"]
        BAT --> APP
        APP --> HTML
        APP -->|"SQL parametrizado"| DB
        APP -->|"GET /reporte"| PBI
    end

    subgraph OBL["Obligatorios Externos (Plan Gratis sin tarjeta)"]
        GH["GitHub (Repo carsystem-mesa-a03)"]
        MAKE["Make Gratis (Webhook correos 2 min y alerta ROAS)"]
        CANVA["Canva Gratis (3 piezas, 3 pantallas y 2 diagramas a mano)"]
    end

    GPRO -.->|"Copiar y pegar completo"| PC
    NBLM -.->|"Datos reales Q3"| GWS
    AIST -->|"GEMINI_API_KEY"| APP
    APP -->|"Webhook"| MAKE
    PC -.->|"Push sin .env"| GH
    GWS -.->|"Respaldo y negocio.md"| GH
    CANVA -.->|"Enlaces en negocio.md"| GH

3. Tu caja de herramientas reestructurada ($0 USD, sin tarjeta)
| Necesidad del Bootcamp 2 | Herramienta gratis / Google | Cómo la usamos sin complicarnos |
|---|---|---|
| Programar, depurar y redactar docs/ | Google AI Pro (yo aquí) | Te entrego cada archivo completo para copiar y pegar; cero parches sueltos |
| Clave de IA para la API | Google AI Studio (Gratis) | Sacas tu GEMINI_API_KEY gratis en 1 minuto y la pegas en .env |
| Verificar cifras Q3, PQR y ataques | NotebookLM (tu cuaderno) | Consultas ahí los datos exactos para docs/negocio.md sin inventar nada |
| Cálculos de ROAS, -20 %, RFM y aportes | Google Sheets + Drive | Haces las cuentas rápido en Sheets y guardas el respaldo de carsystem.db en Drive |
| Despliegue sin pagar ni pelear con cloud | Local con iniciar.bat + GitHub | La guía permite entrega local en 1 comando (cumple al 100 % y nunca borra SQLite) |
| Obligatorios fuera de Google (gratis) | Power BI Desktop, Make y Canva | Solo lo mínimo que pide la rúbrica (.pbix, webhook 2 min y piezas a mano) |
(Opcional: dejas Claude gratis y Perplexity gratis cerrados salvo que necesites una segunda revisión puntual de un texto).
4. Cómo reestructuro mi apoyo como tu instructor
Para que no te bloquees ni pierdas tiempo leyendo teoría:
 * Arquitectura de solo 4 archivos técnicos: todo tu MVP va a vivir en iniciar.bat, requirements.txt, app.py e index.html (más tu carpeta csv/ y docs/). Python ya trae sqlite3 instalado, así que evitamos errores de instalación en Windows.
 * Entregas completas de "copiar, pegar y probar": nunca te voy a decir "agrega esta función por ahí". Te doy el bloque exacto, el nombre del archivo donde guardarlo y una sola prueba de 30 segundos para confirmar que funciona antes de seguir.
 * Resolución de errores por captura: si algo falla en la terminal del portátil, le tomas foto con el celular, me la mandas aquí y te doy el arreglo inmediato.
 * Enfoque en puntaje real: atacamos primero los 4 hitos que dan el 70 % de la nota (flujo funcionando, Power BI actualizando, 8 controles de seguridad y arranque en 1 comando) y cerramos con los documentos de docs/.
Para arrancar sin fricción: ¿ya tienes descargados los CSV del expediente en una carpeta del portátil y Python instalado, o verificamos eso primero en 2 minutos?