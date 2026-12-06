// Configuración del CRM. La clave "publishable" es pública por diseño:
// la seguridad real la dan las políticas RLS de Supabase (ver supabase/policies.sql).
// NUNCA pongas aquí la clave service_role ni el token de wapi2.
const CONFIG = {
  SUPABASE_URL: "https://fhvwofczdjwevpwbqsbe.supabase.co",
  SUPABASE_KEY: "sb_publishable_h3ckEbUutfQJmH_TTOmY5Q_1j_EeaVK",

  // Enlaces que se muestran en la pestaña "Agente WhatsApp"
  N8N_WORKFLOW_URL: "https://alvaroh123.app.n8n.cloud/workflow/mu5WGcMtzLPB7KK0",
  WEBHOOK_URL: "https://alvaroh123.app.n8n.cloud/webhook/send-message",
};
