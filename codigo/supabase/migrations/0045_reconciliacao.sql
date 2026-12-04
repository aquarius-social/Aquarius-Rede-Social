-- =============================================================================
-- Aquarius · Reconciliação banco × fonte oficial (2026-12-04)
-- =============================================================================
-- Contagem e soma por fonte/ano para o runner `run_reconciliar.py` (GitHub
-- Actions, service_role). PostgREST não agrega; sem esta função o runner teria
-- de baixar ~250 mil linhas por ano só para somar. Não é API pública.
-- =============================================================================

create or replace function reconciliacao_despesa(p_source text, p_ano int)
returns table (registros bigint, soma_liquido numeric)
language sql
stable
set statement_timeout = '60s'
as $$
  select count(*), coalesce(sum(valor_liquido), 0)
  from despesa
  where source = p_source and ano = p_ano;
$$;

revoke execute on function reconciliacao_despesa(text, int) from public, anon, authenticated;
grant execute on function reconciliacao_despesa(text, int) to service_role;
