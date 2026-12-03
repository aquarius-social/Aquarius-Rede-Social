-- =============================================================================
-- Aquarius · Presença: período LICENCIADO não é sessão convocada
-- =============================================================================
-- Achado 2026-12-03 (verificando a 0038): a contagem de sessões convocadas usava
-- TODOS os vínculos do mandato, inclusive os períodos `ocupacao = 'licenciado'` —
-- quando quem está convocado é o suplente que assumiu. O licenciado aparecia com
-- falta em todas as sessões da licença. Mesma definição da 0038 + esse filtro.
-- =============================================================================

create or replace view presenca_publica as
 with pres as (
   select pr.perfil_id, s.casa, count(*) as presencas, max(pr.synced_at) as synced_at
   from presenca pr join sessao s on s.id = pr.sessao_id
   where pr.presente
   group by pr.perfil_id, s.casa
 ), conv as (
   select vt.profile_id as perfil_id, vt.casa, count(distinct s.id) as convocadas
   from vinculo_temporal vt
   join sessao s on s.casa = vt.casa and s.data_hora is not null and s.data_hora::date <@ vt.vigencia
   where exists (select 1 from presenca px where px.sessao_id = s.id)
     and vt.ocupacao <> 'licenciado'
   group by vt.profile_id, vt.casa
 )
 select pf.id as parlamentar_id, pf.nome as parlamentar_nome, pf.slug as parlamentar_slug,
        c.casa, coalesce(p.presencas, 0::bigint) as presencas, c.convocadas,
        null::integer as justificadas,
        case when c.convocadas > 0
             then round(100.0 * coalesce(p.presencas, 0::bigint)::numeric / c.convocadas::numeric, 1)
             else null::numeric end as percentual_presenca,
        'camara.presenca'::text as source,
        'https://dadosabertos.camara.leg.br/api/v2'::text as source_url,
        coalesce(p.synced_at, now()) as synced_at
 from conv c
 join profiles pf on pf.id = c.perfil_id
 left join pres p on p.perfil_id = c.perfil_id and p.casa = c.casa
 where pf.tipo = 'parlamentar'::profile_tipo and c.convocadas > 0;

create or replace function presenca_mensal_publica(p_parlamentar uuid, p_meses int default 12)
returns table (mes date, casa text, presencas int, convocadas int, percentual numeric)
language sql stable security definer set search_path = public as $$
  with inicio as (
    select (date_trunc('month', now()) - make_interval(months => greatest(p_meses, 1) - 1))::date as d
  ),
  conv as (
    select date_trunc('month', s.data_hora)::date as mes, s.casa::text as casa,
           count(distinct s.id)::int as convocadas
    from vinculo_temporal vt
    join sessao s on s.casa = vt.casa and s.data_hora is not null
                 and s.data_hora::date <@ vt.vigencia
    where vt.profile_id = p_parlamentar and s.data_hora >= (select d from inicio)
      and exists (select 1 from presenca px where px.sessao_id = s.id)
      and vt.ocupacao <> 'licenciado'
    group by 1, 2
  ),
  pres as (
    select date_trunc('month', s.data_hora)::date as mes, s.casa::text as casa,
           count(*)::int as presencas
    from presenca pr join sessao s on s.id = pr.sessao_id
    where pr.perfil_id = p_parlamentar and pr.presente
      and s.data_hora >= (select d from inicio)
    group by 1, 2
  )
  select c.mes, c.casa, coalesce(p.presencas, 0), c.convocadas,
         round(100.0 * coalesce(p.presencas, 0) / c.convocadas, 1)
  from conv c left join pres p using (mes, casa)
  where c.convocadas > 0
  order by c.mes, c.casa;
$$;
