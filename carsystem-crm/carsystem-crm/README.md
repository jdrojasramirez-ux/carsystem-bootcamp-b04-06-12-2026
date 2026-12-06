# Carsystem CRM

CRM web para ver y gestionar lo que hace el agente de WhatsApp de Carsystem.
Sin Node ni instalaciones: HTML + CSS + JavaScript puro, conectado a Supabase.

## Qué incluye
- **Resumen**: KPIs (cotizaciones, pendientes, confirmadas, conversión, valor confirmado, stock).
- **Cotizaciones**: lo que registra el agente; búsqueda, filtro y cambio de estado.
- **Inventario**: alta, edición, borrado e importación por CSV de la tabla `repuestos`.
- **Agente WhatsApp**: enlaces al workflow de n8n y al webhook.

## Cómo ejecutarlo en Visual Studio Code

### 1. Preparar Supabase (una sola vez)
1. Abre tu proyecto **CarSystem** en Supabase -> **SQL Editor**.
2. Pega y ejecuta el contenido de `supabase/policies.sql`.
3. En **Authentication -> Sign In / Providers**, desactiva *Allow new users to sign up*.
4. En **Authentication -> Users -> Add user**, crea tu usuario (correo y contraseña, marca *Auto Confirm User*).

### 2. Abrir el proyecto
1. VS Code -> **File -> Open Folder** y elige la carpeta `carsystem-crm`.
2. Acepta instalar la extensión recomendada **Live Server**.
3. Clic derecho en `index.html` -> **Open with Live Server**.
   Se abre en `http://127.0.0.1:5500`. Entra con el usuario del paso 1.4.

Alternativa sin extensión, si tienes Python: en la terminal de VS Code ejecuta
`python -m http.server 5500` y abre `http://localhost:5500`.
No abras `index.html` con doble clic (`file://`): el inicio de sesión necesita un servidor local.

### 3. Cargar el inventario
Pestaña **Inventario -> Importar CSV**. Usa `supabase/ejemplo_inventario.csv` como plantilla de columnas
y llénalo con los datos reales del expediente. Sin repuestos cargados, el agente responderá que no encuentra el repuesto.

## Archivos
```
index.html               Interfaz
css/styles.css           Estilos
js/config.js             URL y clave publishable de Supabase, enlaces a n8n
js/app.js                Lógica: login, cotizaciones, inventario, resumen
supabase/policies.sql    Políticas RLS para usuarios autenticados
supabase/ejemplo_inventario.csv   Plantilla de importación
```

## Seguridad
- `js/config.js` solo contiene la clave **publishable**, que es pública por diseño.
  Nunca pongas allí la clave `service_role` ni el token de wapi2.
- Las tablas tienen RLS activo. Solo usuarios autenticados acceden desde el CRM.
- El agente de n8n escribe con su propia credencial de Supabase (`service_role`), no con la del CRM.
- Si publicas el CRM en internet, mantén desactivado el registro de nuevos usuarios.
