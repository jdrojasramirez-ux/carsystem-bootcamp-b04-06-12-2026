-- Políticas para que el CRM (usuarios autenticados) pueda leer y editar las tablas.
-- Ejecutar UNA vez en Supabase -> SQL Editor.
-- El agente de n8n usa la clave service_role y no depende de estas políticas.
--
-- IMPORTANTE: antes de usar el CRM, en Supabase -> Authentication -> Sign In / Providers
-- desactiva "Allow new users to sign up". Estas políticas dan acceso a CUALQUIER usuario
-- autenticado, así que solo deben existir los usuarios que tú crees a mano.

drop policy if exists "crm_repuestos_all" on public.repuestos;
create policy "crm_repuestos_all" on public.repuestos
  for all to authenticated
  using (true) with check (true);

drop policy if exists "crm_cotizaciones_all" on public.cotizaciones;
create policy "crm_cotizaciones_all" on public.cotizaciones
  for all to authenticated
  using (true) with check (true);
